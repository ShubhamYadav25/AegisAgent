
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    Column,
    DateTime,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    insert,
    select,
)
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine


audit_metadata = MetaData()

audit_events = Table(
    "audit_events",
    audit_metadata,
    Column("id", String(36), primary_key=True),
    Column("request_id", String(36), nullable=False),
    Column("tenant_id", String(64), nullable=False),
    Column("conversation_id", String(36), nullable=True),
    Column("event_type", String(40), nullable=False),
    Column("status", String(20), nullable=False),
    Column("tables_used", Text, nullable=False),
    Column("row_count", Integer, nullable=True),
    Column("duration_ms", Integer, nullable=False),
    Column("error_code", String(80), nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
)

Index(
    "ix_audit_tenant_created",
    audit_events.c.tenant_id,
    audit_events.c.created_at,
)

Index(
    "ix_audit_request",
    audit_events.c.request_id,
)


class AuditRepository:
    def __init__(self, database_url: str) -> None:
        self._engine: AsyncEngine = create_async_engine(
            database_url,
            pool_pre_ping=True,
        )

    async def initialize(self) -> None:
        async with self._engine.begin() as connection:
            await connection.run_sync(audit_metadata.create_all)

    async def record(
        self,
        *,
        request_id: str,
        tenant_id: str,
        conversation_id: str | None,
        event_type: str,
        status: str,
        tables_used: list[str],
        row_count: int | None,
        duration_ms: int,
        error_code: str | None = None,
    ) -> None:
        values = {
            "id": str(uuid4()),
            "request_id": request_id,
            "tenant_id": tenant_id,
            "conversation_id": conversation_id,
            "event_type": event_type,
            "status": status,
            "tables_used": ",".join(sorted(set(tables_used))),
            "row_count": row_count,
            "duration_ms": max(0, duration_ms),
            "error_code": error_code,
            "created_at": datetime.now(timezone.utc),
        }

        async with self._engine.begin() as connection:
            await connection.execute(insert(audit_events).values(**values))

    async def list_for_tenant(
        self,
        tenant_id: str,
        limit: int = 100,
    ) -> list[dict[str, object]]:
        statement = (
            select(audit_events)
            .where(audit_events.c.tenant_id == tenant_id)
            .order_by(audit_events.c.created_at.desc())
            .limit(min(max(limit, 1), 500))
        )

        async with self._engine.connect() as connection:
            result = await connection.execute(statement)
            return [dict(row) for row in result.mappings().all()]

    async def close(self) -> None:
        await self._engine.dispose()
