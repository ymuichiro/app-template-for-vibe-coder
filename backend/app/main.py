from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI
from pydantic import BaseModel

from app.proxy_auth import UserId, require_user
from app.settings import Secrets


class Profile(BaseModel):
    user_id: str


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    app.state.secrets = Secrets.load()
    try:
        yield
    finally:
        del app.state.secrets


app = FastAPI(
    title="Application template",
    version="0.1.0",
    lifespan=lifespan,
    openapi_url=None,
)

api = APIRouter(prefix="/api", dependencies=[Depends(require_user)])


@api.get("/me", operation_id="getProfile")
def profile(user_id: UserId) -> Profile:
    return Profile(user_id=user_id)


app.include_router(api)


@app.get("/health", include_in_schema=False)
def health() -> dict[str, str]:
    return {"status": "ok"}
