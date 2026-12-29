from fastapi import status
from app.shared.exceptions import AppError

class EventNotPublishedError(AppError):
    """kafka is unreachable or refused the event"""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    message = "This event could not be accepted, please try again"