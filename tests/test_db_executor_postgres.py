
import os
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.db.executor import (
    DatabaseExecutionError,
    DatabaseExecutor,
)
from app.sql.scoper import ScopedQuery
from app.tenants.models import TenantConfig


SCHEMA = "text2sql_integration"
TABLE = "shipments"


@pytest_asyncio.fixture
async def postgres_tenant(
    monkeypatch: pytest.MonkeyPatch,
) -> AsyncIterator[TenantConfig]:

    database_url = os.getenv("TEST_DATABASE_URL")

    if not database_url:
        pytest.skip("TEST_DATABASE_URL is not configured")

    monkeypatch.setenv("ACME_DATABASE_URL", database_url)

    admin_engine = create_async_engine(database_url)

    try:
        async with admin_engine.begin() as connection:

            await connection.execute(
                text(f'DROP SCHEMA IF EXISTS "{SCHEMA}" CASCADE')
            )

            await connection.execute(
                text(f'CREATE SCHEMA "{SCHEMA}"')
            )

            await connection.execute(
                text(
                    f"""
                    CREATE TABLE "{SCHEMA}"."{TABLE}" (
                        shipment_id VARCHAR(50) PRIMARY KEY,
                        status VARCHAR(50) NOT NULL
                    )
                    """
                )
            )

            await connection.execute(
                text(
                    f"""
                    INSERT INTO "{SCHEMA}"."{TABLE}"
                    (shipment_id, status)
                    VALUES
                    ('SHP001', 'DELIVERED'),
                    ('SHP002', 'IN_TRANSIT')
                    """
                )
            )

        yield TenantConfig.model_validate(
            {
                "tenant_id": "acme",
                "display_name": "Acme Integration Test",
                "database_url_env": "ACME_DATABASE_URL",
                "allowed_schemas": [SCHEMA],
                "tables": [
                    {
                        "schema_name": SCHEMA,
                        "name": TABLE,
                        "description": "Integration test shipments.",
                        "columns": [
                            {
                                "name": "shipment_id",
                                "description": "Shipment identifier.",
                            },
                            {
                                "name": "status",
                                "description": "Shipment status.",
                            },
                        ],
                    }
                ],
                "max_rows": 100,
                "query_timeout_seconds": 1,
            }
        )

    finally:
        async with admin_engine.begin() as connection:
            await connection.execute(
                text(f'DROP SCHEMA IF EXISTS "{SCHEMA}" CASCADE')
            )

        await admin_engine.dispose()


@pytest.mark.asyncio
async def test_real_postgres_query_returns_rows(
    postgres_tenant: TenantConfig,
) -> None:

    executor = DatabaseExecutor()

    query = ScopedQuery(
        sql=(
            f'SELECT s.shipment_id, s.status '
            f'FROM "{SCHEMA}"."{TABLE}" AS s '
            f'LIMIT 100'
        ),
        tenant_id="acme",
        tables_used=(f"{SCHEMA}.{TABLE}",),
        applied_limit=100,
    )

    try:
        result = await executor.execute(query, postgres_tenant)

        assert result.row_count == 2
        assert result.rows[0]["shipment_id"] == "SHP001"
        assert result.rows[1]["status"] == "IN_TRANSIT"

    finally:
        await executor.close()


@pytest.mark.asyncio
async def test_real_postgres_rejects_write_in_read_only_transaction(
    postgres_tenant: TenantConfig,
) -> None:

    executor = DatabaseExecutor()

    # Deliberately bypass SQLGuard to verify the database-level
    # read-only protection independently.
    query = ScopedQuery(
        sql=(
            f'INSERT INTO "{SCHEMA}"."{TABLE}" '
            f"(shipment_id, status) "
            f"VALUES ('SHP003', 'DELIVERED')"
        ),
        tenant_id="acme",
        tables_used=(f"{SCHEMA}.{TABLE}",),
        applied_limit=100,
    )

    try:
        with pytest.raises(
            DatabaseExecutionError,
            match="execution failed",
        ):
            await executor.execute(query, postgres_tenant)

    finally:
        await executor.close()


@pytest.mark.asyncio
async def test_real_postgres_enforces_statement_timeout(
    postgres_tenant: TenantConfig,
) -> None:

    executor = DatabaseExecutor()

    # One-second timeout is configured in the tenant fixture.
    query = ScopedQuery(
        sql="SELECT pg_sleep(3)",
        tenant_id="acme",
        tables_used=(f"{SCHEMA}.{TABLE}",),
        applied_limit=100,
    )

    try:
        with pytest.raises(
            DatabaseExecutionError,
            match="execution failed",
        ):
            await executor.execute(query, postgres_tenant)

    finally:
        await executor.close()
