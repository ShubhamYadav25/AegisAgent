from pathlib import Path

import pytest

from app.sql.guard import SQLGuardError
from app.sql.pipeline import SQLSafetyPipeline
from app.tenants.models import TenantConfig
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


def test_pipeline_normalizes_unqualified_model_output(tenant):
    # Exact shape a small local model returned: no schema, no alias,
    # no column qualifiers. Normalization fills in the tenant-unique
    # values, then the guard validates the result as usual.
    pipeline = SQLSafetyPipeline()

    sql = (
        "SELECT shipment_id, status, created_at, destination_country "
        "FROM shipments ORDER BY created_at DESC LIMIT 5"
    )

    result = pipeline.process(sql, tenant)

    assert result.tables_used == ("logistics.shipments",)
    assert "logistics.shipments AS shipments" in result.sql
    assert "shipments.shipment_id" in result.sql
    assert "shipments.created_at" in result.sql


def test_pipeline_still_rejects_unknown_unqualified_table(tenant):
    pipeline = SQLSafetyPipeline()

    sql = "SELECT amount FROM payments ORDER BY amount DESC LIMIT 5"

    with pytest.raises(SQLGuardError):
        pipeline.process(sql, tenant)


def test_pipeline_rejects_ambiguous_unqualified_column():
    tenant_config = TenantConfig.model_validate(
        {
            "tenant_id": "acme",
            "display_name": "Acme Logistics",
            "database_url_env": "ACME_DATABASE_URL",
            "allowed_schemas": ["logistics"],
            "tables": [
                {
                    "schema_name": "logistics",
                    "name": "shipments",
                    "description": "Shipment records.",
                    "columns": [
                        {"name": "shipment_id", "description": "ID."},
                        {"name": "status", "description": "Status."},
                    ],
                },
                {
                    "schema_name": "logistics",
                    "name": "customers",
                    "description": "Customer records.",
                    "columns": [
                        {"name": "customer_id", "description": "ID."},
                        {"name": "status", "description": "Status."},
                    ],
                },
            ],
            "max_rows": 100,
            "query_timeout_seconds": 10,
        }
    )

    pipeline = SQLSafetyPipeline()

    # "status" exists on both joined tables, so it cannot be
    # qualified unambiguously and must be rejected, not guessed.
    sql = (
        "SELECT status FROM shipments AS s "
        "JOIN customers AS c ON s.shipment_id = c.customer_id"
    )

    with pytest.raises(SQLGuardError):
        pipeline.process(sql, tenant_config)


def test_pipeline_rejects_unauthorized_table(tenant):

    pipeline = SQLSafetyPipeline()

    sql = """
        SELECT t.ticket_id
        FROM support.tickets AS t
    """

    with pytest.raises(SQLGuardError):
        pipeline.process(sql, tenant)