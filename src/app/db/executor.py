"""
One engine per tenant

"""


import os
from dataclasses import dataclass
from time import perf_counter
from typing import Any, Callable

from sqlalchemy import make_url, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    create_async_engine,
)

from app.sql.scoper import ScopedQuery
from app.tenants.models import TenantConfig


class DatabaseConfigurationError(RuntimeError):
    """Raised when a tenant database is not configured correctly."""


class DatabaseExecutionError(RuntimeError):
    """Raised when database query execution fails."""


@dataclass(frozen=True)
class QueryResult:
    tenant_id: str
    columns: tuple[str, ...]
    rows: tuple[dict[str, Any], ...]
    row_count: int
    duration_ms: float
    tables_used: tuple[str, ...]
    applied_limit: int


EngineFactory = Callable[..., AsyncEngine]


class DatabaseExecutor:

    def __init__(
        self,
        engine_factory: EngineFactory | None = None,
    ) -> None:

        self._engine_factory = engine_factory

        # One engine per tenant.
        # The URL is retained to detect unexpected configuration changes.
        self._engines: dict[str, tuple[str, AsyncEngine]] = {}

    async def execute(
        self,
        query: ScopedQuery,
        tenant: TenantConfig,
    ) -> QueryResult:

        # Never execute a query under a different tenant.
        if query.tenant_id != tenant.tenant_id:
            raise DatabaseConfigurationError(
                "Tenant mismatch between query and database configuration"
            )

        if not query.sql.strip():
            raise DatabaseExecutionError("SQL cannot be empty")

        if not 1 <= query.applied_limit <= tenant.max_rows:
            raise DatabaseExecutionError(
                "Query row limit exceeds tenant configuration"
            )

        engine = self._get_engine(tenant)

        started_at = perf_counter()

        try:
            async with engine.connect() as connection:

                async with connection.begin():

                    # First transaction command: make it read-only.
                    await connection.execute(
                        text("SET TRANSACTION READ ONLY")
                    )

                    # Configure PostgreSQL's statement timeout.
                    # set_config accepts a bound parameter.
                    await connection.execute(
                        text(
                            "SELECT set_config("
                            "'statement_timeout', :timeout, true"
                            ")"
                        ),
                        {
                            "timeout": (
                                f"{tenant.query_timeout_seconds * 1000}ms"
                            )
                        },
                    )

                    # query.sql has already passed the SQL safety pipeline.
                    result = await connection.execute(
                        text(query.sql)
                    )

                    columns = tuple(result.keys())

                    rows = tuple(
                        dict(row)
                        for row in result.mappings().all()
                    )

            duration_ms = (perf_counter() - started_at) * 1000

            return QueryResult(
                tenant_id=tenant.tenant_id,
                columns=columns,
                rows=rows,
                row_count=len(rows),
                duration_ms=round(duration_ms, 2),
                tables_used=query.tables_used,
                applied_limit=query.applied_limit,
            )

        except SQLAlchemyError as exc:
            # Do not expose database internals or credentials to callers.
            raise DatabaseExecutionError(
                "Database query execution failed"
            ) from exc

    def _get_engine(
        self,
        tenant: TenantConfig,
    ) -> AsyncEngine:

        database_url = os.getenv(tenant.database_url_env)

        if not database_url:
            raise DatabaseConfigurationError(
                f"Database environment variable "
                f"{tenant.database_url_env} is not configured"
            )

        try:
            parsed_url = make_url(database_url)
        except Exception as exc:
            raise DatabaseConfigurationError(
                "Invalid database connection URL"
            ) from exc

        if parsed_url.drivername != "postgresql+asyncpg":
            raise DatabaseConfigurationError(
                "Database URL must use postgresql+asyncpg"
            )

        existing = self._engines.get(tenant.tenant_id)

        if existing is not None:

            existing_url, existing_engine = existing

            if existing_url != database_url:
                raise DatabaseConfigurationError(
                    "Database URL changed after engine initialization"
                )

            return existing_engine

        if self._engine_factory is not None:
            engine = self._engine_factory(
                database_url,
                pool_pre_ping=True,
            )
        else:
            engine = create_async_engine(
                database_url,
                pool_pre_ping=True,
            )

        self._engines[tenant.tenant_id] = (
            database_url,
            engine,
        )

        return engine

    async def close(self) -> None:

        for _, engine in self._engines.values():
            await engine.dispose()

        self._engines.clear()
