

class AppError(Exception):
    status_code = 400
    code = "bad_request"

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class ForbiddenError(AppError):
    status_code = 403
    code = "forbidden"


class InvalidStateError(AppError):
    status_code = 409
    code = "invalid_state"


class ConditionError(AppError):
    status_code = 422
    code = "condition_failed"
