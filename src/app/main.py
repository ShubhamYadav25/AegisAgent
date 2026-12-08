from fastapi import FastAPI
from pathlib import Path
import yaml

from app.agent import create_agent
from app.api.rate_limit import InMemoryRateLimiter
from app.api.routes import router

# Keep your existing TenantRegistry construction here.
# It must produce the same registry you already use in Phase 1.
from app.tenants.registry import TenantRegistry
from app.tenants.models import TenantConfig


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

    return app


app = create_app()