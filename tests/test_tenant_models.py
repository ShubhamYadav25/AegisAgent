import pytest
from pydantic import ValidationError

from app.tenants.models import TenantConfig


def test_invalid_tenant_id_is_rejected() -> None:

    data = {
        "tenant_id": "../other-tenant",
        "display_name": "Acme",
        "database_url_env": "ACME_DATABASE_URL",
        "allowed_schemas": ["logistics"],
        "tables": [
            {
                "name": "shipments",
                "description": "Shipment records",
                "columns": [
                    {
                        "name": "shipment_id",
                        "description": "Unique shipment ID"
                    }
                ]
            }
        ]
    }

    with pytest.raises(ValidationError):
        TenantConfig.model_validate(data)