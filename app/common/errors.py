"""Єдина ієрархія помилок застосунку (мапиться на HTTP-коди у контролерах)."""


class AppError(Exception):
    """Базова помилка бізнес-логіки."""
    status = 400
    code = "bad_request"

    def __init__(self, message, code=None):
        super().__init__(message)
        self.message = message
        if code:
            self.code = code


class ValidationError(AppError):
    status, code = 400, "validation_error"


class AuthError(AppError):
    status, code = 401, "unauthorized"


class ForbiddenError(AppError):
    status, code = 403, "forbidden"


class NotFoundError(AppError):
    status, code = 404, "not_found"


class ConflictError(AppError):
    status, code = 409, "conflict"
