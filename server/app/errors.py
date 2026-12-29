"""The one error type main.py turns into `{ code, message }`. Features subclass it in their errors.py."""


class AppError(Exception):
    """A rule was broken or something was not found. main.py turns it into `{ code, message }`."""

    def __init__(self, code: str, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


class TooLong(AppError):
    def __init__(self, label: str, max_chars: int) -> None:
        super().__init__("too_long", f"{label} must be at most {max_chars} characters.", 400)


class UnsafeInput(AppError):
    def __init__(self, message: str) -> None:
        super().__init__("unsafe_input", message, 400)


class RateLimited(AppError):
    def __init__(self, message: str) -> None:
        super().__init__("rate_limited", message, 429)


class DatabaseUnavailable(AppError):
    def __init__(self) -> None:
        super().__init__(
            "database_unavailable", "The database is not reachable right now. Nothing was saved. Try again.", 503
        )


class SaveUnconfirmed(AppError):
    """The connection broke during the commit, so nobody knows whether it went through."""

    def __init__(self) -> None:
        super().__init__(
            "save_unconfirmed", "The connection dropped while saving. Reload to see whether it was saved.", 503
        )


class InvalidBranch(AppError):
    def __init__(self) -> None:
        super().__init__(
            "invalid_branch",
            "Branch must be a git ref: letters, digits, '/', '-', '_'; no spaces or '..'.",
            400,
        )


class InvalidRemote(AppError):
    def __init__(self, message: str) -> None:
        super().__init__("invalid_remote", message, 400)


class InvalidBackground(AppError):
    def __init__(self, message: str) -> None:
        super().__init__("invalid_background", message, 400)


class TooManyStreams(AppError):
    def __init__(self, max_streams: int) -> None:
        super().__init__(
            "too_many_streams",
            f"At most {max_streams} live streams are allowed per board.",
            429,
        )
