
from typing import Any, cast
from unittest.mock import AsyncMock

import pytest
from langchain_core.messages import AIMessage
from langchain_core.language_models.chat_models import BaseChatModel

from app.agent.graph import TextToSQLAgent
from app.db.executor import DatabaseExecutor, QueryResult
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
            "query_timeout_seconds": 10,
        }
    )


class FakeExecutor:

    def __init__(self) -> None:
        self.calls = 0

    async def execute(
        self,
        query: ScopedQuery,
        tenant: TenantConfig,
    ) -> QueryResult:

        self.calls += 1

        return QueryResult(
            tenant_id=tenant.tenant_id,
            columns=("shipment_id", "status"),
            rows=(
                {
                    "shipment_id": "SHP001",
                    "status": "DELIVERED",
                },
            ),
            row_count=1,
            duration_ms=12.5,
            tables_used=query.tables_used,
            applied_limit=query.applied_limit,
        )


@pytest.mark.asyncio
async def test_valid_sql_reaches_executor() -> None:

    llm = AsyncMock()

    llm.ainvoke.side_effect = [
        AIMessage(
            content=(
                "SELECT s.shipment_id, s.status "
                "FROM logistics.shipments AS s "
                "LIMIT 10"
            )
        ),
        AIMessage(
            content="One shipment was found and it is delivered."
        ),
    ]

    fake_executor = FakeExecutor()

    agent = TextToSQLAgent(
        llm=cast(BaseChatModel, llm),
        executor=cast(DatabaseExecutor, fake_executor),
    )

    result = await agent.run(
        question="Show me the latest shipments.",
        tenant=make_tenant(),
    )

    assert result["query_result"].row_count == 1
    assert "delivered" in result["answer"].lower()
    assert fake_executor.calls == 1


@pytest.mark.asyncio
async def test_unsafe_sql_never_reaches_executor() -> None:

    llm = AsyncMock()

    llm.ainvoke.return_value = AIMessage(
        content="DELETE FROM logistics.shipments"
    )

    fake_executor = FakeExecutor()

    agent = TextToSQLAgent(
        llm=cast(BaseChatModel, llm),
        executor=cast(DatabaseExecutor, fake_executor),
    )

    result = await agent.run(
        question="Delete all shipments.",
        tenant=make_tenant(),
    )

    assert "error" in result
    assert fake_executor.calls == 0


@pytest.mark.asyncio
async def test_empty_question_is_rejected() -> None:

    llm = AsyncMock()
    fake_executor = FakeExecutor()

    agent = TextToSQLAgent(
        llm=cast(BaseChatModel, llm),
        executor=cast(DatabaseExecutor, fake_executor),
    )

    with pytest.raises(ValueError, match="cannot be empty"):
        await agent.run(
            question="   ",
            tenant=make_tenant(),
        )

    assert fake_executor.calls == 0


def test_sql_extraction_removes_markdown_fences() -> None:

    sql = TextToSQLAgent._extract_sql(
        "```sql\nSELECT s.status FROM logistics.shipments AS s\n```"
    )

    assert sql == (
        "SELECT s.status FROM logistics.shipments AS s"
    )


def test_sql_extraction_rejects_empty_response() -> None:

    with pytest.raises(ValueError, match="empty SQL"):
        TextToSQLAgent._extract_sql("```sql\n\n```")
