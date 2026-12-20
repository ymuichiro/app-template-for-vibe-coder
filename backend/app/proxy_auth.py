"""Verify Bare App Proxy v1 service credentials and read the user ID."""

import hmac
from typing import Annotated, cast

from fastapi import Depends, HTTPException, Request

from app.settings import Secrets


def _single_header(request: Request, name: str) -> str:
    values = request.headers.getlist(name)
    if len(values) != 1:
        raise HTTPException(status_code=401, detail="Unauthorized")
    return values[0]


def require_user(request: Request) -> str:
    secrets = cast(Secrets, request.app.state.secrets)
    provided = _single_header(request, "X-Bap-Service-Token")
    principal = _single_header(request, "X-Authenticated-User")
    if not principal or not hmac.compare_digest(
        provided.encode("utf-8"), secrets.backend_service_secret.get_secret_value().encode("utf-8")
    ):
        raise HTTPException(status_code=401, detail="Unauthorized")
    return principal


UserId = Annotated[str, Depends(require_user)]
