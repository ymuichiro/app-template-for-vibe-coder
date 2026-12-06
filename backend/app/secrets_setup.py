"""開発用のシークレットを OS の資格情報ストアへ対話登録する。"""

import sys
from getpass import GetPassWarning, getpass
from warnings import catch_warnings, simplefilter

import keyring
from pydantic import ValidationError

from app.settings import KEYRING_PROVIDER, Secrets, Settings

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
    """シークレットの値を含まない登録エラー。"""


def _register_missing(service: str) -> None:
    backend = keyring.get_keyring()
    backend_type = type(backend)
    backend_name = f"{backend_type.__module__}.{backend_type.__qualname__}"
    if backend_name not in OS_KEYRING_BACKENDS:
        raise SetupError(
            "Keyring で macOS キーチェーン、Secret Service、または KWallet を選択してください。"
        )

    print(f"登録先のサービス名は {service} です。", flush=True)
    values: dict[str, str] = {}
    pending: list[str] = []
    for alias, field in Secrets.fields_by_alias():
        value = backend.get_password(service, alias)
        if value is None:
            if field.description:
                print(field.description, flush=True)
            value = getpass(f"{alias} の値を入力してください（非表示）: ")
            pending.append(alias)
        else:
            print(f"{alias} は登録済みです。", flush=True)
        if not value:
            raise SetupError(f"{alias} に空の値は使えません。")
        values[alias] = value

    Secrets.model_validate(values)
    for alias in pending:
        if backend.get_password(service, alias) is not None:
            raise SetupError(f"{alias} は入力中に登録されました。コマンドを再実行してください。")
        # Keyring's metaclass wraps the declared method with an untyped function.
        backend.set_password(service, alias, values[alias])  # pyright: ignore[reportUnknownMemberType]
        print(f"{alias} を登録しました。", flush=True)


def main() -> int:
    try:
        settings = Settings()
        if settings.app_env != "dev" or settings.secret_provider != KEYRING_PROVIDER:
            raise SetupError("このコマンドは開発用 Keyring の登録専用です。")
        with catch_warnings():
            simplefilter("error", GetPassWarning)
            _register_missing(settings.keyring_service)
    except SetupError as error:
        message = str(error)
    except ValidationError:
        message = "開発環境の設定または入力値が設定条件を満たしていません。"
    except (EOFError, GetPassWarning):
        message = "値を非表示で入力できるターミナルから実行してください。"
    except KeyboardInterrupt:
        print("\nシークレットの登録を中止しました。", file=sys.stderr)
        return 130
    except Exception:
        message = "シークレットの登録に失敗しました。Keyring の設定を確認してください。"
    else:
        return 0
    print(message, file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
