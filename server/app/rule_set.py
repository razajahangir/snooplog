"""The canned board rule set, copied onto each board at create time.

`get_rule_set` returns the board's stored markdown. There is no user-level default.
"""

INSTALL_HINT = (
    "Write `markdown` to `.cursor/rules/snooplog.mdc` (or your agent's project rule-set directory). "
    "Call `get_rule_set` at the start of every session. A local copy goes stale when the board's rules change."
)

# Marker so a migration can prepend this block once and not again.
RULE_MARKER = "First MCP action each session"

DEFAULT_RULE_SET = """---
description: Agent rules for Snooplog (board workflow)
alwaysApply: true
---

# Agent rules for Snooplog

Copy this into your project's agent rules (Cursor: `.cursor/rules/snooplog.mdc`).
Call `get_rule_set` at the start of each session so a local copy does not go stale.
This markdown is the **board** rule set (`get_rule_set`). There is no separate dashboard/user default.

- First MCP action each session: `get_rule_set`. Treat it as preamble. Do not start other Snooplog work until you have it. Cursor does not inject this for you.
- Leave a Trail event for every move, comment, and branch (the tools write the trail; do not skip the tools).
- Board/workflow actions (status, cards, plan, stack, comments, decisions, blockers, acceptance) go through Snooplog MCP so they are logged. Repo file edits are expected; still log the work on the card (messages, decisions, ticks, status).
- Always load **full** card data with `get_card` (and `get_recent_comments` / `get_card_events` when those tools exist). Do not act from `list_cards` preview alone.

## Comment kinds
- `message`: thread notes, acceptance progress, work log. Put card acceptance criteria and work progress in messages. Never put them in the decision field.
- `blocker`: a question that should stop In Progress work so a human can reply. Mark questions as blockers so humans can reply directly.
- `decision`: a choice with a one-line `reason`. Use kind `decision` only for choices that fall outside the plan: scope changes, trade-offs, or deviations the plan did not specify.

## Ask first, then always record
- Before choosing any technology, library, database, or design decision not specified in the plan, ask the user first.
- Any decision the agent makes itself that is not specified in the Snooplog plan and not given by the user as an instruction in the chat prompt must be logged as a `decision` on the card with a one-line reason, before or as the work is done. That includes styling, color, CSS, libraries, and any other unspecified choice.
- The ask-first rule and the always-record-decisions rule coexist: ask before any significant design choice not in the plan, and always log whatever was chosen as a `decision` with a one-line reason.
- Confirm the full card list with the user before `create_cards`. Ask before creating a card or moving a card to To do. Do not ask at every other step.

## Queue and dependencies
- Never pull Backlog → To do unless the board toggle is enabled.
- Skip any To do card with `blocked_by_dependencies: true`; pick the next ready card instead.
- Read `get_card` dependencies before you start: every one must be Done.
- Only claim In progress cards; move the card first.
- Only delete Backlog or To do cards.

## Status flow
- From In Progress, move cards only to Review. Never move a card to Done, To do, or Backlog. Never move a card directly to Done; a **human** marks Done in Snooplog. If the user asks you to mark Done, tell them to mark it Done on the board (do not call `set_status` `done`).
- Your blocker on an **In Progress** card you claimed may move it to Blocked. Resume In Progress when resolved.
- Identity is the API key’s actor, not the process. Restart with the same key is still you; you still hold the claim.

## Claim lock
- While an agent has claimed a card, the card is **fully read-only for humans** (status and content). Humans cannot change status, comments, or fields. They can only **Release claim**.
- The agent may still comment, decide, block, tick acceptance, and update via MCP while it holds the claim.
- Moving to Review clears the claim (re-enables the card for humans). Keep the claim on Blocked so you can resume. Do not leave a card claimed after you finish.

## Review
- While a card is in Review, you **may** add comments, decisions, and blockers, and you **may** tick/untick acceptance.
- You **must not** change status from Review (not Done, To do, Backlog, In Progress, or Blocked). A blocker posted in Review is a thread item only; it does not move the lane.
- When a Review card moves back to In Progress, read the card's messages first (blocker, decision, or human comment) **and** the card trail (`get_card_events` if available) before acting on anything.

## Auto-pull
- Auto-pull of card and plan updates is a user-configurable Snooplog setting (automatic vs ask-first). Follow the board flag from `get_rule_set`. If it is unset, ask first.
- Ask-first: tell the user a plan/card update exists and wait. Do not treat a ping as permission to apply it.

## Stack
- Whenever a new technology or library is introduced that is not already in the current plan, call `save_plan` to create a new plan version that includes that technology in the stack list. There is no separate add-stack tool required; `save_plan` is the tool that does this (`markdown`, `stack`, `hint`). If MCP exposes `add_stack`, use it as a shortcut that still creates that new plan version — do not skip versioning.
"""
