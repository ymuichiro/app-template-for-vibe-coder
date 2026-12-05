"""Bare App Proxy v1 接続契約。JWT・OAuth・Session を再実装しない。"""

import hmac
import re
from typing import Annotated, cast

from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel, SecretStr

from app.settings import Secrets


class AuthenticatedUser(BaseModel):
    id: str


def _single_header(request: Request, name: str) -> str:
    values = request.headers.getlist(name)
    if len(values) != 1 or not values[0]:
        raise HTTPException(status_code=401, detail="Unauthorized")
    return values[0]


def _verify_service(request: Request, expected: SecretStr) -> None:
    provided = _single_header(request, "X-Bap-Service-Token")
    if not hmac.compare_digest(
        provided.encode("utf-8"), expected.get_secret_value().encode("utf-8")
    ):
        raise HTTPException(status_code=401, detail="Unauthorized")


def require_user(request: Request) -> AuthenticatedUser:
    secrets = cast(Secrets, request.app.state.secrets)
    _verify_service(request, secrets.backend_service_secret)
    principal = _single_header(request, "X-Authenticated-User")
    if re.fullmatch(r"p1_[0-9a-f]{64}", principal) is None:
        raise HTTPException(status_code=401, detail="Unauthorized")
    return AuthenticatedUser(id=principal)


def require_hook(request: Request) -> None:
    secrets = cast(Secrets, request.app.state.secrets)
    _verify_service(request, secrets.hook_service_secret)


User = Annotated[AuthenticatedUser, Depends(require_user)]
