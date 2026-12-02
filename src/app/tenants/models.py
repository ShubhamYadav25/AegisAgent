from pydantic import BaseModel, ConfigDict, Field, field_validator


class ColumnConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(
        min_length=1,
        pattern=r"^[A-Za-z_][A-Za-z0-9_]*$"
    )

    description: str = Field(
        min_length=1,
        max_length=500
    )


class TableConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(
        min_length=1,
        pattern=r"^[A-Za-z_][A-Za-z0-9_]*$"
    )

    description: str = Field(
        min_length=1,
        max_length=1000
    )

    columns: tuple[ColumnConfig, ...] = Field(min_length=1)

    @field_validator("columns")
    @classmethod
    def unique_column_names(
        cls,
        columns: tuple[ColumnConfig, ...]
    ) -> tuple[ColumnConfig, ...]:

        names = [column.name.casefold() for column in columns]

        if len(names) != len(set(names)):
            raise ValueError("Column names must be unique within a table")

        return columns


class TenantConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    tenant_id: str = Field(
        min_length=2,
        max_length=64,
        pattern=r"^[a-z0-9][a-z0-9_-]*$"
    )

    display_name: str = Field(
        min_length=1,
        max_length=120
    )

    database_url_env: str = Field(
        min_length=2,
        pattern=r"^[A-Z][A-Z0-9_]*$"
    )

    allowed_schemas: tuple[str, ...] = Field(min_length=1)

    tables: tuple[TableConfig, ...] = Field(min_length=1)

    max_rows: int = Field(
        default=100,
        ge=1,
        le=1000
    )

    query_timeout_seconds: int = Field(
        default=10,
        ge=1,
        le=60
    )

    @field_validator("allowed_schemas")
    @classmethod
    def unique_schemas(
        cls,
        schemas: tuple[str, ...]
    ) -> tuple[str, ...]:

        if len(schemas) != len(set(s.casefold() for s in schemas)):
            raise ValueError("Allowed schema names must be unique")

        for schema in schemas:
            if not schema or not schema.replace("_", "").isalnum():
                raise ValueError(f"Invalid schema name: {schema!r}")

        return schemas

    @field_validator("tables")
    @classmethod
    def unique_table_names(
        cls,
        tables: tuple[TableConfig, ...]
    ) -> tuple[TableConfig, ...]:

        names = [table.name.casefold() for table in tables]

        if len(names) != len(set(names)):
            raise ValueError("Table names must be unique within a tenant")

        return tables