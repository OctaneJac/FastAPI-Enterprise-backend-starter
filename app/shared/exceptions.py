"""
For shared exceptions across the app. Domain specific exceptions are added to modules/domain"""

from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from app.shared.responses import ResponseService

class ExceptionService:
    @staticmethod
    async def http_exception(request: Request, exc: HTTPException) -> JSONResponse:
        response = ResponseService.error(str(exc.detail), exc.status_code)
        response.headers.update(exc.headers or {})
        return response

    @staticmethod
    def register(app: FastAPI) -> None:
        app.add_exception_handler(HTTPException, ExceptionService.http_exception)