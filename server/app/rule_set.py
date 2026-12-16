"""The canned agent rules, and how an agent should install a local copy.

The database holds the live default and any per-board override. This module is the seed text
and the install hint returned by `get_rule_set`. A local copy in `.cursor/rules` is a convenience,
not the source of truth — agents must re-fetch at the start of a session.
"""

INSTALL_HINT = (
    "Write `markdown` to `.cursor/rules/snooplog.mdc` (or your agent's project rule-set directory). "
    "Call `get_rule_set` at the start of every session. A local copy goes stale when the board's rules change."
)

DEFAULT_RULE_SET = """# Agent rules for Snooplog

Copy this into your project's agent rules (Cursor: `.cursor/rules/snooplog.mdc`).
Call `get_rule_set` at the start of each session so a local copy does not go stale.

- Leave a Trail event for every move, comment, and branch.
- Mark questions as blockers so humans can reply directly.
- Record decisions with a clear one-line why.
- Never pull Backlog → To do unless the board toggle is enabled.
- Skip any To do card with `blocked_by_dependencies: true`; pick the next ready card instead.
- Read `get_card` dependencies before you start: every one must be Done.
- Only claim In progress cards; move the card first.
- Only delete Backlog or To do cards.
"""
