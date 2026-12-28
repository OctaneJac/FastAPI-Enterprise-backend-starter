"""
For shared exceptions across the app. Domain specific exceptions are added to modules/domain"""

from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from app.shared.responses import ResponseService

class AppError(Exception):
    """Base for errors that know their own HTTP response.

    Subclasses set the class attributes, so raising one anywhere is enough:
    the handler below turns it into a response.
    """

    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    message: str = "Internal server error"
    headers: dict[str, str] | None = None

    def __init__(self, message: str | None = None, **extra: Any) -> None:
        self.message = message or self.message
        self.extra = extra # extra fields for the response body
        super().__init__(self.message)

class ExceptionService:
    @staticmethod
    async def app_error(request: Request, exc: AppError) -> JSONResponse:
        response = ResponseService.error(exc.message, exc.status_code, **exc.extra)
        response.headers.update(exc.headers or {})
        return response

    @staticmethod
    async def http_exception(request: Request, exc: HTTPException) -> JSONResponse:
        response = ResponseService.error(str(exc.detail), exc.status_code)
        response.headers.update(exc.headers or {})
        return response

    @staticmethod
    def register(app: FastAPI) -> None:
        app.add_exception_handler(AppError, ExceptionService.app_error)
        app.add_exception_handler(HTTPException, ExceptionService.http_exception)
