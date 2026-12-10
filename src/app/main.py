from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path
import yaml

from app.agent import create_agent
from app.api.rate_limit import InMemoryRateLimiter
from app.api.routes import router

# Keep your existing TenantRegistry construction here.
# It must produce the same registry you already use in Phase 1.
from app.tenants.registry import TenantRegistry
from app.tenants.models import TenantConfig

import os
from app.observability.audit import AuditRepository
from app.observability.logging_config import configure_logging
from app.observability.middleware import request_id_middleware

from app.memory.repository import ConversationRepository

def load_tenants() -> dict[str, TenantConfig]:
    tenants_dir = Path(__file__).resolve().parents[2] / "config" / "tenants"

    tenants: dict[str, TenantConfig] = {}

    for file_path in tenants_dir.glob("*.yaml"):
        with file_path.open("r", encoding="utf-8") as file:
            data = yaml.safe_load(file)

        tenant = TenantConfig.model_validate(data)
        tenants[tenant.tenant_id] = tenant

    return tenants

def create_app() -> FastAPI:
    app = FastAPI(
        title="Multi-Tenant Text-to-SQL Agent",
        version="1.0.0",
    )

    configure_logging()

    app.middleware("http")(request_id_middleware)

    # Allow any origin (e.g. a separately-hosted frontend) to call the API.
    # Auth is via X-API-Key / X-Tenant-ID headers, not cookies, so
    # credentials stay disabled (browsers reject "*" with credentials).
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    memory_database_url = os.getenv(
    "TEXT2SQL_MEMORY_DATABASE_URL",
    "sqlite+aiosqlite:///./text2sql_memory.db",
)

    memory_repository = ConversationRepository(memory_database_url)
    app.state.memory_repository = memory_repository
    
    audit_database_url = os.getenv(
    "TEXT2SQL_AUDIT_DATABASE_URL",
    memory_database_url,
)

    audit_repository = AuditRepository(audit_database_url)
    app.state.audit_repository = audit_repository
    
    # Use your existing registry initialization and config path.
    tenant_registry = TenantRegistry(load_tenants())

    app.state.tenant_registry = tenant_registry
    app.state.agent = create_agent()
    app.state.rate_limiter = InMemoryRateLimiter(
        max_requests=30,
        window_seconds=60,
    )

    app.include_router(router)

    @app.get("/healthz")
    async def health_check() -> dict[str, str]:
        return {"status": "ok"}
    
    @app.on_event("startup")
    async def startup() -> None:
        await memory_repository.initialize()
        await audit_repository.initialize()


    @app.on_event("shutdown")
    async def shutdown() -> None:
        await memory_repository.close()
        await audit_repository.close()

    return app

app = create_app()