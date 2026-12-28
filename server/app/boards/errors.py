"""Board, label, and module failures."""

from app.errors import AppError


class BoardNotFound(AppError):
    def __init__(self) -> None:
        super().__init__("not_found", "Board not found.", 404)


class ModuleNotFound(AppError):
    def __init__(self) -> None:
        super().__init__("not_found", "Module not found.", 404)


class IdempotencyConflict(AppError):
    def __init__(self) -> None:
        super().__init__("conflict", "A board create with this Idempotency-Key is already in progress.", 409)


class InvalidBoardField(AppError):
    def __init__(self, field: str) -> None:
        super().__init__("invalid_field", f"Cannot update board field {field}.", 400)


class BadModuleColor(AppError):
    def __init__(self, colors: tuple[str, ...]) -> None:
        super().__init__("bad_color", f"Module color must be one of {', '.join(colors)}.")


class DuplicateModule(AppError):
    def __init__(self, name: str) -> None:
        super().__init__("duplicate_module", f'A module called "{name}" already exists.', 409)


class DuplicateLabel(AppError):
    def __init__(self) -> None:
        super().__init__("duplicate_label", "Label names must be unique on a board.", 409)


class TooManyBoards(AppError):
    def __init__(self, limit: int) -> None:
        super().__init__("limit_reached", f"You can have at most {limit} boards.", 400)


class TooManyModules(AppError):
    def __init__(self, limit: int) -> None:
        super().__init__("limit_reached", f"A board can have at most {limit} modules.", 400)


class TooManyLabels(AppError):
    def __init__(self, limit: int) -> None:
        super().__init__("limit_reached", f"A board can have at most {limit} labels.", 400)


class BoardArchived(AppError):
    def __init__(self) -> None:
        super().__init__(
            "board_archived",
            "This board is archived. A person must restore it before agents use it.",
            403,
        )
