"""
The SQL Guard checks whether a query is allowed.

The Scoper controls how much data the query can return.
"""

from dataclasses import dataclass

from sqlglot import exp

from app.sql.guard import SQLGuardError, ValidatedQuery
from app.tenants.models import TenantConfig


@dataclass(frozen=True)
class ScopedQuery:
    sql: str
    tenant_id: str
    tables_used: tuple[str, ...]
    applied_limit: int


class SQLScoper:

    def scope(
        self,
        query: ValidatedQuery,
        tenant: TenantConfig,
    ) -> ScopedQuery:

        if query.tenant_id != tenant.tenant_id:
            raise SQLGuardError(
                "Tenant mismatch between validated query and configuration"
            )

        statement = query.statement

        configured_limit = tenant.max_rows

        existing_limit = statement.args.get("limit")

        if existing_limit is None:

            # No LIMIT provided: add the tenant's maximum.
            statement.set(
                "limit",
                exp.Limit(
                    expression=exp.Literal.number(configured_limit)
                ),
            )

            applied_limit = configured_limit

        else:

            limit_expression = existing_limit.args.get("expression")

            # Only simple numeric limits are supported.
            if (
                not isinstance(limit_expression, exp.Literal)
                or not limit_expression.is_number
            ):
                raise SQLGuardError(
                    "LIMIT must be a positive integer literal"
                )

            requested_limit = int(limit_expression.this)

            if requested_limit < 1:
                raise SQLGuardError("LIMIT must be greater than zero")

            applied_limit = min(
                requested_limit,
                configured_limit,
            )

            # Replace a larger user-provided limit with the tenant cap.
            existing_limit.set(
                "expression",
                exp.Literal.number(applied_limit),
            )

        normalized_sql = statement.sql(dialect="postgres")

        return ScopedQuery(
            sql=normalized_sql,
            tenant_id=query.tenant_id,
            tables_used=query.tables_used,
            applied_limit=applied_limit,
        )