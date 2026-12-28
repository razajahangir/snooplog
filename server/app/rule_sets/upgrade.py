"""Replace stored canned rule sets with the current default. Leave custom text alone."""

from app.rule_sets.default_rule_set import DEFAULT_RULE_SET, RULE_MARKER
from app.rule_sets.previous_rule_sets import PREVIOUS_CANNED_RULE_SETS

_STALE_LINES = (
    (
        "- Never pull Backlog → To do unless the board toggle is enabled.",
        "- Never pull Backlog → To do. A human moves a card into To do.",
    ),
    (
        "- While an agent has claimed a card, the card is **fully read-only for humans** "
        "(status and content). Humans cannot change status, comments, or fields. "
        "They can only **Release claim**.",
        "- A claim marks which agent is working the card. Other agents cannot take or edit a claimed card.\n"
        "- Humans can always edit, comment, move, and unblock a claimed card. "
        "They do not need to release the claim first.",
    ),
    (
        "- Moving to Review clears the claim (re-enables the card for humans). "
        "Keep the claim on Blocked so you can resume. Do not leave a card claimed after you finish.",
        "- Moving to Review clears the claim. Keep the claim on Blocked so you can resume. "
        "Do not leave a card claimed after you finish.",
    ),
)


def upgraded_markdown(current: str) -> str:
    """The markdown a board should store after startup."""
    text = current or ""
    if not text.strip() or _only_canned(text):
        return DEFAULT_RULE_SET
    rewritten = rewrite_stale_rule_lines(text)
    if RULE_MARKER not in rewritten:
        return f"{DEFAULT_RULE_SET}\n\n{rewritten}"
    return rewritten


def rewrite_stale_rule_lines(markdown: str) -> str:
    """Replace canned sentences that older custom boards may still store."""
    for old, new in _STALE_LINES:
        markdown = markdown.replace(old, new)
    return markdown


def _only_canned(text: str) -> bool:
    """True when the stored text is one or more known canned rule sets and nothing else."""
    remaining = rewrite_stale_rule_lines(text).strip()
    known = _known_canned()
    while remaining:
        match = next((item for item in known if remaining == item or remaining.startswith(item + "\n")), None)
        if match is None:
            return False
        remaining = remaining[len(match) :].strip()
    return True


def _known_canned() -> tuple[str, ...]:
    items = [DEFAULT_RULE_SET, *PREVIOUS_CANNED_RULE_SETS]
    rewritten = [rewrite_stale_rule_lines(item).strip() for item in items]
    unique = {item.strip() for item in items} | set(rewritten)
    return tuple(sorted(unique, key=len, reverse=True))
