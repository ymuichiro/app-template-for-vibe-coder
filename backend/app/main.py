from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import APIRouter, Depends, FastAPI, HTTPException
from pydantic import BaseModel

from app.proxy_auth import User, require_hook, require_user
from app.settings import Secrets


class Health(BaseModel):
    status: Literal["ok"] = "ok"


class Profile(BaseModel):
    user_id: str


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    try:
        app.state.secrets = Secrets.model_validate({})
    except Exception:
        # Avoid tracebacks containing the provider or Pydantic input values.
        raise RuntimeError(
            "Secret initialization failed; check provider and registration"
        ) from None
    try:
        yield
    finally:
        del app.state.secrets


app = FastAPI(
    title="Application template",
    version="0.1.0",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    debug=False,
)

api = APIRouter(prefix="/api", dependencies=[Depends(require_user)])


@api.get("/me", response_model=Profile, operation_id="getProfile")
def profile(user: User) -> Profile:
    return Profile(user_id=user.id)


app.include_router(api)


@app.get("/health", response_model=Health, include_in_schema=False)
def health() -> Health:
    return Health()


# Storage is opt-in. Fail closed until durable business authorization is implemented.
# Proxy sends file metadata only; do not accept file bytes or paths here.
@app.post(
    "/internal/storage/authorize",
    dependencies=[Depends(require_hook)],
    include_in_schema=False,
)
def authorize_storage() -> None:
    raise HTTPException(status_code=403, detail="Storage not enabled")


@app.post(
    "/internal/storage/completed",
    dependencies=[Depends(require_hook)],
    include_in_schema=False,
)
def complete_storage() -> None:
    raise HTTPException(status_code=503, detail="Storage not enabled")
