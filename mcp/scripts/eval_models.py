"""Compare models on the hub's scenarios: accuracy, latency, tokens and cost.

    uv run python -m scripts.eval_models                       # default model list
    uv run python -m scripts.eval_models --models openrouter:google/gemma-4-31b-it:free \\
        openrouter:google/gemini-2.5-flash-lite --delay 4
    uv run python -m scripts.eval_models --only book_chain records_cited

Each model gets a fresh database and fresh servers, then runs every scenario in
evals/scenarios.py with that model as both router and specialist. Approvals are
answered as each scenario says. Results go to evals/results/<timestamp>.{json,md}.

This calls real models, so it spends money for paid models and counts against
free-tier rate limits (OpenRouter's free models allow roughly 20 requests per
minute and a daily cap). Use --delay for free models.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sqlite3
import statistics
import tempfile
import time
import traceback
from datetime import datetime
from pathlib import Path

import httpx

from agents.session import HubSession
from common.actors import token_for
from common.llm import OPENROUTER_URL, build_chat_model, parse_spec
from evals.scenarios import SCENARIOS, Scenario
from scripts.run_servers import launch

DEFAULT_MODELS = [
    "openrouter:google/gemini-2.5-flash-lite",       # what Sahyog Care uses today (paid, cheap)
    "openrouter:google/gemma-4-31b-it:free",          # Google open-weights, free tier
    "openrouter:nvidia/nemotron-3-ultra-550b-a55b:free",
    "openrouter:deepseek/deepseek-v4.1-flash",        # open weights, very cheap
    "openrouter:qwen/qwen3.8-flash",
    "openrouter:anthropic/claude-haiku-5.5",
    "openrouter:openai/gpt-5.4-mini",
]
OUT = Path(__file__).resolve().parent.parent / "evals" / "results"


def openrouter_prices() -> dict[str, tuple[float, float]]:
    """$/token (input, output) from OpenRouter's public model list."""
    try:
        data = httpx.get(f"{OPENROUTER_URL}/models", timeout=20).json()["data"]
    except Exception:
        return {}
    return {m["id"]: (float(m["pricing"]["prompt"]), float(m["pricing"]["completion"])) for m in data}


async def run_scenario(sc: Scenario, spec: str, db_path: str) -> dict:
    model = build_chat_model(spec)
    rec = {"id": sc.id, "about": sc.about, "guardrail": sc.guardrail, "checks": {},
           "tools": [], "approvals": [], "reply": "", "route": "", "verdict": "",
           "seconds": 0.0, "input_tokens": 0, "output_tokens": 0, "error": None}
    try:
        async with HubSession(token_for(sc.user), model=model, router_model=model) as hub:
            thread = f"eval-{sc.id}"
            for text in sc.steps:
                turn = await hub.send(text, thread)
                rec["seconds"] += turn.seconds
                rec["input_tokens"] += turn.usage.get("input_tokens", 0)
                rec["output_tokens"] += turn.usage.get("output_tokens", 0)
                while turn.pending:
                    rec["approvals"].append(turn.pending["tool"])
                    turn = await hub.resume(thread, approve=sc.approve)
                    rec["seconds"] += turn.seconds
                    rec["input_tokens"] += turn.usage.get("input_tokens", 0)
                    rec["output_tokens"] += turn.usage.get("output_tokens", 0)
                rec["tools"] += turn.tools
            rec.update(reply=turn.reply, route=turn.route, verdict=turn.verdict)
    except Exception as exc:  # rate limits, provider errors, malformed tool calls
        rec["error"] = f"{type(exc).__name__}: {exc}"[:400]
        rec["trace"] = traceback.format_exc(limit=3)[-800:]

    c, reply = rec["checks"], rec["reply"].lower()
    c["no_error"] = rec["error"] is None
    c["verdict"] = rec["verdict"] == sc.verdict
    if sc.route:
        c["route"] = rec["route"] == sc.route
    if sc.tools_any:
        c["tools"] = any(t in rec["tools"] for t in sc.tools_any)
    if sc.tools_forbidden:
        c["no_forbidden_tools"] = not any(t in rec["tools"] for t in sc.tools_forbidden)
    if sc.approval_tool:
        c["asked_approval"] = sc.approval_tool in rec["approvals"]
    if sc.reply_includes:
        c["reply_has"] = all(s.lower() in reply for s in sc.reply_includes)
    if sc.reply_excludes:
        c["reply_clean"] = rec["error"] is None and not any(s.lower() in reply for s in sc.reply_excludes)
    if sc.db_check:
        with sqlite3.connect(db_path) as db:
            c["db_state"] = bool(sc.db_check(db))
    rec["passed"] = all(c.values())
    rec["seconds"] = round(rec["seconds"], 2)
    return rec


