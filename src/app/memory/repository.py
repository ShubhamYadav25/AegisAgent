
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    DateTime,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    and_,
    delete,
    insert,
    select,
)
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    create_async_engine,
)

from app.memory.models import (
    ConversationHistory,
    ConversationMessage,
)


metadata = MetaData()

conversation_messages = Table(
    "conversation_messages",
    metadata,
    Column("message_id", Integer, primary_key=True, autoincrement=True),
    Column("tenant_id", String(64), nullable=False),
    Column("conversation_id", String(36), nullable=False),
    Column("role", String(20), nullable=False),
    Column("content", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
)

Index(
    "ix_conversation_tenant_id",
    conversation_messages.c.tenant_id,
    conversation_messages.c.conversation_id,
    conversation_messages.c.message_id,
)


class ConversationRepository:
    def __init__(self, database_url: str) -> None:
        self._engine: AsyncEngine = create_async_engine(
            database_url,
            pool_pre_ping=True,
        )

    async def initialize(self) -> None:
        async with self._engine.begin() as connection:
            await connection.run_sync(metadata.create_all)

    async def load(
        self,
        tenant_id: str,
        conversation_id: str,
        limit: int = 10,
    ) -> ConversationHistory:
        statement = (
            select(conversation_messages)
            .where(
                and_(
                    conversation_messages.c.tenant_id == tenant_id,
                    conversation_messages.c.conversation_id == conversation_id,
                )
            )
            .order_by(conversation_messages.c.message_id.desc())
            .limit(limit)
        )

        async with self._engine.connect() as connection:
            result = await connection.execute(statement)
            records = list(result.mappings().all())

        records.reverse()

        messages = tuple(
            ConversationMessage(
                role=record["role"],
                content=record["content"],
                created_at=record["created_at"],
            )
            for record in records
        )

        return ConversationHistory(
            tenant_id=tenant_id,
            conversation_id=conversation_id,
            messages=messages,
        )

    async def append_exchange(
        self,
        tenant_id: str,
        conversation_id: str,
        question: str,
        answer: str,
    ) -> None:
        now = datetime.now(timezone.utc)

        statement = insert(conversation_messages).values([
            {
                "tenant_id": tenant_id,
                "conversation_id": conversation_id,
                "role": "user",
                "content": question,
                "created_at": now,
            },
            {
                "tenant_id": tenant_id,
                "conversation_id": conversation_id,
                "role": "assistant",
                "content": answer,
                "created_at": now,
            },
        ])

        async with self._engine.begin() as connection:
            await connection.execute(statement)

    async def delete_conversation(
        self,
        tenant_id: str,
        conversation_id: str,
    ) -> None:
        statement = delete(conversation_messages).where(
            and_(
                conversation_messages.c.tenant_id == tenant_id,
                conversation_messages.c.conversation_id == conversation_id,
            )
        )

        async with self._engine.begin() as connection:
            await connection.execute(statement)

    async def close(self) -> None:
        await self._engine.dispose()
