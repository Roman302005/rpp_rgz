"""Ошибки обработки действий."""


class AppError(Exception):
    status_code: int
    code: str

    def __init__(self, detail: str):
        self.detail = detail


class NotFound(AppError):
    status_code, code = 404, "not_found"


class Forbidden(AppError):
    status_code, code = 403, "forbidden"


class ActionNotAllowed(AppError):
    status_code, code = 409, "action_not_allowed"


class ConditionFailed(AppError):
    status_code, code = 422, "condition_failed"
