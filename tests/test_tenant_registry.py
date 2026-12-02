from pathlib import Path

import pytest

from app.tenants.registry import TenantConfigurationError, TenantRegistry


def test_registry_loads_sample_tenants() -> None:

    registry = TenantRegistry.from_directory(
        Path("config/tenants")
    )

    assert registry.list_tenant_ids() == ["acme", "globex"]

    assert registry.get("acme").allowed_schemas == ("logistics",)


def test_unknown_tenant_fails() -> None:

    registry = TenantRegistry.from_directory(
        Path("config/tenants")
    )

    with pytest.raises(KeyError):
        registry.get("unknown")


def test_empty_directory_fails(tmp_path: Path) -> None:

    with pytest.raises(TenantConfigurationError):
        TenantRegistry.from_directory(tmp_path)