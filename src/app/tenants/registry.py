from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from app.tenants.models import TenantConfig

from typing import Any, cast

class TenantConfigurationError(RuntimeError):
    """Raised when tenant configuration is missing or invalid."""


class TenantRegistry:

    def __init__(self, tenants: dict[str, TenantConfig]) -> None:
        self._tenants: dict[str, TenantConfig] = tenants

    @classmethod
    def from_directory(cls, directory: Path) -> "TenantRegistry":

        if not directory.exists() or not directory.is_dir():
            raise TenantConfigurationError(
                f"Tenant configuration directory does not exist: {directory}"
            )

        configs: dict[str, TenantConfig] = {}

        yaml_files = sorted([
            *directory.glob("*.yaml"),
            *directory.glob("*.yml")
        ])

        if not yaml_files:
            raise TenantConfigurationError(
                f"No tenant YAML files found in: {directory}"
            )

        for file_path in yaml_files:

            try:
                raw: Any = yaml.safe_load(
                    file_path.read_text(encoding="utf-8")
                )

                if not isinstance(raw, dict):
                    raise TenantConfigurationError(
                        f"{file_path.name}: root must be a YAML mapping"
                    )

                tenant = TenantConfig.model_validate(raw)

            except (OSError, yaml.YAMLError, ValidationError) as exc:
                raise TenantConfigurationError(
                    f"Invalid tenant configuration in {file_path.name}: {exc}"
                ) from exc

            if tenant.tenant_id in configs:
                raise TenantConfigurationError(
                    f"Duplicate tenant_id: {tenant.tenant_id}"
                )

            configs[tenant.tenant_id] = tenant

        return cls(configs)

    def get(self, tenant_id: str) -> TenantConfig:

        try:
            return self._tenants[tenant_id]

        except KeyError as exc:
            raise KeyError(
                f"Unknown tenant_id: {tenant_id}"
            ) from exc

    def list_tenant_ids(self) -> list[str]:
        return sorted(self._tenants)