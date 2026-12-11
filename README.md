<div align="center">

# Meet Aegis

### Autonomous Text-to-SQL Agent

> “Ask me anything about your database in plain English.
> I’ll write the SQL, guard it, run it read-only, and explain the answer.”

Aegis is a security-guarded, multi-tenant AI agent for data access.
Every query it generates is schema-checked, tenant-isolated, and executed read-only.

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-Agent_Workflow-1C3C3C?style=for-the-badge)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Async-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![Ollama](https://img.shields.io/badge/Ollama-Local_LLM-000000?style=for-the-badge)
![mypy](https://img.shields.io/badge/mypy-strict-blue?style=for-the-badge)

</div>

> **Aegis** — named for the shield. Unlike most text-to-SQL demos that pipe LLM
> output straight into a database, Aegis treats its own generated SQL as untrusted
> and puts it through a deterministic safety pipeline before anything touches a
> database. _(Project/package name: `text2sql-agent`.)_

---

## Agent identity

| | |
|---|---|
| **Name** | Aegis |
| **Role** | Autonomous Text-to-SQL Agent |
| **Mission** | Turn plain-English questions into safe, correct, explained database answers |
| **Works for** | Multiple tenants at once — each with its own schemas, credentials, limits, and database |
| **Tools** | Schema retriever · Ollama LLM · SQL normalizer · SQL guard · LIMIT scoper · read-only executor · conversation memory · audit log |
| **Operating principles** | Never write to data. Never cross tenant boundaries. Never trust its own SQL without checking. Never invent an answer — explain only what the database returned. |
| **Brain** | Local LLM via Ollama (`qwen2.5:3b` by default, temperature 0) — your prompts and data stay on your machine |
| **Workflow** | LangGraph: `generate_sql → execute_sql → explain_results` |

## What Aegis does for you

Most text-to-SQL demos pipe LLM output straight into a database. Aegis is built
as a production-shaped agent around that idea:

- **Defense in depth** — prompt constraints, a deterministic SQL normalizer, an
  allowlist guard, a row-limit scoper, and a read-only execution transaction.
- **True multi-tenancy** — per-tenant schemas, credentials, row limits, timeouts,
  and databases; every read, query, and audit record is tenant-scoped.
- **Local-first LLM** — runs against Ollama on your own machine; no prompts or
  data leave the environment by default.
- **Observable** — structured JSON logs, request IDs, and an audit trail for
  every query (tenant, tables used, row count, duration, outcome).
- **Tested boundaries** — guard, scoper, executor, tenant isolation, memory, and
  the agent graph all have dedicated tests; `mypy --strict` in CI.

## How it works

```mermaid
flowchart LR
    subgraph Client
        C[Browser / API client]
    end
    subgraph API["FastAPI service"]
        MW[CORS + X-Request-ID]
        AUTH[X-Tenant-ID + X-API-Key auth]
        RL[Per-tenant rate limiter]
        RT[POST /v1/query]
    end
    subgraph Agent["Aegis — LangGraph agent"]
        SR[Schema retriever]
        G1[generate_sql<br/>Ollama LLM]
        G2[execute_sql]
        G3[explain_results<br/>Ollama LLM]
        G1 --> G2 --> G3
    end
    subgraph Pipeline["SQL safety pipeline"]
        N[Normalizer<br/>tenant-unique completion]
        GD[Guard<br/>allowlist validation]
        SC[Scoper<br/>LIMIT clamping]
        N --> GD --> SC
    end
    subgraph Data
        PG[(PostgreSQL<br/>per-tenant, read-only)]
        MEM[(Conversation memory)]
        AUD[(Audit log)]
    end
    C --> MW --> AUTH --> RL --> RT
    RT --> SR --> G1
    RT --> MEM
    G2 --> Pipeline --> PG
    PG --> G3 --> RT
    RT -.-> AUD
```

### Request lifecycle

1. **Authenticate** — `X-Tenant-ID` + `X-API-Key` (constant-time comparison).
2. **Rate-limit** — per tenant (30 requests / 60 s by default).
3. **Load context** — last 10 messages of the tenant-scoped conversation are
   injected as *untrusted* context.
4. **Retrieve schema** — keyword scoring selects up to 5 relevant tables from the
   tenant's configured schema (full schema as fallback).
5. **Generate SQL** — the LLM produces one read-only `SELECT` (temperature 0).
6. **Normalize** — deterministic completion of tenant-unique schema / alias /
   column qualifiers the model may have omitted.
7. **Guard** — allowlist validation (below). Anything else is rejected.
8. **Scope** — `LIMIT` is clamped to the tenant's `max_rows`.
9. **Execute** — in a read-only transaction with a per-tenant statement timeout.
10. **Explain** — a second LLM call turns rows into a plain-English answer.
11. **Persist + audit** — successful exchanges are stored to conversation memory;
    every request is written to the audit log.

## Security model

| Layer | Control |
|---|---|
| Prompt | Single `SELECT` only; no writes, CTEs, subqueries, `SELECT *`; schema-qualified tables with aliases; conversation history and schema descriptions treated as untrusted data |
| Normalizer | Fills only values uniquely determined by the tenant config — cannot invent names or widen access |
| Guard | sqlglot AST validation: one statement, `SELECT` only, no CTEs/nesting/`INTO`/locks, blocked functions (`pg_sleep`, `pg_read_file`, `set_config`, …), schema-qualified aliased tables only, columns must be alias-qualified and allowlisted, no catalogs, no wildcards |
| Scoper | Injects/clamps `LIMIT` to tenant `max_rows`; literal limits only |
| Executor | `SET TRANSACTION READ ONLY`, per-tenant `statement_timeout`, tenant-mismatch checks, one cached engine per tenant |
| Tenancy | Secrets read from env per tenant; memory, execution, and audit are always tenant-scoped |
| API | Constant-time API-key comparison, per-tenant rate limiting, generic error responses (details stay in server logs) |

## Quickstart

### Prerequisites

- Python 3.11+
- [Ollama](https://ollama.com) running locally with the default model pulled:

  ```bash
  ollama pull qwen2.5:3b
  ```

- PostgreSQL reachable per tenant, containing the schemas from
  `config/tenants/*.yaml` (e.g. `logistics.shipments`, `logistics.customers`
  for `acme`). URLs must use the `postgresql+asyncpg` driver.

### 1. Install

```powershell
# PowerShell (Windows) — macOS/Linux: use python3.11 / source .venv/bin/activate
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

### 2. Configure — in the shell that launches the server

> The app reads tenant credentials and DB URLs via environment variables;
> copy `.env.example` as a reference for the names/values. A `.env` file
> alone is **not** auto-loaded for these — export them in your launch shell
> (or set them as user env vars), then restart the server.

```powershell
$env:ACME_DATABASE_URL   = "postgresql+asyncpg://acme_reader:<password>@127.0.0.1:5432/<database>"
$env:TEXT2SQL_API_KEY_ACME = "your-acme-api-key"
# TEXT2SQL_API_KEY_<TENANT> per tenant in config/tenants/ (upper-cased tenant_id)
```

Optional: `OLLAMA_BASE_URL` (default `http://localhost:11434`),
`OLLAMA_MODEL` (default `qwen2.5:3b`),
`TEXT2SQL_MEMORY_DATABASE_URL` / `TEXT2SQL_AUDIT_DATABASE_URL`
(default `sqlite+aiosqlite:///./text2sql_memory.db`).

### 3. Run

```powershell
uvicorn app.main:app --reload --app-dir src --host 127.0.0.1 --port 8001
curl http://127.0.0.1:8001/healthz
# {"status":"ok"}
```

### 4. Ask a question

```bash
curl 'http://127.0.0.1:8001/v1/query' \
  -X POST \
  -H 'Content-Type: application/json' \
  -H 'X-Tenant-ID: acme' \
  -H 'X-API-Key: your-acme-api-key' \
  --data-raw '{
    "question": "Show me the latest 5 shipments"
  }'
```

```json
{
  "conversation_id": "19901c5a-3379-4a4c-aab5-406a62902061",
  "answer": "The latest shipments are …",
  "row_count": 5,
  "error": null
}
```

Pass the returned `conversation_id` back on follow-ups to continue the thread.

## API

| Endpoint | Method | Description |
|---|---|---|
| `/healthz` | `GET` | Liveness probe → `{"status": "ok"}` |
| `/v1/query` | `POST` | Natural-language question → answer over tenant data |

`POST /v1/query` — headers: `X-Tenant-ID`, `X-API-Key`.
Body: `{ "question": string (3–2000 chars), "conversation_id": uuid? }`.
Response: `{ conversation_id, answer, row_count, error }` — on failure `answer`
is a safe generic message and `error` carries a stable code
(e.g. `AGENT_QUERY_FAILED`); details are logged server-side with the request ID.

## Configuration

Tenants are declared in `config/tenants/*.yaml` — tables, columns, allowed
schemas, `max_rows`, and `query_timeout_seconds`. No tenant code paths are
hard-coded; add a YAML file + its env vars (`<TENANT>_DATABASE_URL`,
`TEXT2SQL_API_KEY_<TENANT>`) to onboard a tenant.

| Variable | Required | Purpose |
|---|---|---|
| `ACME_DATABASE_URL` / `GLOBEX_DATABASE_URL` | per tenant | Async PostgreSQL URL for that tenant's data |
| `TEXT2SQL_API_KEY_ACME` / `..._GLOBEX` | per tenant | API key for `X-API-Key` auth |
| `OLLAMA_BASE_URL`, `OLLAMA_MODEL` | no | LLM endpoint/model (defaults above) |
| `TEXT2SQL_MEMORY_DATABASE_URL` | no | Conversation memory store |
| `TEXT2SQL_AUDIT_DATABASE_URL` | no | Audit store (defaults to memory DB) |

## Project structure

```
src/app/
├── main.py            # App factory: middleware, state, routers
├── api/               # Routes, schemas, header auth, rate limiter
├── agent/             # LangGraph workflow, prompts, Ollama client, schema retrieval
├── sql/               # Safety pipeline: normalizer → guard → scoper
├── db/                # Read-only async executor (per-tenant engines)
├── tenants/           # Tenant config models + YAML registry
├── memory/            # Tenant-scoped conversation persistence
├── observability/     # JSON logging, request IDs, audit repository
└── evaluation/        # Golden dataset, runner, metrics
config/tenants/        # acme.yaml, globex.yaml
tests/                 # Guard/pipeline/agent/memory/executor/eval tests
.vscode/               # Step-debugging launch configs (API :8001, pytest)
```

## Development

```powershell
make test        # pytest
make lint        # ruff check .
make typecheck   # mypy src (strict)
make run         # uvicorn with reload
```

Or directly: `pytest`, `ruff check .`, `mypy src`. CI (GitHub Actions,
Python 3.11) runs all three on every push/PR. PostgreSQL integration tests
activate when `TEST_DATABASE_URL` is set and skip otherwise.

**Step-debugging:** open in VS Code, set breakpoints (e.g. in `api/routes.py`,
`agent/graph.py`, `sql/guard.py`, `db/executor.py`), then Run & Debug →
*Debug API (uvicorn :8001)* and send a request — execution pauses inside the
handling path. See `.vscode/launch.json`. Note the debug config intentionally
omits `--reload` (a reload worker can't be debugged); restart the session
after code changes.

## Docker

```powershell
docker compose up --build
```

The compose service needs the same tenant env vars (DB URLs, API keys) to
serve real queries — see Configuration above.

## Evaluation

`src/app/evaluation/` contains a golden dataset (valid questions *and* an
injection-style deletion request that must be rejected), a runner that
executes cases against the real agent, and metrics: SQL validity rate,
execution success rate, answer accuracy, and security rejection rate.

## Current limitations

- Single-`SELECT` queries only — no CTEs, subqueries, or set operations yet.
- Schema retrieval is deterministic keyword scoring (top-5 tables), not
  embeddings — fine at this schema size, designed to be swapped later.
- Rate limiting is in-memory (single process); move to Redis for horizontal scale.
- CORS allows any origin for development convenience — restrict
  `allow_origins` before exposing the API publicly.
- Answer quality depends on the local model; the normalizer repairs *format*
  violations, not wrong table/column choices.

## Roadmap

- Embedding-based schema retrieval for large schemas
- CTE/subquery support behind scope-aware guard validation
- Redis-backed rate limiting and shared audit storage
- Lifespan events replacing deprecated `on_event` hooks
- Streaming responses

---

<div align="center">

**Aegis** — ask in English, execute safely.

</div>
