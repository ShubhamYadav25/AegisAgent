
from typing import Any, cast

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from app.db.executor import (
    DatabaseConfigurationError,
    DatabaseExecutionError,
    DatabaseExecutor,
)
from app.sql.scoper import ScopedQuery
from app.tenants.models import TenantConfig


def make_tenant() -> TenantConfig:
    return TenantConfig.model_validate(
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
                        {
                            "name": "shipment_id",
                            "description": "Unique shipment ID.",
                        },
                        {
                            "name": "status",
                            "description": "Shipment status.",
                        },
                    ],
                }
            ],
            "max_rows": 100,
            "query_timeout_seconds": 10,
        }
    )


def make_query(
    tenant_id: str = "acme",
    applied_limit: int = 100,
) -> ScopedQuery:
    return ScopedQuery(
        sql=(
            "SELECT s.shipment_id, s.status "
            "FROM logistics.shipments AS s "
            "LIMIT 100"
        ),
        tenant_id=tenant_id,
        tables_used=("logistics.shipments",),
        applied_limit=applied_limit,
    )


class FakeResult:

    def keys(self) -> list[str]:
        return ["shipment_id", "status"]

    def mappings(self) -> "FakeResult":
        return self

    def all(self) -> list[dict[str, Any]]:
        return [
            {
                "shipment_id": "SHP001",
                "status": "DELIVERED",
            },
            {
                "shipment_id": "SHP002",
                "status": "IN_TRANSIT",
            },
        ]


class FakeContext:

    def __init__(self, value: Any) -> None:
        self.value = value

    async def __aenter__(self) -> Any:
        return self.value

    async def __aexit__(
        self,
        exc_type: Any,
        exc_value: Any,
        traceback: Any,
    ) -> None:
        return None


class FakeConnection:

    def __init__(self) -> None:
        self.executed: list[tuple[str, Any]] = []

    def begin(self) -> FakeContext:
        return FakeContext(None)

    async def execute(
        self,
        statement: Any,
        parameters: Any = None,
    ) -> FakeResult:

        self.executed.append((str(statement), parameters))
        return FakeResult()


class FakeEngine:

    def __init__(self) -> None:
        self.connection = FakeConnection()
        self.disposed = False

    def connect(self) -> FakeContext:
        return FakeContext(self.connection)

    async def dispose(self) -> None:
        self.disposed = True


class FakeEngineFactory:

    def __init__(self) -> None:
        self.engine = FakeEngine()
        self.calls = 0

    def __call__(
        self,
        url: str,
        **kwargs: Any,
    ) -> AsyncEngine:

        self.calls += 1

        assert url.startswith("postgresql+asyncpg://")
        assert kwargs["pool_pre_ping"] is True

        return cast(AsyncEngine, self.engine)


@pytest.mark.asyncio
async def test_executor_returns_query_results(
    monkeypatch: pytest.MonkeyPatch,
) -> None:

    monkeypatch.setenv(
        "ACME_DATABASE_URL",
        "postgresql+asyncpg://user:password@localhost:5432/acme",
    )

    factory = FakeEngineFactory()
    executor = DatabaseExecutor(engine_factory=factory)

    result = await executor.execute(
        query=make_query(),
        tenant=make_tenant(),
    )

    assert result.tenant_id == "acme"
    assert result.row_count == 2
    assert result.columns == ("shipment_id", "status")
    assert result.rows[0]["shipment_id"] == "SHP001"
    assert result.tables_used == ("logistics.shipments",)
    assert result.applied_limit == 100


@pytest.mark.asyncio
async def test_read_only_transaction_and_timeout_are_applied(
    monkeypatch: pytest.MonkeyPatch,
) -> None:

    monkeypatch.setenv(
        "ACME_DATABASE_URL",
        "postgresql+asyncpg://user:password@localhost:5432/acme",
    )

    factory = FakeEngineFactory()
    executor = DatabaseExecutor(engine_factory=factory)

    await executor.execute(
        query=make_query(),
        tenant=make_tenant(),
    )

    executed = factory.engine.connection.executed

    assert "SET TRANSACTION READ ONLY" in executed[0][0]

    assert "set_config" in executed[1][0]
    assert executed[1][1] == {"timeout": "10000ms"}

    assert "SELECT s.shipment_id" in executed[2][0]


@pytest.mark.asyncio
async def test_engine_is_reused_for_same_tenant(
    monkeypatch: pytest.MonkeyPatch,
) -> None:

    monkeypatch.setenv(
        "ACME_DATABASE_URL",
        "postgresql+asyncpg://user:password@localhost:5432/acme",
    )

    factory = FakeEngineFactory()
    executor = DatabaseExecutor(engine_factory=factory)

    await executor.execute(make_query(), make_tenant())
    await executor.execute(make_query(), make_tenant())

    assert factory.calls == 1


@pytest.mark.asyncio
async def test_missing_database_url_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:

    monkeypatch.delenv("ACME_DATABASE_URL", raising=False)

    executor = DatabaseExecutor(
        engine_factory=FakeEngineFactory()
    )

    with pytest.raises(
        DatabaseConfigurationError,
        match="not configured",
    ):
        await executor.execute(
            make_query(),
            make_tenant(),
        )


@pytest.mark.asyncio
async def test_tenant_mismatch_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:

    monkeypatch.setenv(
        "ACME_DATABASE_URL",
        "postgresql+asyncpg://user:password@localhost:5432/acme",
    )

    executor = DatabaseExecutor(
        engine_factory=FakeEngineFactory()
    )

    with pytest.raises(
        DatabaseConfigurationError,
        match="Tenant mismatch",
    ):
        await executor.execute(
            make_query(tenant_id="globex"),
            make_tenant(),
        )


@pytest.mark.asyncio
async def test_sync_postgres_driver_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:

    monkeypatch.setenv(
        "ACME_DATABASE_URL",
        "postgresql://user:password@localhost:5432/acme",
    )

    executor = DatabaseExecutor(
        engine_factory=FakeEngineFactory()
    )

    with pytest.raises(
        DatabaseConfigurationError,
        match="postgresql\\+asyncpg",
    ):
        await executor.execute(
            make_query(),
            make_tenant(),
        )


@pytest.mark.asyncio
async def test_limit_above_tenant_maximum_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:

    monkeypatch.setenv(
        "ACME_DATABASE_URL",
        "postgresql+asyncpg://user:password@localhost:5432/acme",
    )

    executor = DatabaseExecutor(
        engine_factory=FakeEngineFactory()
    )

    with pytest.raises(
        DatabaseExecutionError,
        match="row limit",
    ):
        await executor.execute(
            make_query(applied_limit=101),
            make_tenant(),
        )
