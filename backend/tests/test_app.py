from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app import settings
from app.main import app
from app.settings import Secrets, Settings

# Synthetic values only; no live credentials.
BACKEND = "b" * 40
HOOK = "h" * 40
USER = "p1_" + "a" * 64


@pytest.fixture
def reader(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    calls: list[str] = []
    values = {"BACKEND_SERVICE_SECRET": BACKEND, "HOOK_SERVICE_SECRET": HOOK}

    def read(name: str) -> str | None:
        calls.append(name)
        return values.get(name)

    def make_reader(_: Settings) -> settings.SecretReader:
        return read

    monkeypatch.setattr(settings, "make_reader", make_reader)
    return calls


@pytest.fixture
def client(reader: list[str]) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client
    assert reader == ["BACKEND_SERVICE_SECRET", "HOOK_SERVICE_SECRET"]


def test_default_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SECRET_PROVIDER", raising=False)
    monkeypatch.delenv("APP_ENV", raising=False)
    assert Settings().secret_provider == settings.KEYRING_PROVIDER


def test_production_cannot_use_keyring(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "prod")
    monkeypatch.setenv("SECRET_PROVIDER", "keyring")
    with pytest.raises(ValueError, match="Production requires"):
        Settings()


def test_environment_secret_is_ignored(monkeypatch: pytest.MonkeyPatch, reader: list[str]) -> None:
    monkeypatch.setenv("BACKEND_SERVICE_SECRET", "x" * 40)
    assert Secrets.model_validate({}).backend_service_secret.get_secret_value() == BACKEND
    assert reader == ["BACKEND_SERVICE_SECRET", "HOOK_SERVICE_SECRET"]


def test_missing_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    def empty_reader(_: Settings) -> settings.SecretReader:
        return lambda _: None

    monkeypatch.setattr(settings, "make_reader", empty_reader)
    monkeypatch.setenv("BACKEND_SERVICE_SECRET", "x" * 40)
    with pytest.raises(RuntimeError, match="Missing required secret"):
        Secrets.model_validate({})


def test_valid_proxy_and_cache(client: TestClient) -> None:
    headers = {"X-Bap-Service-Token": BACKEND, "X-Authenticated-User": USER}
    for _ in range(2):
        result = client.get("/api/me", headers=headers)
        assert result.status_code == 200
        assert result.json() == {"user_id": USER}


def test_spoofed_identity(client: TestClient) -> None:
    assert client.get("/api/me", headers={"X-Authenticated-User": USER}).status_code == 401
    assert (
        client.get(
            "/api/me", headers={"X-Authenticated-User": USER, "X-Bap-Service-Token": HOOK}
        ).status_code
        == 401
    )


def test_duplicate_and_invalid_headers(client: TestClient) -> None:
    assert (
        client.get(
            "/api/me",
            headers=[
                ("X-Bap-Service-Token", BACKEND),
                ("X-Authenticated-User", USER),
                ("X-Authenticated-User", USER),
            ],
        ).status_code
        == 401
    )
    assert (
        client.get(
            "/api/me", headers={"X-Bap-Service-Token": BACKEND, "X-Authenticated-User": "../admin"}
        ).status_code
        == 401
    )


def test_storage_fails_closed(client: TestClient) -> None:
    path = "/internal/storage/authorize"
    assert client.post(path, headers={"X-Bap-Service-Token": BACKEND}).status_code == 401
    assert client.post(path, headers={"X-Bap-Service-Token": HOOK}).status_code == 403
    assert (
        client.post(
            "/internal/storage/completed", headers={"X-Bap-Service-Token": HOOK}
        ).status_code
        == 503
    )


@pytest.mark.parametrize(
    "path",
    [
        "/api/%2e%2e/%2e%2e/etc/passwd",
        "/api/%2fetc%2fpasswd",
        "/api/..%5c..%5cetc%5cpasswd",
        "/api/%252e%252e/%252e%252e/etc/passwd",
    ],
)
def test_path_traversal_is_not_a_file_endpoint(client: TestClient, path: str) -> None:
    response = client.get(
        path, headers={"X-Bap-Service-Token": BACKEND, "X-Authenticated-User": USER}
    )
    assert response.status_code in {400, 403, 404}
    assert "root:x:" not in response.text


def test_only_public_api_in_schema() -> None:
    assert set(app.openapi()["paths"]) == {"/api/me"}
