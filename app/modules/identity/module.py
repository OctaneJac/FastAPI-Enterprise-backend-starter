"""Public entry point of the identity module."""

from fastapi import FastAPI

from app.core.settings import get_settings
from app.modules.identity.api.routes import router


def register(app: FastAPI) -> None:
    app.include_router(router, prefix=f"api/")
