"""
state.py	Data passed between graph nodes
prompts.py	Instructions sent to the LLM
llm.py	LM Studio connection
graph.py	LangGraph workflow and execution


# Generate SQL node returns:
{"generated_sql": "SELECT ..."}

# Execution node returns:
{"query_result": result}
"""

from typing import Any, TypedDict

from app.db.executor import QueryResult
from app.sql.scoper import ScopedQuery
from app.tenants.models import TenantConfig


class AgentState(TypedDict, total=False):
    question: str
    tenant: TenantConfig
    conversation_history: list[dict[str, str]]
    generated_sql: str
    scoped_query: ScopedQuery
    query_result: QueryResult
    answer: str
    error: str
