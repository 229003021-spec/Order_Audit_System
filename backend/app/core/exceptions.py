from fastapi import HTTPException, status


class AppError(HTTPException):
    def __init__(self, detail: str, status_code: int = status.HTTP_400_BAD_REQUEST, code: str = "APP_ERROR"):
        super().__init__(status_code=status_code, detail=detail)
        self.code = code


class InsufficientStockError(AppError):
    def __init__(self, detail: str):
        super().__init__(detail=detail, status_code=status.HTTP_409_CONFLICT, code="INSUFFICIENT_STOCK")


class DuplicateRequestError(AppError):
    def __init__(self, detail: str):
        super().__init__(detail=detail, status_code=status.HTTP_409_CONFLICT, code="DUPLICATE_REQUEST")


class PermissionDeniedError(AppError):
    def __init__(self, detail: str = "Insufficient permissions for this action"):
        super().__init__(detail=detail, status_code=status.HTTP_403_FORBIDDEN, code="PERMISSION_DENIED")


class NotFoundError(AppError):
    def __init__(self, detail: str):
        super().__init__(detail=detail, status_code=status.HTTP_404_NOT_FOUND, code="NOT_FOUND")


class ValidationError(AppError):
    def __init__(self, detail: str):
        super().__init__(detail=detail, status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, code="VALIDATION_ERROR")
