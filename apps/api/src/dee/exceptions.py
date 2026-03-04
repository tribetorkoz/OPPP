"""DEE Custom Exceptions."""


class DEEException(Exception):
    """Base exception for DEE."""

    def __init__(self, message: str, code: str = "internal_error", status_code: int = 500):
        self.message = message
        self.code = code
        self.status_code = status_code
        super().__init__(message)


class NotFoundException(DEEException):
    """Resource not found."""

    def __init__(self, resource: str, resource_id: str):
        super().__init__(
            message=f"{resource} not found: {resource_id}",
            code="not_found",
            status_code=404,
        )


class UnauthorizedException(DEEException):
    """Unauthorized access."""

    def __init__(self, message: str = "Unauthorized"):
        super().__init__(message=message, code="unauthorized", status_code=401)


class ForbiddenException(DEEException):
    """Forbidden access."""

    def __init__(self, message: str = "Forbidden"):
        super().__init__(message=message, code="forbidden", status_code=403)


class ValidationException(DEEException):
    """Validation error."""

    def __init__(self, message: str):
        super().__init__(message=message, code="validation_error", status_code=422)


class RateLimitException(DEEException):
    """Rate limit exceeded."""

    def __init__(self, message: str = "Rate limit exceeded"):
        super().__init__(message=message, code="rate_limit_exceeded", status_code=429)


class ProcessingException(DEEException):
    """Document processing error."""

    def __init__(self, message: str):
        super().__init__(message=message, code="processing_error", status_code=500)
