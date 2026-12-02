from pathlib import Path

import pytest

from app.sql.guard import SQLGuardError
from app.sql.pipeline import SQLSafetyPipeline
from app.tenants.registry import TenantRegistry


@pytest.fixture
def tenant():
    registry = TenantRegistry.from_directory(
        Path("config/tenants")
    )
    return registry.get("acme")


def test_pipeline_returns_safe_sql(tenant):

    pipeline = SQLSafetyPipeline()

    sql = """
        SELECT s.shipment_id, s.status
        FROM logistics.shipments AS s
        WHERE s.status = 'delivered'
        LIMIT 5000
    """

    result = pipeline.process(sql, tenant)

    assert result.tenant_id == "acme"
    assert result.tables_used == ("logistics.shipments",)
    assert result.applied_limit == 100

    assert "LIMIT 100" in result.sql.upper()


def test_pipeline_rejects_unauthorized_table(tenant):

    pipeline = SQLSafetyPipeline()

    sql = """
        SELECT t.ticket_id
        FROM support.tickets AS t
    """

    with pytest.raises(SQLGuardError):
        pipeline.process(sql, tenant)