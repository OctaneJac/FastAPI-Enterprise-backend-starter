"""Shared response service
This module provides a centralized service for creating HTTP responses.
It follows the DRY principle by providing reusable response formatting
and status code management across the application.
"""

from typing import Any, Dict, List, Optional

from fastapi import status as http_status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, Response

class ResponseService:
    @staticmethod
    def json_response(
        content: Dict[str, Any],
        status_code: int = http_status.HTTP_200_OK
    ) -> JSONResponse:
        """
        Create a JSON response with proper status code.

        Args:
            content: Response content
            status_code: HTTP status code

        Returns:
            JSONResponse object
        """
        return JSONResponse(
            content=jsonable_encoder(content),
            status_code=status_code
        )

    @staticmethod
    def success(
        data: Any = None,
        message: str = "operation completed successfully",
        status_code: int = http_status.HTTP_200_OK,
        **kwargs,
    ) -> JSONResponse:
        """
        Create a success response.

        Args:
            data: Response data
            message: Success message
            status_code: HTTP status code
            **kwargs: Additional response fields

        Returns:
            JSONResponse with standardized response
        """
        response = {
            "success": True,
            "message": message,
            "data": data,
            **kwargs
        }

        return ResponseService.json_response(
            content={k: v for k, v in response.items() if v is not None},
            status_code=status_code,
        )

    @staticmethod
    def error(
        message: str = "An error occurred",
        status_code: int = http_status.HTTP_400_BAD_REQUEST,
        errors: Optional[List[str]] = None,
        **kwargs
    ) -> JSONResponse:
        """
        Create an error response.

        Args:
            message: Error message
            status_code: HTTP status code
            errors: List of error strings
            **kwargs: Additional error fields

        Returns:
            JSONResponse with standardized error response
        """
        response = {
            "success": False,
            "message": message,
            "errors": errors,
            **kwargs
        }

        # Remove None values for cleaner responses
        return ResponseService.json_response(
            content={k: v for k, v in response.items() if v is not None},
            status_code=status_code,
        )

    @staticmethod
    def created(
        data: Any = None,
        message: str = "Resource created successfully",
        **kwargs
    ) -> JSONResponse:
        """
        Create a resource created response.

        Args:
            data: Created resource data
            message: Success message
            **kwargs: Additional response fields

        Returns:
            JSONResponse with creation success response
        """
        return ResponseService.success(
            data=data,
            message=message,
            status_code=http_status.HTTP_201_CREATED,
            **kwargs
        )

    @staticmethod
    def no_content() -> Response:
        """
        Create a no content response. A 204 cannot have a body.

        Returns:
            Empty Response with status 204
        """
        return Response(status_code=http_status.HTTP_204_NO_CONTENT)

    @staticmethod
    def unauthorized(
        message: str = "Authentication required",
        **kwargs
    ) -> JSONResponse:
        """
        Create an unauthorized response.

        Args:
            message: Error message
            **kwargs: Additional error fields

        Returns:
            JSONResponse with unauthorized error response
        """
        return ResponseService.error(
            message=message,
            status_code=http_status.HTTP_401_UNAUTHORIZED,
            **kwargs
        )

    @staticmethod
    def forbidden(
        message: str = "Access denied",
        **kwargs
    ) -> JSONResponse:
        """
        Create a forbidden response.

        Args:
            message: Error message
            **kwargs: Additional error fields

        Returns:
            JSONResponse with forbidden error response
        """
        return ResponseService.error(
            message=message,
            status_code=http_status.HTTP_403_FORBIDDEN,
            **kwargs
        )

    @staticmethod
    def not_found(
        message: str = "Resource not found",
        **kwargs
    ) -> JSONResponse:
        """
        Create a not found response.

        Args:
            message: Error message
            **kwargs: Additional error fields

        Returns:
            JSONResponse with not found error response
        """
        return ResponseService.error(
            message=message,
            status_code=http_status.HTTP_404_NOT_FOUND,
            **kwargs
        )

    @staticmethod
    def conflict(
        message: str = "Resource conflict",
        **kwargs
    ) -> JSONResponse:
        """
        Create a conflict response.

        Args:
            message: Error message
            **kwargs: Additional error fields

        Returns:
            JSONResponse with conflict error response
        """
        return ResponseService.error(
            message=message,
            status_code=http_status.HTTP_409_CONFLICT,
            **kwargs
        )

    @staticmethod
    def validation_error(
        message: str = "Validation failed",
        errors: Optional[List[str]] = None,
        **kwargs
    ) -> JSONResponse:
        """
        Create a validation error response.

        Args:
            message: Overall error message
            errors: List of individual error strings
            **kwargs: Additional error fields

        Returns:
            JSONResponse with validation error response
        """
        return ResponseService.error(
            message=message,
            status_code=http_status.HTTP_422_UNPROCESSABLE_CONTENT,
            errors=errors,
            **kwargs
        )

    @staticmethod
    def server_error(
        message: str = "Internal server error",
        **kwargs
    ) -> JSONResponse:
        """
        Create a server error response.

        Args:
            message: Error message
            **kwargs: Additional error fields

        Returns:
            JSONResponse with server error response
        """
        return ResponseService.error(
            message=message,
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            **kwargs
        )

    