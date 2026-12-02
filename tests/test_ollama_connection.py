
import pytest

from app.agent.llm import create_llm


@pytest.mark.asyncio
async def test_ollama_connection() -> None:

    llm = create_llm()

    response = await llm.ainvoke(
        "Reply with exactly: OLLAMA_CONNECTED"
    )

    assert "OLLAMA_CONNECTED" in str(response.content)
