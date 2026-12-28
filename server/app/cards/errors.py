"""Card, claim, and dependency failures."""

from app.errors import AppError


class CardNotFound(AppError):
    def __init__(self) -> None:
        super().__init__("not_found", "Card not found.", 404)


class CardNotVisible(AppError):
    def __init__(self, card_key: str) -> None:
        super().__init__("not_found", f"No card {card_key} is visible to this key.", 404)


class BoardMissing(AppError):
    def __init__(self) -> None:
        super().__init__("not_found", "Board not found.", 404)


class ClaimLocked(AppError):
    def __init__(self, card_key: str, message: str | None = None) -> None:
        super().__init__(
            "claim_locked",
            message or f"{card_key} is claimed by someone else.",
            403,
        )


class BlockedLocked(AppError):
    def __init__(self, card_key: str) -> None:
        super().__init__(
            "blocked_locked",
            f"Only the agent that claimed {card_key} (or a human) can move it out of Blocked.",
            403,
        )


class InvalidCardField(AppError):
    def __init__(self, field: str) -> None:
        super().__init__("invalid_field", f"Cannot update card field {field}.", 400)


class SelfDependency(AppError):
    def __init__(self) -> None:
        super().__init__("self_dependency", "A card cannot wait on itself.", 400)


class CrossBoardDependency(AppError):
    def __init__(self) -> None:
        super().__init__("cross_board_dependency", "Both cards must be on the same board.", 400)


class DependencyCycle(AppError):
    def __init__(self, other_key: str, card_key: str) -> None:
        super().__init__("dependency_cycle", f"{other_key} already waits on {card_key}. That would make a loop.", 409)


class WrongLane(AppError):
    def __init__(self, message: str) -> None:
        super().__init__("wrong_lane", message, 403)


class AcceptanceNotFound(AppError):
    def __init__(self) -> None:
        super().__init__("not_found", "Acceptance item not found on this card.", 404)


class CheckRequired(AppError):
    def __init__(self) -> None:
        super().__init__("invalid_field", "Send item_id or check (1, 2, 3…).", 400)


class ReviewRequired(AppError):
    def __init__(self) -> None:
        super().__init__(
            "review_required",
            "Send a one-line review_note and a review_url (http or https) before Review.",
            400,
        )


class MarkedCard(AppError):
    def __init__(self, card_key: str, mark: str) -> None:
        super().__init__("marked_card", f"{card_key} is marked {mark}. Agents skip it.", 403)


class MarkReasonRequired(AppError):
    def __init__(self) -> None:
        super().__init__("invalid_field", "Say why this card is Later or an Owner's task.", 400)


class LockedDelete(AppError):
    def __init__(self, card_key: str, lane_name: str) -> None:
        super().__init__(
            "locked_delete",
            f"Only Backlog and To do cards can be deleted. {card_key} is in {lane_name}.",
            409,
        )


class TooManyCards(AppError):
    def __init__(self, max_cards: int) -> None:
        super().__init__("too_many_cards", f"Send at most {max_cards} cards per call.", 400)


class TooManyCardsOnBoard(AppError):
    def __init__(self, limit: int) -> None:
        super().__init__("limit_reached", f"A board can have at most {limit} cards.", 400)


class MarkClearForbidden(AppError):
    def __init__(self) -> None:
        super().__init__("forbidden", "Agents cannot clear Later or Owner's task. A person does that.", 403)


class UnknownSection(AppError):
    def __init__(self, section_id: str) -> None:
        super().__init__("unknown_section", f'Unknown plan section "{section_id}". Use an id from get_plan.', 400)


class UnknownModule(AppError):
    def __init__(self, name: str, names: str) -> None:
        super().__init__("unknown_module", f'No module called "{name}". Modules: {names}.', 400)


class UnknownLabel(AppError):
    def __init__(self, unknown: str, known: str) -> None:
        super().__init__("unknown_label", f"Unknown labels: {unknown}. Labels: {known}.", 400)


class LabelOutOfScope(AppError):
    def __init__(self, names: str) -> None:
        super().__init__("label_out_of_scope", f"This key cannot use labels: {names}.", 400)


class BadLink(AppError):
    def __init__(self, url: str) -> None:
        super().__init__("bad_link", f"Links must start with http:// or https:// ({url}).", 400)


class BadModule(AppError):
    def __init__(self) -> None:
        super().__init__("bad_module", "That module is not on this board.", 400)


class BadCardLabel(AppError):
    def __init__(self, name: str) -> None:
        super().__init__("bad_label", f"Label {name} is not on this board.", 400)


class ClaimForbidden(AppError):
    def __init__(self) -> None:
        super().__init__("forbidden", "You can only claim a card for yourself or for an agent on this board.", 403)


class AlreadyClaimed(AppError):
    def __init__(self) -> None:
        super().__init__("already_claimed", "Someone else already holds this card.", 409)
