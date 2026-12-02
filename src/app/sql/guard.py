from dataclasses import dataclass

import sqlglot
from sqlglot import exp

from app.tenants.models import TenantConfig


class SQLGuardError(ValueError):
    """Raised when SQL violates the permitted query policy."""


@dataclass(frozen=True)
class ValidatedQuery:
    statement: exp.Select
    tenant_id: str
    tables_used: tuple[str, ...]


class SQLGuard:

    BLOCKED_FUNCTIONS = {
        "pg_sleep",
        "pg_read_file",
        "pg_read_binary_file",
        "pg_ls_dir",
        "lo_import",
        "lo_export",
        "dblink",
        "nextval",
        "setval",
        "set_config",
        "pg_advisory_lock",
        "pg_try_advisory_lock",
    }

    def validate(
        self,
        sql: str,
        tenant: TenantConfig,
    ) -> ValidatedQuery:

        if not sql or not sql.strip():
            raise SQLGuardError("SQL cannot be empty")

        if len(sql) > 20_000:
            raise SQLGuardError("SQL exceeds the maximum allowed length")

        try:
            statements = sqlglot.parse(
                sql,
                read="postgres",
            )
        except sqlglot.errors.ParseError as exc:
            raise SQLGuardError("Invalid SQL syntax") from exc

        # Exactly one non-empty statement is allowed.
        if len(statements) != 1 or statements[0] is None:
            raise SQLGuardError("Only one SQL statement is allowed")

        statement = statements[0]

        # Only SELECT is supported in this initial version.
        if not isinstance(statement, exp.Select):
            raise SQLGuardError("Only SELECT queries are allowed")

        # Initially reject CTEs, nested queries and set operations.
        # We can support them later with scope-aware validation.
        if len(list(statement.find_all(exp.Select))) != 1:
            raise SQLGuardError("Nested SELECT queries and CTEs are not supported yet")

        if statement.args.get("with") is not None:
            raise SQLGuardError("CTEs are not supported yet")

        if statement.args.get("into") is not None:
            raise SQLGuardError("SELECT INTO is not allowed")

        if statement.args.get("locks"):
            raise SQLGuardError("Locking queries are not allowed")

        self._validate_functions(statement)

        table_aliases = self._validate_tables(statement, tenant)

        self._validate_columns(
    statement=statement,
    aliases=table_aliases,
    tenant=tenant,
)

        return ValidatedQuery(
            statement=statement,
            tenant_id=tenant.tenant_id,
            tables_used=tuple(sorted(table_aliases.values())),
        )

    def _validate_functions(
        self,
        statement: exp.Select,
    ) -> None:

        for function in statement.find_all(exp.Anonymous):

            function_name = function.name.casefold()

            if function_name in self.BLOCKED_FUNCTIONS:
                raise SQLGuardError(
                    f"Function {function_name} is not allowed"
                )

    def _validate_tables(
        self,
        statement: exp.Select,
        tenant: TenantConfig,
    ) -> dict[str, str]:

        allowed_tables = {
            (
                table.schema_name.casefold(),
                table.name.casefold(),
            )
            for table in tenant.tables
        }

        aliases: dict[str, str] = {}

        tables = list(statement.find_all(exp.Table))

        if not tables:
            raise SQLGuardError("Query must reference an allowed table")

        for table in tables:

            schema_name = table.db.casefold()
            table_name = table.name.casefold()

            # Require schema-qualified table names.
            if not schema_name:
                raise SQLGuardError(
                    f"Table {table_name} must specify its schema"
                )

            if table.catalog:
                raise SQLGuardError("Database/catalog-qualified tables are not allowed")

            if (schema_name, table_name) not in allowed_tables:
                raise SQLGuardError(
                    f"Access to table {schema_name}.{table_name} is not allowed"
                )

            # Require explicit aliases. This makes column ownership clear.
            if table.args.get("alias") is None:
                raise SQLGuardError(
                    f"Table {schema_name}.{table_name} must have an alias"
                )

            alias = table.alias.casefold()

            if not alias:
                raise SQLGuardError("Invalid table alias")

            if alias in aliases:
                raise SQLGuardError(f"Duplicate table alias: {alias}")

            aliases[alias] = f"{schema_name}.{table_name}"

        return aliases

    def _validate_columns(
        self,
        statement: exp.Select,
        aliases: dict[str, str],
        tenant: TenantConfig,
    ) -> None:

        configured_columns = {
        f"{table.schema_name.casefold()}.{table.name.casefold()}":
            {column.name.casefold() for column in table.columns}
        for table in tenant.tables
    }

        # Reject SELECT * and table_alias.*
        for star in statement.find_all(exp.Star):
            raise SQLGuardError("Wildcard columns are not allowed")

        for column in statement.find_all(exp.Column):

            column_name = column.name.casefold()
            alias = (column.table or "").casefold()

            if column_name == "*":
                raise SQLGuardError("Wildcard columns are not allowed")

            if not alias:
                raise SQLGuardError(
                    f"Column {column_name} must be qualified with a table alias"
                )

            if column.db or column.catalog:
                raise SQLGuardError(
                    "Use table aliases when qualifying columns"
                )

            if alias not in aliases:
                raise SQLGuardError(
                    f"Unknown table alias: {alias}"
                )

            table_key = aliases[alias]
            allowed_columns = configured_columns[table_key]

            if column_name not in allowed_columns:
                raise SQLGuardError(
                    f"Column {column_name} is not allowed in {table_key}"
                )