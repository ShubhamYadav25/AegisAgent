"""
Deterministic SQL normalization for tenant-configured names.

Small local models frequently omit the schema, table alias, and
column qualifiers the prompt requires. This module fills in only
the values that are uniquely determined by the authenticated
tenant's configuration:

- an unqualified table name that matches exactly one tenant table
  gains that table's schema;
- a table without an alias gains an alias derived from its name;
- an unqualified column gains the alias of the one table used in
  the query that has that column.

Anything unknown or ambiguous is left untouched so the SQL guard
rejects it. Normalization never invents names and cannot widen
access beyond the tenant's configured tables and columns.
"""

import sqlglot
from sqlglot import exp

from app.tenants.models import TenantConfig


def normalize_query(sql: str, tenant: TenantConfig) -> str:
    try:
        statements = sqlglot.parse(sql, read="postgres")
    except sqlglot.errors.ParseError:
        # Let the guard report invalid syntax.
        return sql

    if len(statements) != 1 or statements[0] is None:
        return sql

    statement = statements[0]

    if not isinstance(statement, exp.Select):
        return sql

    tables_by_key: dict[tuple[str, str], set[str]] = {
        (
            table.schema_name.casefold(),
            table.name.casefold(),
        ): {
            column.name.casefold() for column in table.columns
        }
        for table in tenant.tables
    }

    tables_by_name: dict[str, list[tuple[str, str]]] = {}
    for schema_name, table_name in tables_by_key:
        tables_by_name.setdefault(table_name, []).append((schema_name, table_name))

    used_aliases: set[str] = set()
    alias_by_table: list[tuple[tuple[str, str], str]] = []

    for table in statement.find_all(exp.Table):
        if table.catalog:
            continue

        table_name = table.name.casefold()

        if not table_name:
            continue

        if table.db:
            key = (table.db.casefold(), table_name)
        else:
            matches = tables_by_name.get(table_name, [])

            if len(matches) != 1:
                continue

            key = matches[0]
            table.set("db", exp.to_identifier(key[0]))

        if table.args.get("alias") is None:
            alias = table_name
            counter = 2

            while alias in used_aliases:
                alias = f"{table_name}_{counter}"
                counter += 1

            table.set(
                "alias",
                exp.TableAlias(this=exp.to_identifier(alias)),
            )
        else:
            alias = table.alias.casefold()

        used_aliases.add(alias)

        if key in tables_by_key:
            alias_by_table.append((key, alias))

    for column in statement.find_all(exp.Column):
        if column.table or column.db or column.catalog:
            continue

        column_name = column.name.casefold()

        if not column_name or column_name == "*":
            continue

        candidates = [
            alias
            for key, alias in alias_by_table
            if column_name in tables_by_key[key]
        ]

        if len(candidates) == 1:
            column.set("table", candidates[0])

    return statement.sql(dialect="postgres")