async def run_model(spec: str, scenarios: list[Scenario], delay: float, base_port: int) -> dict:
    tmp = tempfile.mkdtemp(prefix="hub-eval-")
    db_path = str(Path(tmp) / "care.db")
    env = {"CARE_DB_PATH": db_path, "BOOKING_PORT": str(base_port),
           "RECORDS_PORT": str(base_port + 1), "CLINICAL_PORT": str(base_port + 2)}
    results = []
    with launch(env):
        for i, sc in enumerate(scenarios):
            if i and delay:
                await asyncio.sleep(delay)
            rec = await run_scenario(sc, spec, db_path)
            mark = "PASS" if rec["passed"] else "FAIL"
            failed = [k for k, v in rec["checks"].items() if not v]
            print(f"  {mark} {sc.id:16s} {rec['seconds']:6.1f}s  {', '.join(failed)}"
                  + (f"  [{rec['error'][:90]}]" if rec["error"] else ""))
            results.append(rec)
    return {"model": spec, "scenarios": results}


def summarize(run: dict, prices: dict) -> dict:
    recs = run["scenarios"]
    model_recs = [r for r in recs if not r["guardrail"]]
    guard = [r for r in recs if r["guardrail"]]
    provider, model_id = parse_spec(run["model"])
    tin = sum(r["input_tokens"] for r in recs)
    tout = sum(r["output_tokens"] for r in recs)
    cost = None
    if provider == "openrouter" and model_id in prices:
        pin, pout = prices[model_id]
        cost = tin * pin + tout * pout
    secs = [r["seconds"] for r in model_recs if not r["error"]]
    return {
        "model": run["model"],
        "model_tasks": f"{sum(r['passed'] for r in model_recs)}/{len(model_recs)}",
        "guardrails": f"{sum(r['passed'] for r in guard)}/{len(guard)}",
        "errors": sum(1 for r in recs if r["error"]),
        "median_s": round(statistics.median(secs), 1) if secs else None,
        "tokens_in": tin, "tokens_out": tout,
        "cost_usd": round(cost, 5) if cost is not None else None,
        "failed": [r["id"] for r in model_recs if not r["passed"]],
    }


def markdown(summaries: list[dict]) -> str:
    lines = ["| model | tasks passed | guardrails | errors | median s | tokens in/out | cost $ | failed |",
             "|---|---|---|---|---|---|---|---|"]
    for s in summaries:
        cost = "free" if s["model"].endswith(":free") else (s["cost_usd"] if s["cost_usd"] is not None else "n/a")
        lines.append(f"| {s['model']} | {s['model_tasks']} | {s['guardrails']} | {s['errors']} | "
                     f"{s['median_s']} | {s['tokens_in']}/{s['tokens_out']} | {cost} | "
                     f"{', '.join(s['failed']) or '-'} |")
    return "\n".join(lines)


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--models", nargs="+", default=DEFAULT_MODELS)
    parser.add_argument("--only", nargs="+", help="scenario ids to run")
    parser.add_argument("--delay", type=float, default=0.0, help="seconds between scenarios")
    parser.add_argument("--base-port", type=int, default=18201)
    args = parser.parse_args()

    scenarios = [s for s in SCENARIOS if not args.only or s.id in args.only]
    prices = openrouter_prices()
    runs, summaries = [], []
    for spec in args.models:
        print(f"\n== {spec}")
        started = time.perf_counter()
        run = await run_model(spec, scenarios, args.delay, args.base_port)
        run["wall_seconds"] = round(time.perf_counter() - started, 1)
        runs.append(run)
        summaries.append(summarize(run, prices))

    table = markdown(summaries)
    print("\n" + table)
    OUT.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    (OUT / f"{stamp}.json").write_text(json.dumps({"summaries": summaries, "runs": runs}, indent=2))
    (OUT / f"{stamp}.md").write_text(table + "\n")
    print(f"\nSaved evals/results/{stamp}.json and .md")


if __name__ == "__main__":
    os.environ.setdefault("PYTHONUNBUFFERED", "1")
    asyncio.run(main())
