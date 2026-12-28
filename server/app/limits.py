"""Shared size limits for REST and MCP. Enforced in models and again in services."""

# Content field caps (characters). Shared by Pydantic models and service-layer checks.
PLAN_MARKDOWN_MAX = 100_000  # 100 KB
COMMENT_BODY_MAX = 10_000  # 10 KB
CARD_DESCRIPTION_MAX = 5_000  # 5 KB
REVIEW_NOTE_MAX = 200
CHECK_NOTE_MAX = 500
RULE_HINT_MAX = 200

# Whole HTTP request body (bytes), including chunked uploads without Content-Length.
MAX_BODY_BYTES = 6_000_000


def require_max_chars(value: str, max_chars: int, label: str) -> None:
    """Raise 400 before any DB write when a text field exceeds its shared cap."""
    from app.errors import TooLong

    if len(value) > max_chars:
        raise TooLong(label, max_chars)
