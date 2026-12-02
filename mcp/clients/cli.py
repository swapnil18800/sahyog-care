"""Chat with the hub in the terminal as a demo user.

    uv run python -m clients.cli --as arjun
    uv run python -m clients.cli --as meera --model openrouter:google/gemma-4-31b-it:free

Users: arjun, kavya, riya (patients), meera, ananya (doctors), frontdesk.
Start the HTTP servers first: uv run python -m scripts.run_servers
"""

from __future__ import annotations

import argparse
import asyncio
import json
import uuid

from agents.session import HubSession
from common.actors import ALIASES, token_for
from common.llm import LLMConfigError, build_chat_model, model_spec


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--as", dest="user", default="arjun", choices=sorted(ALIASES))
    parser.add_argument("--model", help="provider:model spec; default from LLM_MODEL")
    parser.add_argument("--router-model", help="cheaper model for routing; default LLM_ROUTER_MODEL")
    args = parser.parse_args()

    model = build_chat_model(args.model) if args.model else None
    router = build_chat_model(args.router_model, role="router") if args.router_model else None
    thread = uuid.uuid4().hex[:12]
    async with HubSession(token_for(args.user), model=model, router_model=router) as hub:
        print(f"Signed in as {hub.actor.name} ({hub.actor.role}). Model: {args.model or model_spec()}")
        print(f"Servers: {', '.join(hub.tools_by_server)}. Type 'exit' to quit, 'new' for a new thread.\n")
        while True:
            try:
                text = input("you> ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if text in {"exit", "quit"}:
                break
            if text == "new":
                thread = uuid.uuid4().hex[:12]
                print("(new conversation)\n")
                continue
            if not text:
                continue
            turn = await hub.send(text, thread)
            while turn.pending:
                print(f"\n  approval needed: {turn.pending['tool']} {json.dumps(turn.pending['args'])}")
                ok = input("  approve? [y/N] ").strip().lower() in {"y", "yes"}
                turn = await hub.resume(thread, approve=ok)
            meta = f"[{turn.verdict if turn.verdict != 'ok' else turn.route}"
            meta += f" | tools: {', '.join(turn.tools) or '-'} | {turn.seconds}s]"
            print(f"\nhub> {turn.reply}\n     {meta}\n")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except LLMConfigError as exc:
        raise SystemExit(f"Model not configured: {exc}\nCopy .env.example to .env and add the key.")
