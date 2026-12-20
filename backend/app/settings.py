"""General configuration and secrets loaded at startup."""

import json
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator
from pydantic.fields import FieldInfo
from pydantic_settings import BaseSettings

KEYRING_PROVIDER: Literal["keyring"] = "keyring"
AZURE_PROVIDER: Literal["azure"] = "azure"


SETTINGS_PATH = Path(__file__).resolve().parents[2] / ".local" / "settings.json"


def required_for(field: FieldInfo, name: str, provider: str) -> bool:
    return field.is_required() or (name == "key_vault_url" and provider == AZURE_PROVIDER)


def _local_fields(values: dict[str, object]) -> dict[str, object]:
    return {
        key: value
        for key, value in values.items()
        if key in Settings.model_fields and key != "app_env"
    }


def load_overrides() -> dict[str, object]:
    if not SETTINGS_PATH.exists():
        return {}
    return _local_fields(json.loads(SETTINGS_PATH.read_text(encoding="utf-8")))


def save_overrides(values: dict[str, object]) -> None:
    SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS_PATH.write_text(json.dumps(_local_fields(values), indent=2) + "\n", encoding="utf-8")


class Settings(BaseSettings):
    app_id: str = Field(
        default="com.example.app-template",
        description="Application identifier used by Keyring.",
        json_schema_extra={"group": "basic", "quickstart": True},
    )
    app_env: Literal["dev", "prod"] = Field(
        default="dev",
        description="Runtime environment (dev or prod).",
        json_schema_extra={"group": "basic", "quickstart": False},
    )
    port: int = Field(
        default=8000,
        ge=1024,
        le=65535,
        description="Local API port (1024–65535).",
        json_schema_extra={"group": "basic", "quickstart": False},
    )
    secret_provider: Literal["keyring", "azure"] = Field(
        default=KEYRING_PROVIDER,
        description="Secret store (keyring or azure).",
        json_schema_extra={"group": "basic", "quickstart": False},
    )
    key_vault_url: str | None = Field(
        default=None,
        description="HTTPS URL of the Azure Key Vault.",
        json_schema_extra={"group": "azure", "quickstart": False},
    )
    azure_client_id: str | None = Field(
        default=None,
        description="Managed identity client ID (production only).",
        json_schema_extra={"group": "azure", "quickstart": False},
    )

    @model_validator(mode="before")
    @classmethod
    def apply_development_settings(cls, data: dict[str, object]) -> dict[str, object]:
        if data.get("app_env", "dev") == "dev":
            return load_overrides() | data
        return data

    @property
    def keyring_service(self) -> str:
        return f"{self.app_id}.{self.app_env}"

    @model_validator(mode="after")
    def validate_provider(self) -> Self:
        if self.app_env == "prod" and self.secret_provider != AZURE_PROVIDER:
            raise ValueError("Production requires Azure Key Vault and Managed Identity")
        return self


def secret_reader(settings: Settings) -> Callable[[str], str | None]:
    if settings.secret_provider == KEYRING_PROVIDER:
        import keyring

        backend = keyring.get_keyring()
        service = settings.keyring_service
        return lambda alias: backend.get_password(service, alias)

    from azure.core.exceptions import ResourceNotFoundError
    from azure.identity import AzureCliCredential, ManagedIdentityCredential
    from azure.keyvault.secrets import SecretClient

    vault_url = settings.key_vault_url
    if not vault_url or not vault_url.startswith("https://"):
        raise ValueError("Azure provider requires an HTTPS KEY_VAULT_URL")
    credential = (
        ManagedIdentityCredential(client_id=settings.azure_client_id)
        if settings.app_env == "prod"
        else AzureCliCredential()
    )
    client = SecretClient(vault_url=vault_url, credential=credential)

    def read(alias: str) -> str | None:
        try:
            return client.get_secret(alias.lower().replace("_", "-")).value
        except ResourceNotFoundError:
            return None

    return read


class Secrets(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True)

    backend_service_secret: SecretStr = Field(
        validation_alias="BACKEND_SERVICE_SECRET",
        json_schema_extra={"group": "basic", "quickstart": True},
        description=(
            "Shared secret between Bare App Proxy and FastAPI. "
            "Generate at least 32 random visible ASCII characters and use the same value in the Proxy."
        ),
    )

    @classmethod
    def fields_by_alias(cls) -> Iterator[tuple[str, FieldInfo]]:
        for name, field in cls.model_fields.items():
            alias = field.validation_alias
            if not isinstance(alias, str):
                raise RuntimeError(f"Secret {name} requires a string validation_alias")
            yield alias, field

    @classmethod
    def load(cls) -> Self:
        try:
            read_secret = secret_reader(Settings())
        except Exception:
            raise RuntimeError(
                "Cannot initialize secret provider; check provider settings"
            ) from None

        values: dict[str, str] = {}
        for alias, field in cls.fields_by_alias():
            try:
                value = read_secret(alias)
            except Exception:
                raise RuntimeError(
                    f"Cannot retrieve {alias}; check provider settings and registration"
                ) from None
            if value is None and not field.is_required():
                continue
            if not value:
                raise RuntimeError(f"Missing required secret: {alias}")
            values[alias] = value
        return cls.model_validate(values)

    @field_validator("backend_service_secret")
    @classmethod
    def validate_header_token(cls, value: SecretStr) -> SecretStr:
        raw = value.get_secret_value()
        if len(raw) < 32 or not all(33 <= ord(c) <= 126 for c in raw):
            raise ValueError("Service token must contain at least 32 visible ASCII characters")
        return value
