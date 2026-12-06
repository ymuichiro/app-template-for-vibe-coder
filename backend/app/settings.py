"""一般設定と、起動時に取得するシークレット。"""

from collections.abc import Callable, Iterator
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator
from pydantic.fields import FieldInfo
from pydantic_settings import BaseSettings

KEYRING_PROVIDER: Literal["keyring"] = "keyring"
AZURE_PROVIDER: Literal["azure"] = "azure"


class Settings(BaseSettings):
    app_id: str = "com.example.app-template"
    app_env: Literal["dev", "prod"] = "dev"
    port: int = Field(default=8000, ge=1024, le=65535)
    secret_provider: Literal["keyring", "azure"] = KEYRING_PROVIDER
    key_vault_url: str | None = None
    azure_client_id: str | None = None

    @property
    def keyring_service(self) -> str:
        return f"{self.app_id}.{self.app_env}"

    @model_validator(mode="after")
    def validate_provider(self) -> Self:
        if self.app_env == "prod" and self.secret_provider != AZURE_PROVIDER:
            raise ValueError("Production requires Azure Key Vault and Managed Identity")
        return self


def _secret_reader(settings: Settings) -> Callable[[str], str | None]:
    if settings.secret_provider == KEYRING_PROVIDER:
        import keyring

        backend = keyring.get_keyring()
        service = settings.keyring_service
        return lambda alias: backend.get_password(service, alias)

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
    return lambda alias: client.get_secret(alias.lower().replace("_", "-")).value


class Secrets(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True)

    backend_service_secret: SecretStr = Field(
        validation_alias="BACKEND_SERVICE_SECRET",
        description=(
            "Bare App Proxy と FastAPI の間で使う共有シークレットです。"
            "ランダムな 32 文字以上の可視 ASCII を用意し、Proxy にも同じ値を設定してください。"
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
            read_secret = _secret_reader(Settings())
        except Exception:
            raise RuntimeError(
                "Cannot initialize secret provider; check provider settings"
            ) from None

        values: dict[str, str] = {}
        for alias, _ in cls.fields_by_alias():
            try:
                value = read_secret(alias)
            except Exception:
                raise RuntimeError(
                    f"Cannot retrieve {alias}; check provider settings and registration"
                ) from None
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
