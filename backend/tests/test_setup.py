from unittest.mock import Mock

import azure.identity
import azure.keyvault.secrets
import keyring
import pytest
from pydantic import Field, SecretStr

from app import secrets_setup as setup
from app import settings
from app.settings import Secrets, Settings

VALUE = "v" * 40
ALIAS = "BACKEND_SERVICE_SECRET"


class ExtendedSecrets(Secrets):
    extra: SecretStr | None = Field(
        default=None,
        validation_alias="EXTRA",
        description="Optional integration credential",
        json_schema_extra={"group": "integration", "quickstart": False},
    )


@pytest.fixture
def store(monkeypatch: pytest.MonkeyPatch) -> dict[tuple[str, str], str]:
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)
    records: dict[tuple[str, str], str] = {}

    class Backend:
        def get_password(self, service: str, alias: str) -> str | None:
            return records.get((service, alias))

        def set_password(self, service: str, alias: str, value: str) -> None:
            records[service, alias] = value

    monkeypatch.setattr(keyring, "get_keyring", Backend)
    monkeypatch.setattr(
        setup, "OS_KEYRING_BACKENDS", {f"{Backend.__module__}.{Backend.__qualname__}"}
    )
    monkeypatch.setattr(setup, "Secrets", ExtendedSecrets)
    return records


def test_quickstart_and_status(
    store: dict[tuple[str, str], str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    prompt = Mock(return_value=VALUE)
    plain = Mock(side_effect=AssertionError)
    monkeypatch.setattr(setup, "getpass", prompt)
    monkeypatch.setattr("builtins.input", plain)
    assert setup.main(["quickstart"]) == 0
    assert setup.main(["quickstart"]) == 0
    assert store == {(Settings().keyring_service, ALIAS): VALUE}
    quick = capsys.readouterr()
    assert "EXTRA" not in quick.out and VALUE not in quick.out + quick.err
    assert setup.main(["status"]) == 0
    prompt.assert_called_once()
    plain.assert_not_called()
    output = capsys.readouterr()
    assert f"{ALIAS} (required)" in output.out and "EXTRA (optional)" in output.out
    assert VALUE not in output.out + output.err


def test_all_and_custom_group(
    store: dict[tuple[str, str], str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("builtins.input", Mock(side_effect=["demo", "8123", ""]))
    monkeypatch.setattr(setup, "getpass", Mock(side_effect=[VALUE, "", "extra-value"]))
    assert setup.main(["all"]) == 0
    assert Settings().app_id == "demo"
    assert Settings().port == 8123
    assert store == {("demo.dev", ALIAS): VALUE}
    assert setup.main(["group", "integration"]) == 0
    assert store["demo.dev", "EXTRA"] == "extra-value"
    saved = settings.SETTINGS_PATH.read_text()
    assert VALUE not in saved and "extra-value" not in saved
    monkeypatch.setenv("PORT", "9000")
    assert Settings().port == 9000


def test_azure_setup_only_reads_development_vault(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "dev")
    monkeypatch.setenv("SECRET_PROVIDER", "azure")
    monkeypatch.setenv("KEY_VAULT_URL", "https://development.vault.azure.net")
    vault = Mock()
    vault.get_secret.return_value.value = VALUE
    monkeypatch.setattr(azure.identity, "AzureCliCredential", Mock())
    monkeypatch.setattr(azure.keyvault.secrets, "SecretClient", Mock(return_value=vault))
    prompt = Mock()
    monkeypatch.setattr(setup, "getpass", prompt)
    assert setup.main(["quickstart"]) == 0
    monkeypatch.setenv("APP_ENV", "prod")
    assert setup.main(["quickstart"]) != 0
    vault.get_secret.assert_called_once_with("backend-service-secret")
    vault.set_secret.assert_not_called()
    prompt.assert_not_called()


def test_new_required_setting_is_prompted_once_and_persisted(
    store: dict[tuple[str, str], str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    class ExtendedSettings(Settings):
        region_name: str = Field(json_schema_extra={"group": "basic", "quickstart": True})

    monkeypatch.delenv("REGION_NAME", raising=False)
    monkeypatch.setattr(settings, "Settings", ExtendedSettings)
    monkeypatch.setattr(setup, "Settings", ExtendedSettings)
    store[Settings().keyring_service, ALIAS] = VALUE
    prompt = Mock(return_value="east")
    monkeypatch.setattr("builtins.input", prompt)
    assert setup.main(["quickstart"]) == 0
    assert ExtendedSettings.model_validate({}).region_name == "east"
    assert setup.main(["quickstart"]) == 0
    capsys.readouterr()
    assert setup.main(["status"]) == 0
    assert "REGION_NAME (required)" in capsys.readouterr().out
    prompt.assert_called_once()


def test_azure_group_rejects_invalid_vault_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "dev")
    monkeypatch.setenv("SECRET_PROVIDER", "azure")
    monkeypatch.delenv("KEY_VAULT_URL", raising=False)
    monkeypatch.setattr("builtins.input", Mock(return_value="http://example.test"))
    assert setup.main(["group", "azure"]) != 0
    assert not settings.SETTINGS_PATH.exists()
