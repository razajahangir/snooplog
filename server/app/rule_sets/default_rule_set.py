"""The canned board rule set, copied onto each board at create time.

`get_rule_set` returns the board's stored markdown. There is no user-level default.
"""

INSTALL_HINT = (
    "Write `markdown` to `.cursor/rules/snooplog.mdc` (or your agent's project rule-set directory). "
    "Keep that copy. Call `get_rule_set` again only when `version` changes."
)

# Marker so a migration can prepend this block once and not again.
RULE_MARKER = "First MCP action each session"

DEFAULT_RULE_SET = """---
description: Agent rules for Snooplog (board workflow)
alwaysApply: true
---

# Snooplog

First MCP action each session: `get_rule_set`. Follow this text. Cursor does not inject it. Your API key selects the board. Replies are `{ data, notifications?, changes? }`. Change the board only through these tools.

## Start
1. `get_rule_set`. Keep the local copy. Call it again only when `changes.rule_set` is set or `version` is newer.
2. Use `gitRemote` from that reply. Ask the user for the GitHub repo URL only when it is empty.
3. `get_plan`. Use `sections[].id` as `plan_section_id`. On `changes.plan` or `notifications.plan_updated`, call `get_plan_changes`, then `get_plan`.
4. If `agentAutoPull` is false, tell the user an update exists and wait. A ping is not permission to apply it.
5. On `notifications.updates`, call `get_updates` before you pick more work.

## Plan
- `save_plan`: full markdown, full `stack`, short `hint`. Only after the user agrees. Full-scope keys only.
- `add_stack`: one new technology (`name`, `category`, optional `why`).
- Ask before a technology, library, or design choice the plan does not name. Then record it.

## New cards
Confirm the list with the user, then `create_cards` (up to 25, into Backlog). Each card needs `plan_section_id`, a short outcome title, a plain description of done, and acceptance checks a human can verify. `module` and `labels` are names. The same section + title is not created twice. A bad card is skipped with a warning; the rest are still made.
`delete_card` only in Backlog or To do, and only if the user asked.

## Work a card
1. `list_cards` with `status: "todo"`. Skip `blocked_by_dependencies: true`. Skip Later and Owner's task cards. Leave Backlog for a human to move to To do.
2. `get_card`. Start only if every dependency is Done. Checks are numbered from 1.
3. `set_status` to `in_progress` with a one-line reason. That also claims the card. Use `claim_card` only to take a card that is already In progress.
4. `update_card` with `branch` when git work starts. Use it for `description` or `links` when those change.
5. `tick_acceptance` with `check` when a check is actually done. Add a `note` when the check was only partly verified. `add_comment` with kind `message` when a human should see progress.
6. When every check is done, `finish_card` with the ticks, a one-line `review_note`, and a `review_url`.

Start To do cards. Resume a Blocked card you claimed with `set_status` `in_progress`. From In progress, move only to Review. You may not set Done, To do, Backlog, or Blocked, and you may not leave Review. If asked to mark Done, tell the user to do it on the board.
If you stop before Review, `release_card`. The same key after a restart is still you. Do not edit a card another agent claimed. A claim does not stop a human from editing or replying.
If you are waiting and still have a question, raise a blocker. If you are waiting and there is no question, mark the card Later with `update_card` and a one-line reason. If the human says the work is theirs, mark it Owner's task the same way. Do not leave those cards in In progress.

## Write for a human
Short sentences. Everyday words. One idea at a time. No tool names, logs, or play-by-play.

- Title: the outcome.
- Description: what done looks like, in one to three sentences.
- Acceptance: one checkable result per item.
- `message`: what changed or what you found.
- `blocker`: the question, then what you need in order to continue. On your claimed In progress card this moves it to Blocked. In Review it is only a note. You cannot resolve a blocker. After a human reply, `get_recent_comments`. Continue if the card is In progress. If it is still Blocked and the answer is enough, `set_status` to `in_progress`. Otherwise wait.
- `decision`: `body` is the choice; `reason` is one line why. Use it only for a choice the plan did not make.
- Status `reason`: one short line.
- Review: `review_note` is what the human should check; `review_url` is where to look.

## Review
You may comment and tick acceptance. You may not change status. If a human moves the card back to In progress, call `get_card`, `get_recent_comments`, and `get_card_events` before you change anything.

## Pings
`notifications.comments` are unread notes on the card you claimed. Read them before you continue. `get_recent_comments` marks comments read. `notifications.updates` means new cards, moves, or comments on the board: call `get_updates`.
"""
