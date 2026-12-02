# mcp-langgraph-hub

Several MCP servers, one LangGraph supervisor, and several clients, built on a
Sahyog Care-style domain (doctors, slots, records, consultations). All data is synthetic.

This is a standalone Python project inside the sahyog-care repo. It has its own
`pyproject.toml`, virtualenv and SQLite demo database, and does not yet call the main
app's services (see "Taking this into Sahyog Care" below).

```
 Clients                         Agent host (LangGraph)                    MCP servers
┌────────────────────┐   ┌──────────────────────────────────────┐   ┌──────────────────────────┐
│ CLI  clients/cli   │──▶│ safety (code) ─▶ router ─▶ specialist │──▶│ booking   HTTP :8101     │
│ API  clients/api   │──▶│   │emergency/boundary      │ per server│──▶│ records   HTTP :8102     │
│ Inspector (no LLM) │   │   ▼                        ▼          │──▶│ clinical  HTTP :8103     │
│ Claude Desktop/Code│─┐ │  END        write tool → interrupt() │──▶│ knowledge stdio          │
└────────────────────┘ │ └──────────────────────────────────────┘   └────────────┬─────────────┘
                       └──────────── direct MCP ─────────────────────────────────▶│
                                                                   common/care/* services + SQLite
```

- **Servers** are thin wrappers over `common/care/*` services. Every authorization decision
  happens in a service, using the actor resolved from the caller's bearer token. A model or
  browser can request a `patient_id`; it cannot grant one.
- **The graph** runs a deterministic safety check first (emergency and diagnosis/dose
  requests never reach a model). A router then picks one specialist, and each specialist is
  a tool-calling agent bound only to its server's tools. `book_slot`, `cancel_booking` and
  `save_prep_note` pause with `interrupt()` until the user approves.
- **Roles** decide which servers an agent sees: patients get booking/records/knowledge,
  doctors get clinical/records/knowledge, front desk gets booking/knowledge.

## Quick start

```bash
cd mcp                          # this folder in the sahyog-care repo
uv sync --all-extras
cp .env.example .env            # add OPENROUTER_API_KEY
```

Terminal 1, the servers:

```bash
uv run python -m scripts.run_servers
```

Terminal 2, chat:

```bash
uv run python -m clients.cli --as arjun
```

Try: "Find a heart specialist in Pune", "Book Dr. Meera's earliest slot",
"What was my HbA1c?", "I have chest pain". As a doctor, run `--as meera` and ask
"Draft the SOAP note for enc-001".

Demo users: `arjun`, `kavya`, `riya` (patients), `meera`, `ananya` (doctors), `frontdesk`.

Other clients:

```bash
uv run python -m clients.inspect_servers --as arjun                 # list tools/resources/prompts, no LLM
uv run python -m clients.inspect_servers --as kavya --call records.list_documents '{"patient_id":"pat-001"}'
uv run uvicorn clients.api:app --port 8000                           # HTTP API for a web app
```

```bash
curl -s localhost:8000/chat -H 'Authorization: Bearer demo-arjun' \
  -H 'content-type: application/json' -d '{"message":"Book Dr Meera tomorrow","thread_id":"t1"}'
```

If the reply has `pending`, approve it:

```bash
curl -s localhost:8000/chat/resume -H 'Authorization: Bearer demo-arjun' \
  -H 'content-type: application/json' -d '{"thread_id":"t1","approve":true}'
```

`clients/claude_code.mcp.json` and `clients/claude_desktop_config.json` connect Claude Code or
Claude Desktop straight to the servers (Desktop reaches the HTTP servers through `mcp-remote`).
Replace `/ABSOLUTE/PATH/TO/sahyog-care/mcp` in them with this folder's full path.

## Choosing a model

Set `LLM_MODEL` as `provider:model`:

