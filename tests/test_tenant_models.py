import pytest
from pydantic import ValidationError

from app.tenants.models import TenantConfig


def valid_tenant() -> dict:

    return {
        "tenant_id": "acme",
        "display_name": "Acme",
        "database_url_env": "ACME_DATABASE_URL",
        "allowed_schemas": ["logistics"],
        "tables": [
            {
                "schema_name": "logistics",
                "name": "shipments",
                "description": "Shipment records",
                "columns": [
                    {
                        "name": "shipment_id",
                        "description": "Unique ID",
                    }
                ],
            }
        ],
    }


def test_valid_tenant_config():

    tenant = TenantConfig.model_validate(valid_tenant())

    assert tenant.tenant_id == "acme"
    assert tenant.max_rows == 100


def test_unknown_fields_are_rejected():

    data = valid_tenant()
    data["admin_override"] = True

    with pytest.raises(ValidationError):
        TenantConfig.model_validate(data)


def test_invalid_tenant_id_is_rejected():

    data = valid_tenant()
    data["tenant_id"] = "../other-tenant"

    with pytest.raises(ValidationError):
        TenantConfig.model_validate(data)


def test_table_schema_must_be_allowed():

    data = valid_tenant()

    data["tables"][0]["schema_name"] = "support"

    with pytest.raises(ValidationError):
        TenantConfig.model_validate(data)


def test_duplicate_columns_are_rejected():

    data = valid_tenant()

    data["tables"][0]["columns"].append({
        "name": "shipment_id",
        "description": "Duplicate column",
    })

    with pytest.raises(ValidationError):
        TenantConfig.model_validate(data)