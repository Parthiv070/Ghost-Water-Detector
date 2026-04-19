class APIException(Exception):
    def __init__(self, detail: str, status_code: int = 400, error_code: str | None = None):
        self.detail = detail
        self.status_code = status_code
        self.error_code = error_code or f"ERR_{status_code}"
        super().__init__(detail)


class ValidationError(APIException):
    def __init__(self, detail: str):
        super().__init__(detail, status_code=400, error_code="VALIDATION_ERROR")


class NotFoundError(APIException):
    def __init__(self, detail: str = "Resource not found"):
        super().__init__(detail, status_code=404, error_code="NOT_FOUND")


class ForbiddenError(APIException):
    def __init__(self, detail: str = "Forbidden"):
        super().__init__(detail, status_code=403, error_code="FORBIDDEN")


class ConflictError(APIException):
    def __init__(self, detail: str):
        super().__init__(detail, status_code=409, error_code="CONFLICT")
