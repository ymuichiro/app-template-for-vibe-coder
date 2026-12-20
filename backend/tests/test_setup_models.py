from unittest.mock import Mock

import azure.identity
import azure.keyvault.secrets
import keyring
import pytest
from azure.core.exceptions import ResourceNotFoundError
from pydantic import Field, SecretStr

from app import settings
from app.settings import Secrets, Settings, load_overrides, required_for, save_overrides


class ExampleSecrets(Secrets):
    extra_key: SecretStr | None = Field(default=None, validation_alias="EXTRA_KEY")


def test_development_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PORT", raising=False)
    monkeypatch.setenv("APP_ENV", "dev")
    save_overrides({"port": 8500, "app_env": "prod", "backend_service_secret": "excluded"})
    assert load_overrides() == {"port": 8500}
    assert "excluded" not in settings.SETTINGS_PATH.read_text()
    assert Settings().port == 8500
    monkeypatch.setenv("PORT", "8600")
    assert Settings().port == 8600
    monkeypatch.delenv("PORT")
    monkeypatch.setenv("APP_ENV", "prod")
    monkeypatch.setenv("SECRET_PROVIDER", "azure")
    settings.SETTINGS_PATH.write_text("invalid")
    assert Settings().port == 8000


def test_vault_required_only_for_azure() -> None:
    field = Settings.model_fields["key_vault_url"]
    assert required_for(field, "key_vault_url", "azure")
    assert not required_for(field, "key_vault_url", "keyring")


@pytest.mark.parametrize("provider", ["keyring", "azure"])
def test_optional_secret(monkeypatch: pytest.MonkeyPatch, provider: str) -> None:
    monkeypatch.setenv("APP_ENV", "dev")
    monkeypatch.setenv("SECRET_PROVIDER", provider)
    backend = Mock()
    if provider == "keyring":
        monkeypatch.setattr(keyring, "get_keyring", lambda: backend)
        backend.get_password.side_effect = ["x" * 40, None]
    else:
        monkeypatch.setenv("KEY_VAULT_URL", "https://vault.example.test")
        monkeypatch.setattr(azure.identity, "AzureCliCredential", Mock())
        monkeypatch.setattr(azure.keyvault.secrets, "SecretClient", Mock(return_value=backend))
        backend.get_secret.side_effect = [Mock(value="x" * 40), ResourceNotFoundError()]
    assert ExampleSecrets.load().extra_key is None
