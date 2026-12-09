import os
import re
import secrets
from typing import Annotated
from app.tenants.registry import TenantRegistry

from fastapi import Depends, Header, HTTPException, Request, status

from app.tenants.models import TenantConfig


def get_authenticated_tenant(
    request: Request,
    tenant_id: Annotated[str, Header(alias="X-Tenant-ID")],
    api_key: Annotated[str, Header(alias="X-API-Key")],
) -> TenantConfig:
    registry: TenantRegistry = request.app.state.tenant_registry

    try:
        tenant = registry.get(tenant_id)
    except KeyError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid tenant credentials",
        ) from None

    # Example: acme -> TEXT2SQL_API_KEY_ACME
    env_suffix = re.sub(r"[^A-Za-z0-9]", "_", tenant.tenant_id).upper()
    env_name = f"TEXT2SQL_API_KEY_{env_suffix}"

    expected_key = os.getenv(env_name)

    if not expected_key or not secrets.compare_digest(
        api_key,
        expected_key,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid tenant credentials",
        )

    return tenant