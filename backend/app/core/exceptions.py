from __future__ import annotations


class AppError(Exception):
    """Base application error with an HTTP-friendly status code."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class NotFoundError(AppError):
    def __init__(self, message: str = "Requested resource was not found.") -> None:
        super().__init__(message=message, status_code=404)


class ValidationError(AppError):
    def __init__(self, message: str = "Invalid request payload.") -> None:
        super().__init__(message=message, status_code=422)


class ProcessingError(AppError):
    def __init__(self, message: str = "Song processing failed.") -> None:
        super().__init__(message=message, status_code=500)