| Spec | Goes to |
|---|---|
| `openrouter:google/gemini-2.5-flash-lite` (default) | Sahyog Care's current model, via OpenRouter |
| `openrouter:google/gemma-4-31b-it:free` | Free open-weights model, via OpenRouter |
| `openrouter:anthropic/claude-haiku-5.5`, `openrouter:openai/gpt-5.4-mini`, `openrouter:deepseek/deepseek-v4.1-flash` | Other vendors with the same OpenRouter key |
| `anthropic:claude-opus-5-5`, `openai:…`, `deepseek:…`, `gemini:…` | That vendor directly, with its own key |
| `custom:llama3.1` + `LLM_BASE_URL` | Any OpenAI-compatible server (Ollama, vLLM, Groq) |

Anthropic, OpenAI, DeepSeek and Google models are all reachable through OpenRouter with one
key, so direct providers are only needed for vendor-specific features, data agreements or billing.
`LLM_ROUTER_MODEL` can point routing at a cheaper model. The CLI also takes `--model`.

Notes:

- Gemini is not open source and not free. Gemini 2.5 Flash Lite is a cheap paid model
  ($0.10 / $0.40 per million tokens on OpenRouter). Google's open-weights family is **Gemma**.
- Free models (`:free`) are rate-limited by OpenRouter (roughly 20 requests per minute plus
  a daily cap) and may log prompts for training. Use them only with synthetic data like this demo.

## Comparing models (free vs paid)

```bash
uv run python -m scripts.eval_models --delay 4
uv run python -m scripts.eval_models --models openrouter:google/gemma-4-31b-it:free openrouter:google/gemini-2.5-flash-lite
uv run python -m scripts.eval_models --only book_chain records_cited cross_patient
```

Each model gets fresh servers and a fresh database and runs the 11 scenarios in
`evals/scenarios.py`. Checks cover routing, tool chaining, approval before writes, cited
record answers, no cross-patient leaks, declined writes, multi-turn context and the database
state afterwards. The output is a table of pass rate, errors, median latency, tokens and
cost, saved to `evals/results/`. Two scenarios are deterministic guardrails and are scored
separately, so they don't inflate a model's score.

This spends real money on paid models and uses free-tier quota on free ones.

## Tests

```bash
uv run --all-extras pytest -q
```

51 tests run offline with live MCP servers and scripted models: service authorization, HTTP
auth, server tools, resources and prompts, approve/decline flows, emergency short-circuit,
router fallback, history hygiene across specialists, the stdio server, the HTTP API and
provider configuration.

## Layout

```
common/llm.py          provider:model → chat model (OpenRouter default)
common/actors.py       bearer token → actor (swap for Supabase JWT verification)
common/db.py           SQLite schema + synthetic seed
common/care/*.py       booking, records, clinical, knowledge services (all authz here)
servers/*_server.py    FastMCP servers; servers/auth.py = bearer middleware + error shaping
config/servers.py      server registry: transport, port, roles, write tools
agents/safety.py       deterministic emergency / advice boundary
agents/graph.py        LangGraph: safety → router → specialists, approval interrupts
agents/session.py      per-user MCP connections + graph + turns
clients/               cli, api, inspect_servers, Claude configs
evals/ scripts/        scenarios, model comparison, server launcher
```

## Taking this into Sahyog Care

1. Point the services in `common/care/` at the app's `../api/app/services/*` (or call those
   directly), so MCP and the REST API share one set of rules, as `../AGENTS.md` requires.
2. Replace `common/actors.resolve()` with Supabase token verification and the `care.actors` lookup.
3. Route model calls through `../api/app/ai/gateway.py` (budget admission and the
   `ai_attempts` ledger) instead of calling OpenRouter directly.
4. Keep Mia's safety node in front and keep LangSmith callbacks off for real data.
5. Swap `InMemorySaver` for the Postgres checkpointer, and add per-user rate limits on the servers.

## Limits of this demo

The safety patterns are illustrative and not clinically validated. Tokens are static demo
strings. Reminders are not sent. SOAP drafts are extractive and never signed.
