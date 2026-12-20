"""Configure development settings and secrets from their model definitions."""

import sys
from functools import partial
from getpass import GetPassWarning, getpass
from urllib.parse import urlsplit
from warnings import catch_warnings, simplefilter

import keyring
from pydantic import ValidationError
from pydantic.fields import FieldInfo
from pydantic_settings import EnvSettingsSource

from app.settings import (
    KEYRING_PROVIDER,
    Secrets,
    Settings,
    load_overrides,
    required_for,
    save_overrides,
    secret_reader,
)

OS_KEYRING_BACKENDS = frozenset(
    {
        "keyring.backends.macOS.Keyring",
        "keyring.backends.SecretService.Keyring",
        "keyring.backends.libsecret.Keyring",
        "keyring.backends.kwallet.DBusKeyring",
        "keyring.backends.kwallet.DBusKeyringKWallet4",
    }
)


class SetupError(Exception):
    """A setup error safe to display without revealing secret values."""


def _group(field: FieldInfo) -> str:
    extra = field.json_schema_extra
    return str(extra.get("group", "basic")) if extra and not callable(extra) else "basic"


def _selected(mode: str, field: FieldInfo, required: bool) -> bool:
    if mode == "quickstart":
        extra = field.json_schema_extra
        return required or bool(extra and not callable(extra) and extra.get("quickstart"))
    return mode in ("all", "status", "secrets") or mode == f"group:{_group(field)}"


def _choose(args: list[str]) -> str:
    groups = sorted(
        {_group(f) for f in (*Settings.model_fields.values(), *Secrets.model_fields.values())}
    )
    if not args:
        print("1. Quickstart   2. All settings   3. Select group   4. Status")
        choice = input("Choose [1]: ").strip() or "1"
        if choice == "3":
            args = ["group", input(f"Group ({', '.join(groups)}): ").strip()]
        else:
            args = [{"1": "quickstart", "2": "all", "4": "status"}.get(choice, choice)]
    if len(args) == 2 and args[0] == "group" and args[1] in groups:
        return f"group:{args[1]}"
    if len(args) == 1 and args[0] in ("all", "status", "quickstart", "secrets"):
        return args[0]
    raise SetupError(f"Choose quickstart, all, status or group ({', '.join(groups)}).")


def _show(name: str, field: FieldInfo, required: bool, state: str) -> None:
    label = "required" if required else "optional"
    print(f"[{_group(field)}] {name} ({label}) — {state}", flush=True)
    if field.description:
        print(f"  {field.description}", flush=True)


def _settings(mode: str, local: dict[str, object]) -> Settings:
    env = EnvSettingsSource(Settings)()
    if env.get("app_env", "dev") != "dev":
        raise SetupError("Setup is for development only.")
    current = Settings.model_construct().model_dump() | local | env
    for name, field in Settings.model_fields.items():
        provider = str(current["secret_provider"])
        required = required_for(field, name, provider)
        if mode == "secrets" or not (
            _selected(mode, field, required)
            or (name == "key_vault_url" and required and mode == "group:basic")
        ):
            continue
        value = current.get(name)
        source = "environment" if name in env else "local" if name in local else "default"
        state = f"{source}: {value}" if value is not None else "missing"
        _show(name.upper(), field, required, state)
        if mode == "status" or name in env or name in ("app_env", "azure_client_id"):
            continue
        if mode == "quickstart" and (not required or value is not None):
            continue
        if (
            name == "key_vault_url"
            and provider == KEYRING_PROVIDER
            and mode != f"group:{_group(field)}"
        ):
            continue
        answer = input(f"{name.upper()} (Enter to keep): ").strip()
        if answer:
            local[name] = current[name] = answer
    settings = Settings.model_validate(current)
    if settings.key_vault_url is not None or settings.secret_provider != KEYRING_PROVIDER:
        url = urlsplit(settings.key_vault_url or "")
        if url.scheme != "https" or not url.hostname:
            raise SetupError("Azure requires an HTTPS KEY_VAULT_URL.")
    return settings


def _secrets(mode: str, settings: Settings) -> None:
    fields = [
        (alias, field)
        for alias, field in Secrets.fields_by_alias()
        if _selected(mode, field, field.is_required())
    ]
    if not fields:
        return
    service = settings.keyring_service
    backend = None
    if settings.secret_provider == KEYRING_PROVIDER:
        backend = keyring.get_keyring()
        backend_type = type(backend)
        backend_name = f"{backend_type.__module__}.{backend_type.__qualname__}"
        if backend_name not in OS_KEYRING_BACKENDS:
            raise SetupError("Select macOS Keychain, Secret Service, or KWallet in Keyring.")
        print(f"Using Keyring service {service}.", flush=True)
    elif mode == "secrets":
        raise SetupError("This command requires the development Keyring provider.")
    read = secret_reader(settings) if backend is None else partial(backend.get_password, service)
    values: dict[str, str] = {}
    pending: list[str] = []
    for alias, field in fields:
        value = read(alias)
        required = field.is_required()
        _show(alias, field, required, "secret, registered" if value else "secret, missing")
        if mode == "status":
            continue
        if value is None and backend and (required or mode != "quickstart"):
            value = getpass(f"Enter {alias} (input hidden): ")
            if value:
                pending.append(alias)
        if value:
            values[alias] = value
        elif required:
            if backend is None:
                raise SetupError(f"Register {alias} in the development Key Vault.")
            raise SetupError(f"{alias} requires a value.")
    if mode == "status":
        return
    try:
        Secrets.model_validate(values)
    except ValidationError as error:
        if any(e["type"] != "missing" or e["loc"][0] in dict(fields) for e in error.errors()):
            raise
    if backend is None:
        return
    for alias in pending:
        if backend.get_password(service, alias) is not None:
            raise SetupError(f"{alias} was registered during setup. Run the command again.")
        # Keyring's metaclass wraps the declared method with an untyped function.
        backend.set_password(service, alias, values[alias])  # pyright: ignore[reportUnknownMemberType]
        print(f"Registered {alias}.", flush=True)


def main(args: list[str] | None = None) -> int:
    try:
        mode = _choose(args if args is not None else ["secrets"])
        local = load_overrides()
        original = local.copy()
        settings = _settings(mode, local)
        with catch_warnings():
            simplefilter("error", GetPassWarning)
            _secrets(mode, settings)
        if local != original:
            save_overrides(
                local
                | {
                    name: getattr(settings, name)
                    for name in local
                    if local[name] != original.get(name)
                }
            )
    except SetupError as error:
        message = str(error)
    except ValidationError as error:
        names = [str(e["loc"][0]) for e in error.errors() if e["loc"]]
        message = f"Check input for {', '.join(names)}." if names else "Check development settings."
    except (EOFError, GetPassWarning):
        message = "Run this command in a terminal that supports hidden input."
    except KeyboardInterrupt:
        print("\nSetup canceled.", file=sys.stderr)
        return 130
    except Exception:
        message = "Setup failed. Check your settings and secret provider."
    else:
        if mode != "status":
            print("Setup complete.")
        return 0
    print(message, file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
