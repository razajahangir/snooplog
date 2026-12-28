"""Shared size limits for REST and MCP. Enforced in models and again in services."""

# Content field caps (characters). Shared by Pydantic models and service-layer checks.
PLAN_MARKDOWN_MAX = 100_000  # 100 KB
COMMENT_BODY_MAX = 10_000  # 10 KB
CARD_DESCRIPTION_MAX = 5_000  # 5 KB
REVIEW_NOTE_MAX = 200
CHECK_NOTE_MAX = 500
RULE_HINT_MAX = 200
RULE_MARKDOWN_MAX = 50_000
BOARD_NAME_MAX = 100
BOARD_BACKGROUND_MAX = 40
THEME_ID_MAX = 40
GIT_REMOTE_MAX = 500
LABEL_NAME_MAX = 40
MODULE_NAME_MAX = 80
MODULE_COLOR_MAX = 40
STACK_NAME_MAX = 200
STACK_CATEGORY_MAX = 80
STACK_CATALOG_ID_MAX = 80
STACK_WHY_MAX = 500
ACCEPTANCE_TEXT_MAX = 500
COMMENT_REASON_MAX = 500

# Storage caps. Tests monkeypatch these on the service module that imported the name.
MAX_BOARDS_PER_USER = 50
MAX_CARDS_PER_BOARD = 2_000
MAX_PLAN_VERSIONS = 200
MAX_KEYS_PER_BOARD = 50
MAX_MODULES_PER_BOARD = 40
MAX_LABELS_PER_BOARD = 40
MAX_STACK_ITEMS = 80

# Whole HTTP request body (bytes), including chunked uploads without Content-Length.
MAX_BODY_BYTES = 6_000_000


def require_max_chars(value: str, max_chars: int, label: str) -> None:
    """Raise 400 before any DB write when a text field exceeds its shared cap."""
    from app.errors import TooLong

    if len(value) > max_chars:
        raise TooLong(label, max_chars)
