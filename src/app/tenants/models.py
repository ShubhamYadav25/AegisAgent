from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class ColumnConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(
        min_length=1,
        pattern=r"^[A-Za-z_][A-Za-z0-9_]*$",
    )

    description: str = Field(min_length=1, max_length=500)


class TableConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_name: str = Field(
        min_length=1,
        pattern=r"^[A-Za-z_][A-Za-z0-9_]*$",
    )

    name: str = Field(
        min_length=1,
        pattern=r"^[A-Za-z_][A-Za-z0-9_]*$",
    )

    description: str = Field(min_length=1, max_length=1000)

    columns: tuple[ColumnConfig, ...] = Field(min_length=1)

    @field_validator("columns")
    @classmethod
    def unique_column_names(
        cls,
        columns: tuple[ColumnConfig, ...],
    ) -> tuple[ColumnConfig, ...]:

        names = [column.name.casefold() for column in columns]

        if len(names) != len(set(names)):
            raise ValueError("Duplicate column names")

        return columns


class TenantConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    tenant_id: str = Field(
        min_length=2,
        max_length=64,
        pattern=r"^[a-z0-9][a-z0-9_-]*$",
    )

    display_name: str = Field(min_length=1, max_length=120)

    database_url_env: str = Field(
        min_length=2,
        pattern=r"^[A-Z][A-Z0-9_]*$",
    )

    allowed_schemas: tuple[str, ...] = Field(min_length=1)

    tables: tuple[TableConfig, ...] = Field(min_length=1)

    max_rows: int = Field(default=100, ge=1, le=1000)

    query_timeout_seconds: int = Field(default=10, ge=1, le=60)

    @field_validator("allowed_schemas")
    @classmethod
    def unique_schemas(
        cls,
        schemas: tuple[str, ...],
    ) -> tuple[str, ...]:

        normalized = [schema.casefold() for schema in schemas]

        if len(normalized) != len(set(normalized)):
            raise ValueError("Duplicate schema names")

        return schemas

    @field_validator("tables")
    @classmethod
    def unique_table_names(
        cls,
        tables: tuple[TableConfig, ...],
    ) -> tuple[TableConfig, ...]:

        names = [
            (table.schema_name.casefold(), table.name.casefold())
            for table in tables
        ]

        if len(names) != len(set(names)):
            raise ValueError("Duplicate table names within a schema")

        return tables

    @model_validator(mode="after")
    def validate_table_schemas(self) -> "TenantConfig":

        allowed = {
            schema.casefold()
            for schema in self.allowed_schemas
        }

        for table in self.tables:
            if table.schema_name.casefold() not in allowed:
                raise ValueError(
                    f"Table {table.name} belongs to schema "
                    f"{table.schema_name}, which is not allowed"
                )

        return self