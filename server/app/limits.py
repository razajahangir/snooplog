"""Shared size limits for REST and MCP. Enforced in models and again in services."""

# Content field caps (characters). Shared by Pydantic models and service-layer checks.
PLAN_MARKDOWN_MAX = 100_000  # 100 KB
COMMENT_BODY_MAX = 10_000  # 10 KB
CARD_DESCRIPTION_MAX = 5_000  # 5 KB

# Whole HTTP request body (bytes), including chunked uploads without Content-Length.
MAX_BODY_BYTES = 6_000_000


def require_max_chars(value: str, max_chars: int, label: str) -> None:
    """Raise 400 before any DB write when a text field exceeds its shared cap."""
    from app.models import AppError

    if len(value) > max_chars:
        raise AppError(
            "too_long",
            f"{label} must be at most {max_chars} characters.",
            400,
        )
