"""Auth failures: missing session, bad cookie, unverified email, missing actor."""

from app.errors import AppError


class SignInFirst(AppError):
    def __init__(self) -> None:
        super().__init__("unauthorized", "Sign in first.", 401)


class InvalidSessionCookie(AppError):
    def __init__(self) -> None:
        super().__init__("unauthorized", "Invalid session cookie.", 401)


class SessionExpired(AppError):
    def __init__(self) -> None:
        super().__init__("unauthorized", "Your session has expired. Sign in again.", 401)


class UserHasNoActor(AppError):
    def __init__(self) -> None:
        super().__init__("unauthorized", "This user has no actor.", 401)


class EmailUnverified(AppError):
    def __init__(self) -> None:
        super().__init__("email_unverified", "Sign in with a verified Google email address.", 403)


class AuthNotFound(AppError):
    def __init__(self) -> None:
        super().__init__("not_found", "Not found.", 404)


class MissingKey(AppError):
    def __init__(self) -> None:
        super().__init__("missing_key", "Send your key as `Authorization: Bearer sl_live_...`.", 401)
