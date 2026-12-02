from pathlib import Path

import pytest

from app.sql.guard import SQLGuard, SQLGuardError
from app.sql.scoper import SQLScoper
from app.tenants.registry import TenantRegistry


@pytest.fixture
def tenant():
    registry = TenantRegistry.from_directory(
        Path("config/tenants")
    )
    return registry.get("acme")


@pytest.fixture
def pipeline_parts():
    return SQLGuard(), SQLScoper()


def test_limit_is_added_when_missing(tenant, pipeline_parts):

    guard, scoper = pipeline_parts

    sql = """
        SELECT s.shipment_id
        FROM logistics.shipments AS s
    """

    validated = guard.validate(sql, tenant)
    result = scoper.scope(validated, tenant)

    assert result.applied_limit == 100
    assert "LIMIT 100" in result.sql.upper()


def test_existing_limit_is_preserved_when_lower(tenant, pipeline_parts):

    guard, scoper = pipeline_parts

    sql = """
        SELECT s.shipment_id
        FROM logistics.shipments AS s
        LIMIT 20
    """

    validated = guard.validate(sql, tenant)
    result = scoper.scope(validated, tenant)

    assert result.applied_limit == 20


def test_existing_limit_is_clamped(tenant, pipeline_parts):

    guard, scoper = pipeline_parts

    sql = """
        SELECT s.shipment_id
        FROM logistics.shipments AS s
        LIMIT 5000
    """

    validated = guard.validate(sql, tenant)
    result = scoper.scope(validated, tenant)

    assert result.applied_limit == 100
    assert "LIMIT 100" in result.sql.upper()


def test_zero_limit_is_rejected(tenant, pipeline_parts):

    guard, scoper = pipeline_parts

    sql = """
        SELECT s.shipment_id
        FROM logistics.shipments AS s
        LIMIT 0
    """

    validated = guard.validate(sql, tenant)

    with pytest.raises(SQLGuardError, match="greater than zero"):
        scoper.scope(validated, tenant)


def test_tenant_mismatch_is_rejected(tenant, pipeline_parts):

    guard, scoper = pipeline_parts

    sql = """
        SELECT s.shipment_id
        FROM logistics.shipments AS s
    """

    validated = guard.validate(sql, tenant)

    other_tenant = tenant.model_copy(
        update={"tenant_id": "globex"}
    )

    with pytest.raises(SQLGuardError, match="Tenant mismatch"):
        scoper.scope(validated, other_tenant)