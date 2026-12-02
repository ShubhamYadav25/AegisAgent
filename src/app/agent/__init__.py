from app.agent.graph import TextToSQLAgent
from app.agent.llm import create_llm
from app.db.executor import DatabaseExecutor


def create_agent() -> TextToSQLAgent:

    return TextToSQLAgent(
        llm=create_llm(),
        executor=DatabaseExecutor(),
    )


__all__ = ["TextToSQLAgent", "create_agent"]