
from pathlib import Path

import yaml

from app.agent.schema_retriever import SchemaRetriever
from app.tenants.models import TenantConfig

def load_tenant(filename: str) -> TenantConfig:
    config_path = (
        Path(__file__).resolve().parents[1]
        / "config"
        / "tenants"
        / filename
    )

    with config_path.open("r", encoding="utf-8") as file:
        return TenantConfig.model_validate(yaml.safe_load(file))

def test_retrieves_relevant_shipment_table() -> None:
    tenant = load_tenant("acme.yaml")
    retriever = SchemaRetriever(max_tables=5)

    result = retriever.retrieve(
        "Show me shipment status",
        tenant,
    )

    names = {table["table"] for table in result}

    assert "shipments" in names
    assert all(
        table["schema"] in tenant.allowed_schemas
        for table in result
    )

def test_retrieves_relevant_customer_table() -> None:
    tenant = load_tenant("acme.yaml")
    retriever = SchemaRetriever()

    result = retriever.retrieve(
        "Find customer names",
        tenant,
    )

    names = {table["table"] for table in result}

    assert "customers" in names

def test_never_returns_another_tenants_tables() -> None:
    acme = load_tenant("acme.yaml")
    globex = load_tenant("globex.yaml")

    retriever = SchemaRetriever()

    result = retriever.retrieve(
        "Show me tickets and shipments",
        globex,
    )

    names = {table["table"] for table in result}

    assert "tickets" in names
    assert "shipments" not in names

def test_unknown_question_falls_back_to_tenant_schema() -> None:
    tenant = load_tenant("acme.yaml")
    retriever = SchemaRetriever()

    result = retriever.retrieve(
        "Explain something unrelated",
        tenant,
    )

    names = {table["table"] for table in result}

    assert names == {"shipments", "customers"}