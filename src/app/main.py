from fastapi import FastAPI

from app.config import get_settings
from app.tenants.registry import TenantRegistry


def create_app() -> FastAPI:

    settings = get_settings()

    registry = TenantRegistry.from_directory(
        settings.tenant_config_dir
    )

    app = FastAPI(
        title="Text-to-SQL Agent",
        version="0.1.0"
    )

    app.state.tenant_registry = registry

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/internal/tenants")
    def list_tenants() -> dict[str, list[str]]:
        # Local development only. Secure/remove before production.
        return {
            "tenant_ids": registry.list_tenant_ids()
        }

    return app


app = create_app()