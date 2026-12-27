from collections.abc import Iterator
from typing import cast
from unittest.mock import Mock, call

import azure.identity
import azure.keyvault.secrets
import keyring
import pytest
from fastapi.testclient import TestClient
from pydantic import Field, SecretBytes

from app.main import app
from app.settings import AZURE_PROVIDER, KEYRING_PROVIDER, Secrets, Settings

BACKEND = "b" * 40
USER = "proxy-issued-id"
ADDED_VALUE = "test-only"


class AppSecrets(Secrets):
    app_api_key: SecretBytes = Field(validation_alias="APP_TEST_API_KEY")


@pytest.fixture
def keyring_backend(monkeypatch: pytest.MonkeyPatch) -> Mock:
    monkeypatch.setenv("APP_ENV", "dev")
    monkeypatch.setenv("APP_ID", "com.example.test")
    monkeypatch.setenv("SECRET_PROVIDER", KEYRING_PROVIDER)
    backend = Mock(spec_set=["get_password"])
    backend.get_password.return_value = BACKEND
    monkeypatch.setattr(keyring, "get_keyring", lambda: backend)
    return backend


@pytest.fixture
def client(keyring_backend: Mock) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


def test_default_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SECRET_PROVIDER", raising=False)
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("APP_ID", raising=False)
    settings = Settings()
    assert settings.secret_provider == KEYRING_PROVIDER
    assert settings.keyring_service == "com.example.app-template.dev"


def test_production_cannot_use_keyring(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "prod")
    monkeypatch.setenv("SECRET_PROVIDER", KEYRING_PROVIDER)
    with pytest.raises(ValueError, match="Production requires"):
        Settings()


def test_added_secret_is_loaded_from_keyring(keyring_backend: Mock) -> None:
    keyring_backend.get_password.side_effect = [BACKEND, ADDED_VALUE]

    assert AppSecrets.load().app_api_key.get_secret_value() == ADDED_VALUE.encode()
    assert keyring_backend.get_password.call_args_list == [
        call("com.example.test.dev", "BACKEND_SERVICE_SECRET"),
        call("com.example.test.dev", "APP_TEST_API_KEY"),
    ]


@pytest.mark.parametrize("app_env", ["dev", "prod"])
def test_azure_credential_follows_app_env(monkeypatch: pytest.MonkeyPatch, app_env: str) -> None:
    vault_url = "https://vault.example.test"
    monkeypatch.setenv("APP_ENV", app_env)
    monkeypatch.setenv("SECRET_PROVIDER", AZURE_PROVIDER)
    monkeypatch.setenv("KEY_VAULT_URL", vault_url)
    monkeypatch.setenv("AZURE_CLIENT_ID", "example-client")
    cli = Mock()
    identity = Mock()
    client = Mock()
    client.return_value.get_secret.side_effect = [Mock(value=BACKEND), Mock(value=ADDED_VALUE)]
    monkeypatch.setattr(azure.identity, "AzureCliCredential", cli)
    monkeypatch.setattr(azure.identity, "ManagedIdentityCredential", identity)
    monkeypatch.setattr(azure.keyvault.secrets, "SecretClient", client)

    secrets = AppSecrets.load()
    assert secrets.backend_service_secret.get_secret_value() == BACKEND
    assert secrets.app_api_key.get_secret_value() == ADDED_VALUE.encode()

    if app_env == "dev":
        cli.assert_called_once_with()
        identity.assert_not_called()
        credential = cli.return_value
    else:
        identity.assert_called_once_with(client_id="example-client")
        cli.assert_not_called()
        credential = identity.return_value
    client.assert_called_once_with(vault_url=vault_url, credential=credential)
    assert client.return_value.get_secret.call_args_list == [
        call("backend-service-secret"),
        call("app-test-api-key"),
    ]


def test_missing_secret_stops_startup(
    monkeypatch: pytest.MonkeyPatch, keyring_backend: Mock
) -> None:
    keyring_backend.get_password.return_value = None
    monkeypatch.setenv("BACKEND_SERVICE_SECRET", "x" * 40)

    with pytest.raises(RuntimeError, match="Missing required secret"), TestClient(app):
        pass


def test_provider_error_is_redacted(keyring_backend: Mock) -> None:
    keyring_backend.get_password.side_effect = RuntimeError("provider details")

    with pytest.raises(RuntimeError, match="Cannot retrieve BACKEND_SERVICE_SECRET") as error:
        Secrets.load()

    assert error.value.__suppress_context__


def test_profile_reuses_single_keyring_read(client: TestClient, keyring_backend: Mock) -> None:
    headers = {"X-Bap-Service-Token": BACKEND, "X-Authenticated-User": USER}
    for _ in range(2):
        result = client.get("/api/me", headers=headers)
        assert result.status_code == 200
        assert result.json() == {"user_id": USER}
    keyring_backend.get_password.assert_called_once_with(
        "com.example.test.dev", "BACKEND_SERVICE_SECRET"
    )


@pytest.mark.parametrize(
    "headers",
    [
        [("X-Authenticated-User", USER)],
        [("X-Bap-Service-Token", "x" * 40), ("X-Authenticated-User", USER)],
        [("X-Bap-Service-Token", BACKEND), ("X-Authenticated-User", "")],
        [
            ("X-Bap-Service-Token", BACKEND),
            ("X-Authenticated-User", USER),
            ("X-Authenticated-User", USER),
        ],
    ],
)
def test_invalid_proxy_headers(client: TestClient, headers: list[tuple[str, str]]) -> None:
    assert client.get("/api/me", headers=headers).status_code == 401


def test_private_paths_are_omitted_from_schema() -> None:
    paths = cast(dict[str, object], app.openapi()["paths"])
    assert "/health" not in paths
    assert all(not path.startswith("/internal/") for path in paths)
