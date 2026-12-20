from getpass import GetPassWarning
from unittest.mock import Mock
from warnings import warn

import keyring
import pytest
from pydantic import Field, SecretStr

from app import secrets_setup
from app.settings import Secrets

SERVICE = "com.example.secrets-setup-test.dev"
BACKEND_ALIAS = "BACKEND_SERVICE_SECRET"
EXTRA_ALIAS = "TEST_EXTRA_VALUE"
EXTRA_DESCRIPTION = "Enter the additional development secret."
BACKEND_VALUE = "b" * 40
EXTRA_VALUE = "e" * 40


class ExtendedSecrets(Secrets):
    extra_value: SecretStr = Field(
        validation_alias=EXTRA_ALIAS, description=EXTRA_DESCRIPTION, min_length=32
    )


@pytest.fixture
def store(monkeypatch: pytest.MonkeyPatch) -> dict[tuple[str, str], str]:
    monkeypatch.setenv("APP_ID", "com.example.secrets-setup-test")
    monkeypatch.setenv("APP_ENV", "dev")
    monkeypatch.setenv("SECRET_PROVIDER", "keyring")
    records: dict[tuple[str, str], str] = {}

    def get_password(service: str, alias: str) -> str | None:
        return records.get((service, alias))

    def set_password(service: str, alias: str, value: str) -> None:
        records[service, alias] = value

    backend = Mock(spec_set=["get_password", "set_password"])
    backend.get_password.side_effect = get_password
    backend.set_password.side_effect = set_password
    backend_class = type(backend)
    monkeypatch.setattr(
        secrets_setup,
        "OS_KEYRING_BACKENDS",
        frozenset({f"{backend_class.__module__}.{backend_class.__qualname__}"}),
    )
    monkeypatch.setattr(keyring, "get_keyring", lambda: backend)
    return records


def test_registers_declared_missing_field_and_skips_it_on_rerun(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    store: dict[tuple[str, str], str],
) -> None:
    store[SERVICE, BACKEND_ALIAS] = BACKEND_VALUE
    prompt = Mock(return_value=EXTRA_VALUE)
    monkeypatch.setattr(secrets_setup, "Secrets", ExtendedSecrets)
    monkeypatch.setattr(secrets_setup, "getpass", prompt)

    assert secrets_setup.main() == 0
    assert secrets_setup.main() == 0

    prompt.assert_called_once()
    assert EXTRA_ALIAS in str(prompt.call_args)
    assert ExtendedSecrets.load().extra_value.get_secret_value() == EXTRA_VALUE
    assert store == {(SERVICE, BACKEND_ALIAS): BACKEND_VALUE, (SERVICE, EXTRA_ALIAS): EXTRA_VALUE}
    output = capsys.readouterr()
    assert EXTRA_DESCRIPTION in output.out
    assert BACKEND_ALIAS in output.out
    assert BACKEND_VALUE not in output.out + output.err
    assert EXTRA_VALUE not in output.out + output.err


def test_invalid_input_is_not_saved_or_echoed(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    store: dict[tuple[str, str], str],
) -> None:
    invalid_value = "too-short-to-store"
    monkeypatch.setattr(secrets_setup, "Secrets", ExtendedSecrets)
    monkeypatch.setattr(secrets_setup, "getpass", Mock(side_effect=[BACKEND_VALUE, invalid_value]))

    assert secrets_setup.main() != 0
    assert not store
    output = capsys.readouterr()
    assert output.err
    assert invalid_value not in output.out + output.err
    assert BACKEND_VALUE not in output.out + output.err


@pytest.mark.parametrize("app_env", ["dev", "prod"])
def test_azure_settings_do_not_open_keyring(monkeypatch: pytest.MonkeyPatch, app_env: str) -> None:
    monkeypatch.setenv("APP_ENV", app_env)
    monkeypatch.setenv("SECRET_PROVIDER", "azure")
    get_keyring = Mock()
    prompt = Mock()
    monkeypatch.setattr(keyring, "get_keyring", get_keyring)
    monkeypatch.setattr(secrets_setup, "getpass", prompt)

    assert secrets_setup.main() != 0
    get_keyring.assert_not_called()
    prompt.assert_not_called()


def test_echo_fallback_aborts_before_reading_value(
    monkeypatch: pytest.MonkeyPatch,
    store: dict[tuple[str, str], str],
) -> None:
    read_with_echo = Mock(return_value=BACKEND_VALUE)

    def fallback_getpass(prompt: str) -> str:
        warn(prompt, GetPassWarning, stacklevel=2)
        return str(read_with_echo())

    monkeypatch.setattr(secrets_setup, "getpass", fallback_getpass)

    assert secrets_setup.main() != 0
    read_with_echo.assert_not_called()
    assert not store


def test_interruption_preserves_all_entries(
    monkeypatch: pytest.MonkeyPatch,
    store: dict[tuple[str, str], str],
) -> None:
    monkeypatch.setattr(secrets_setup, "Secrets", ExtendedSecrets)
    monkeypatch.setattr(
        secrets_setup, "getpass", Mock(side_effect=[BACKEND_VALUE, KeyboardInterrupt])
    )

    assert secrets_setup.main() == 130
    assert not store


def test_entry_added_during_prompt_is_preserved(
    monkeypatch: pytest.MonkeyPatch,
    store: dict[tuple[str, str], str],
) -> None:
    def enter_value(_prompt: str) -> str:
        store[SERVICE, BACKEND_ALIAS] = BACKEND_VALUE
        return EXTRA_VALUE

    monkeypatch.setattr(secrets_setup, "getpass", enter_value)

    assert secrets_setup.main() != 0
    assert store == {(SERVICE, BACKEND_ALIAS): BACKEND_VALUE}
