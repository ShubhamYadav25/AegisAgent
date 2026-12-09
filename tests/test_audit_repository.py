
import pytest

from app.observability.audit import AuditRepository


@pytest.mark.asyncio
async def test_audit_event_is_persisted(tmp_path) -> None:
    database_path = tmp_path / "audit.db"
    database_url = f"sqlite+aiosqlite:///{database_path.as_posix()}"

    repository = AuditRepository(database_url)

    try:
        await repository.initialize()

        await repository.record(
            request_id="request-1",
            tenant_id="acme",
            conversation_id="conversation-1",
            event_type="text_to_sql_query",
            status="success",
            tables_used=["logistics.shipments"],
            row_count=10,
            duration_ms=250,
        )

        records = await repository.list_for_tenant("acme")

        assert len(records) == 1
        assert records[0]["tenant_id"] == "acme"
        assert records[0]["status"] == "success"
        assert records[0]["row_count"] == 10
        assert records[0]["tables_used"] == "logistics.shipments"
    finally:
        await repository.close()


@pytest.mark.asyncio
async def test_audit_records_are_tenant_isolated(tmp_path) -> None:
    database_path = tmp_path / "audit.db"
    database_url = f"sqlite+aiosqlite:///{database_path.as_posix()}"

    repository = AuditRepository(database_url)

    try:
        await repository.initialize()

        await repository.record(
            request_id="request-1",
            tenant_id="acme",
            conversation_id=None,
            event_type="text_to_sql_query",
            status="success",
            tables_used=[],
            row_count=0,
            duration_ms=100,
        )

        acme_records = await repository.list_for_tenant("acme")
        globex_records = await repository.list_for_tenant("globex")

        assert len(acme_records) == 1
        assert globex_records == []
    finally:
        await repository.close()
