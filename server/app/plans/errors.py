"""Plan and stack failures."""

from app.errors import AppError


class NoPlan(AppError):
    def __init__(self) -> None:
        super().__init__("no_plan", "Save a plan before adding to the stack.", 400)


class UnknownVersion(AppError):
    def __init__(self, version: int) -> None:
        super().__init__("unknown_version", f"Plan version {version} does not exist.", 404)


class TooManyPlanVersions(AppError):
    def __init__(self, limit: int) -> None:
        super().__init__("limit_reached", f"A board can keep at most {limit} plan versions.", 400)


class TooManyStackItems(AppError):
    def __init__(self, limit: int) -> None:
        super().__init__("limit_reached", f"A plan stack can have at most {limit} items.", 400)


class PlanForbidden(AppError):
    def __init__(self, message: str) -> None:
        super().__init__("forbidden", message, 403)
