
import pytest

from app.memory.repository import ConversationRepository


@pytest.mark.asyncio
async def test_conversation_is_persisted(tmp_path) -> None:
    database_path = tmp_path / "memory.db"
    database_url = f"sqlite+aiosqlite:///{database_path.as_posix()}"

    repository = ConversationRepository(database_url)

    try:
        await repository.initialize()

        await repository.append_exchange(
            tenant_id="acme",
            conversation_id="conversation-123",
            question="Show my shipments",
            answer="There are 10 shipments.",
        )

        history = await repository.load(
            tenant_id="acme",
            conversation_id="conversation-123",
        )

        assert len(history.messages) == 2
        assert history.messages[0].role == "user"
        assert history.messages[0].content == "Show my shipments"
        assert history.messages[1].role == "assistant"
    finally:
        await repository.close()


@pytest.mark.asyncio
async def test_tenant_cannot_read_another_tenants_history(tmp_path) -> None:
    database_path = tmp_path / "memory.db"
    database_url = f"sqlite+aiosqlite:///{database_path.as_posix()}"

    repository = ConversationRepository(database_url)

    try:
        await repository.initialize()

        await repository.append_exchange(
            tenant_id="acme",
            conversation_id="shared-id",
            question="Show shipments",
            answer="Acme shipment results",
        )

        globex_history = await repository.load(
            tenant_id="globex",
            conversation_id="shared-id",
        )

        assert globex_history.messages == ()
    finally:
        await repository.close()


@pytest.mark.asyncio
async def test_delete_is_tenant_scoped(tmp_path) -> None:
    database_path = tmp_path / "memory.db"
    database_url = f"sqlite+aiosqlite:///{database_path.as_posix()}"

    repository = ConversationRepository(database_url)

    try:
        await repository.initialize()

        await repository.append_exchange(
            tenant_id="acme",
            conversation_id="same-id",
            question="Acme question",
            answer="Acme answer",
        )

        await repository.append_exchange(
            tenant_id="globex",
            conversation_id="same-id",
            question="Globex question",
            answer="Globex answer",
        )

        await repository.delete_conversation(
            tenant_id="acme",
            conversation_id="same-id",
        )

        acme_history = await repository.load("acme", "same-id")
        globex_history = await repository.load("globex", "same-id")

        assert acme_history.messages == ()
        assert len(globex_history.messages) == 2
    finally:
        await repository.close()
