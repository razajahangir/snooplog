"""Comment failures."""

from app.errors import AppError


class CommentNotFound(AppError):
    def __init__(self) -> None:
        super().__init__("not_found", "Comment not found.", 404)


class NotABlocker(AppError):
    def __init__(self) -> None:
        super().__init__("not_a_blocker", "Only blockers can be resolved.", 400)
