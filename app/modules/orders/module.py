"""Public entry point of the orders module."""

from fastapi import FastAPI

from app.modules.orders.api.routes import router


def register(app: FastAPI) -> None:
    app.include_router(router, prefix="/api")
