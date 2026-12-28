"""One response shape for the whole API: success, message, then data or errors.

For error cases raise an AppError subclass (see shared/exceptions.py) rather
than building the response by hand.
"""

from typing import Any

from fastapi import status as http_status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, Response


class ResponseService:
    @staticmethod
    def _json(body: dict[str, Any], status_code: int) -> JSONResponse:
        # Fields that are None are left out.
        content = {k: v for k, v in body.items() if v is not None}
        return JSONResponse(jsonable_encoder(content), status_code=status_code)

    @staticmethod
    def success(
        data: Any = None,
        message: str = "operation completed successfully",
        status_code: int = http_status.HTTP_200_OK,
        **kwargs,
    ) -> JSONResponse:
        body = {"success": True, "message": message, "data": data, **kwargs}
        return ResponseService._json(body, status_code)

    @staticmethod
    def error(
        message: str = "An error occurred",
        status_code: int = http_status.HTTP_400_BAD_REQUEST,
        errors: list[str] | None = None,
        **kwargs,
    ) -> JSONResponse:
        body = {"success": False, "message": message, "errors": errors, **kwargs}
        return ResponseService._json(body, status_code)

    @staticmethod
    def no_content() -> Response:
        """A 204 cannot have a body."""
        return Response(status_code=http_status.HTTP_204_NO_CONTENT)
