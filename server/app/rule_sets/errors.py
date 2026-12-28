"""Rule-set failures."""

from app.errors import AppError, TooLong


class RuleSetBoardNotFound(AppError):
    def __init__(self) -> None:
        super().__init__("not_found", "Board not found.", 404)


class EmptyRuleSet(AppError):
    def __init__(self, message: str = "Rule set markdown cannot be empty.") -> None:
        super().__init__("empty_rule_set", message, 400)


class RuleSetTooLong(TooLong):
    def __init__(self, max_chars: int) -> None:
        super().__init__("Rule set", max_chars)
