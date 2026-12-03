class AppError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def bad_request(message: str) -> AppError:
    return AppError("bad_request", message, 400)


def unauthorized(message: str = "Sign in required") -> AppError:
    return AppError("unauthorized", message, 401)


def forbidden(message: str = "You do not have permission for this action") -> AppError:
    return AppError("forbidden", message, 403)


def not_found(message: str = "Record not found") -> AppError:
    return AppError("not_found", message, 404)


def conflict(message: str) -> AppError:
    return AppError("conflict", message, 409)
