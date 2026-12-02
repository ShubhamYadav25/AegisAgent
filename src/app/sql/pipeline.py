from app.sql.guard import SQLGuard
from app.sql.scoper import SQLScoper, ScopedQuery
from app.tenants.models import TenantConfig


class SQLSafetyPipeline:

    def __init__(self) -> None:
        self._guard = SQLGuard()
        self._scoper = SQLScoper()

    def process(
        self,
        sql: str,
        tenant: TenantConfig,
    ) -> ScopedQuery:

        # Step 1: Validate the SQL.
        validated_query = self._guard.validate(
            sql=sql,
            tenant=tenant,
        )

        # Step 2: Apply tenant-specific limits.
        scoped_query = self._scoper.scope(
            query=validated_query,
            tenant=tenant,
        )

        return scoped_query