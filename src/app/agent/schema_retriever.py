"""
For example, if Acme has 50 tables and the user asks about shipments, we should ideally send only the relevant tables.
TODO:::
This is deterministic keyword-based retrieval, not vector search. It is a good first implementation for your small YAML-defined schemas. Later, we can add embeddings if your tenants have hundreds or thousands of tables.
"""

import re
from typing import Any

from app.tenants.models import TenantConfig

class SchemaRetriever:
    """
    Select relevant tables exclusively from the authenticated
    tenant's configured schema.
    """

    STOP_WORDS = {
        "show", "give", "me", "get", "all", "the",
        "what", "which", "are", "is", "of", "for",
        "to", "in", "on", "with", "and", "by",
        "find", "list", "display", "latest",
    }

    def __init__(self, max_tables: int = 5) -> None:
        self._max_tables = max_tables

    @classmethod
    def _tokens(cls, value: str) -> set[str]:
        words = set(re.findall(r"[a-zA-Z_]+", value.lower()))
        return words - cls.STOP_WORDS

    def retrieve(
        self,
        question: str,
        tenant: TenantConfig,
    ) -> list[dict[str, Any]]:

        question_tokens = self._tokens(question)

        scored_tables: list[tuple[int, Any]] = []

        for table in tenant.tables:
            searchable_text = " ".join([
                table.name,
                table.description,
                table.schema_name,
                *[column.name for column in table.columns],
                *[column.description for column in table.columns],
            ])

            table_tokens = self._tokens(searchable_text)
            score = len(question_tokens & table_tokens)

            if score > 0:
                scored_tables.append((score, table))

        # If no useful match exists, provide the complete
        # tenant schema rather than guessing.
        if not scored_tables:
            selected_tables = list(tenant.tables)
        else:
            scored_tables.sort(
                key=lambda item: item[0],
                reverse=True,
            )
            selected_tables = [
                table
                for _, table in scored_tables[:self._max_tables]
            ]

        return [
            {
                "schema": table.schema_name,
                "table": table.name,
                "description": table.description,
                "columns": [
                    {
                        "name": column.name,
                        "description": column.description,
                    }
                    for column in table.columns
                ],
            }
            for table in selected_tables
        ]
