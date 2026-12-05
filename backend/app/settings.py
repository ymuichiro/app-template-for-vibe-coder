"""Git 管理の一般設定と、起動時に取得するシークレット。"""

from collections.abc import Callable
from typing import Literal, Self

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic.fields import FieldInfo
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict

KEYRING_PROVIDER: Literal["keyring"] = "keyring"
AZURE_PROVIDER: Literal["azure"] = "azure"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, extra="forbid", case_sensitive=False)

    app_id: str = Field(default="com.example.app-template", pattern=r"^[a-zA-Z0-9._-]+$")
    app_env: Literal["dev", "prod"] = "dev"
    port: int = Field(default=8000, ge=1024, le=65535)
    secret_provider: Literal["keyring", "azure"] = KEYRING_PROVIDER
    key_vault_url: str | None = None
    azure_auth_mode: Literal["cli", "managed_identity"] = "cli"
    azure_client_id: str | None = None

    @property
    def keyring_service(self) -> str:
        return f"{self.app_id}.{self.app_env}"

    @model_validator(mode="after")
    def validate_provider(self) -> Self:
        if self.secret_provider == AZURE_PROVIDER and (
            not self.key_vault_url or not self.key_vault_url.startswith("https://")
        ):
            raise ValueError("Azure provider requires an HTTPS KEY_VAULT_URL")
        if self.app_env == "prod" and (
            self.secret_provider != AZURE_PROVIDER or self.azure_auth_mode != "managed_identity"
        ):
            raise ValueError("Production requires Azure Key Vault and Managed Identity")
        return self


# Keyring chooses its backend. The allowlist validates the result, not the OS.
# Third-party, chained, plaintext and null backends are intentionally rejected.
SAFE_KEYRING_BACKENDS = frozenset(
    {
        "keyring.backends.macOS.Keyring",
        "keyring.backends.Windows.WinVaultKeyring",
        "keyring.backends.SecretService.Keyring",
        "keyring.backends.kwallet.DBusKeyring",
        "keyring.backends.kwallet.DBusKeyringKWallet4",
    }
)

SecretReader = Callable[[str], str | None]


def keyring_reader(settings: Settings) -> SecretReader:
    import keyring

    backend = keyring.get_keyring()
    backend_type = type(backend)
    name = f"{backend_type.__module__}.{backend_type.__qualname__}"
    if name not in SAFE_KEYRING_BACKENDS:
        raise RuntimeError("No approved OS keyring backend; inspect keyring diagnose")

    def read(account: str) -> str | None:
        return backend.get_password(settings.keyring_service, account)

    return read


def azure_reader(settings: Settings) -> SecretReader:
    from azure.identity import AzureCliCredential, ManagedIdentityCredential
    from azure.keyvault.secrets import SecretClient

    if settings.key_vault_url is None:
        raise RuntimeError("Missing Key Vault URL")
    if settings.azure_auth_mode == "cli":
        credential = AzureCliCredential()
    else:
        credential = ManagedIdentityCredential(client_id=settings.azure_client_id)
    client = SecretClient(vault_url=settings.key_vault_url, credential=credential)

    def read(account: str) -> str | None:
        # Azure Key Vault names cannot contain underscores. No listing operation.
        return client.get_secret(account.lower().replace("_", "-")).value

    return read


def make_reader(settings: Settings) -> SecretReader:
    if settings.secret_provider == AZURE_PROVIDER:
        return azure_reader(settings)
    return keyring_reader(settings)


class SecretSettingsSource(PydanticBaseSettingsSource):
    def __init__(self, settings_cls: type[BaseSettings], reader: SecretReader) -> None:
        super().__init__(settings_cls)
        self.reader = reader

    def get_field_value(self, field: FieldInfo, field_name: str) -> tuple[str, str, bool]:
        account = field.validation_alias
        if not isinstance(account, str):
            raise RuntimeError(f"Secret {field_name} requires a string validation_alias")
        try:
            value = self.reader(account)
        except Exception:
            raise RuntimeError(f"Cannot retrieve required secret: {account}") from None
        if not value:
            raise RuntimeError(f"Missing required secret: {account}")
        return value, account, False

    def __call__(self) -> dict[str, str]:
        values: dict[str, str] = {}
        for name, field in self.settings_cls.model_fields.items():
            value, account, _ = self.get_field_value(field, name)
            values[account] = value
        return values


class Secrets(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, hide_input_in_errors=True)

    backend_service_secret: SecretStr = Field(validation_alias="BACKEND_SERVICE_SECRET")
    hook_service_secret: SecretStr = Field(validation_alias="HOOK_SERVICE_SECRET")

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        # No environment, init or file fallback. Only the explicitly selected provider.
        return (SecretSettingsSource(settings_cls, make_reader(Settings())),)

    @field_validator("backend_service_secret", "hook_service_secret")
    @classmethod
    def validate_header_token(cls, value: SecretStr) -> SecretStr:
        raw = value.get_secret_value()
        if len(raw) < 32 or not all(33 <= ord(c) <= 126 for c in raw):
            raise ValueError("Service token must contain at least 32 visible ASCII characters")
        return value

    @model_validator(mode="after")
    def separate_tokens(self) -> Self:
        if self.backend_service_secret == self.hook_service_secret:
            raise ValueError("Backend and hook credentials must be different")
        return self
