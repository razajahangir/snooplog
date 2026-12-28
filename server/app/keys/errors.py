"""API key failures."""

from app.errors import AppError


class KeyNotFound(AppError):
    def __init__(self) -> None:
        super().__init__("not_found", "API key not found.", 404)


class UnknownKey(AppError):
    def __init__(self) -> None:
        super().__init__("invalid_key", "Unknown API key.", 401)


class RevokedKey(AppError):
    def __init__(self) -> None:
        super().__init__("revoked_key", "This API key was revoked.", 401)


class TooManyKeys(AppError):
    def __init__(self, limit: int) -> None:
        super().__init__("limit_reached", f"A board can have at most {limit} API keys.", 400)


class BadLabel(AppError):
    def __init__(self, label_id: str) -> None:
        super().__init__("bad_label", f"Label {label_id} is not on this board.", 400)
