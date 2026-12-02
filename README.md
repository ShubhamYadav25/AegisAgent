# Multi-Tenant Text-to-SQL Support Agent

Phase 0 foundation. This repository will be implemented incrementally.

## Requirements
- Python 3.11+
- Docker Desktop with Docker Compose (optional for local Python workflow)

## Local setup (PowerShell)
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
Copy-Item .env.example .env
pytest
uvicorn app.main:app --reload --app-dir src
```

Open http://127.0.0.1:8000/healthz.

## Docker
```powershell
docker compose up --build
```

## Phase gates
- [ ] `pytest` passes
- [ ] `ruff check .` passes
- [ ] `mypy src` passes
- [ ] `docker compose up --build` starts the API
- [ ] `GET /healthz` returns `{"status":"ok"}`

Security note: this phase intentionally contains no SQL execution, tenant credentials,
or LLM integration. Those are introduced behind tested boundaries in later phases.
