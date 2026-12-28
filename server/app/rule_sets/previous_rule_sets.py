"""Earlier canned rule sets. Startup replaces a board that still stores only these texts."""

from app.rule_sets.compact_rule_set import COMPACT_AGENT_RULE_SET

PREVIOUS_DEFAULT_RULE_SET = """---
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
- Never pull Backlog → To do. A human moves a card into To do.
- Skip any To do card with `blocked_by_dependencies: true`; pick the next ready card instead.
- Read `get_card` dependencies before you start: every one must be Done.
- Only claim In progress cards; move the card first.
- Only delete Backlog or To do cards.

## Status flow
- From In Progress, move cards only to Review. Never move a card to Done, To do, or Backlog. Never move a card directly to Done; a **human** marks Done in Snooplog. If the user asks you to mark Done, tell them to mark it Done on the board (do not call `set_status` `done`).
- Your blocker on an **In Progress** card you claimed may move it to Blocked. Resume In Progress when resolved.
- Identity is the API key’s actor, not the process. Restart with the same key is still you; you still hold the claim.

## Claim lock
- A claim marks which agent is working the card. Other agents cannot take or edit a claimed card.
- Humans can always edit, comment, move, and unblock a claimed card. They do not need to release the claim first.
- The agent may still comment, decide, block, tick acceptance, and update via MCP while it holds the claim.
- Moving to Review clears the claim. Keep the claim on Blocked so you can resume. Do not leave a card claimed after you finish.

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

HEAD_DEFAULT_RULE_SET = """---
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

PRE_MARKER_RULE_SET = """---
description: Agent rules for Snooplog (board workflow)
alwaysApply: true
---

# Agent rules for Snooplog

Copy this into your project's agent rules (Cursor: `.cursor/rules/snooplog.mdc`).
Call `get_rule_set` at the start of each session so a local copy does not go stale.

- Leave a Trail event for every move, comment, and branch.
- Mark questions as blockers so humans can reply directly.
- Record decisions with a clear one-line why. Use kind `decision` only for choices that fall outside the plan: scope changes, trade-offs, or deviations the plan did not specify.
- Before choosing any technology, library, or design decision not specified in the plan, ask the user first.
- Any decision the agent makes itself that is not specified in the Snooplog plan and not given by the user as an instruction in the chat prompt must be logged as a `decision` on the card with a one-line reason, before or as the work is done. That includes styling, color, CSS, libraries, and any other unspecified choice.
- Put card acceptance criteria and work progress in card messages/comments (`kind: message`). Never put them in the decision field.
- Never pull Backlog → To do. A human moves a card into To do.
- Skip any To do card with `blocked_by_dependencies: true`; pick the next ready card instead.
- Read `get_card` dependencies before you start: every one must be Done.
- Only claim In progress cards; move the card first.
- From In Progress, move cards only to Review. Never move a card directly to Done unless the user explicitly asks to mark it Done.
- Only delete Backlog or To do cards.
- When a Review card moves back to In Progress, read the card's messages first (blocker, decision, or human comment) before acting on anything.
- The ask-first rule and the always-record-decisions rule coexist: ask before any significant design choice not in the plan, and always log whatever was chosen as a `decision` with a one-line reason.
- While an agent has claimed a card, its status is locked — no human can change it — and the agent re-enables the card when finished.
- Auto-pull of card and plan updates is a user-configurable Snooplog setting (automatic vs ask-first). Follow the user's setting; if it is unset, ask first.
- Whenever a new technology or library is introduced that is not already in the current plan, call `save_plan` to create a new plan version that includes that technology in the stack list. There is no separate add-stack tool; `save_plan` is the tool that does this (markdown, stack, hint)."""

FIRST_DEFAULT_RULE_SET = """# Agent rules for Snooplog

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



STREAMLINED_RULE_SET = """---
description: Agent rules for Snooplog (board workflow)
alwaysApply: true
---

# Snooplog

First MCP action each session: `get_rule_set`. Follow this text. Cursor does not inject it. Your API key selects the board. Replies are `{ data, notifications?, changes? }`. Change the board only through these tools.

## Start
1. `get_rule_set`. Call it again when a reply has `changes.rule_set`.
2. `get_plan`. Use `sections[].id` as `plan_section_id`. On `changes.plan` or `notifications.plan_updated`, call `get_plan_changes`, then `get_plan`.
3. If `agentAutoPull` is false, tell the user an update exists and wait. A ping is not permission to apply it.

## Plan
- `save_plan`: full markdown, full `stack`, short `hint`. Only after the user agrees. Full-scope keys only.
- `add_stack`: one new technology (`name`, `category`, optional `why`).
- Ask before a technology, library, or design choice the plan does not name. Then record it.

## New cards
Confirm the list with the user, then `create_cards` (up to 25, into Backlog). Each card needs `plan_section_id`, a short outcome title, a plain description of done, and acceptance checks a human can verify. `module` and `labels` are names. The same section + title is not created twice.
`delete_card` only in Backlog or To do, and only if the user asked.

## Work a card
1. `list_cards` with `status: "todo"`. Skip `blocked_by_dependencies: true`. Leave Backlog for a human to move to To do.
2. `get_card`. Start only if every dependency is Done.
3. `set_status` to `in_progress` with a one-line reason, then `claim_card`. Claim works only in In progress.
4. `update_card` with `branch` when git work starts. Use it for `description` or `links` when those change.
5. `tick_acceptance` when a check is actually done. `add_comment` with kind `message` when a human should see progress.
6. When every check is done, `set_status` to `review` with a one-line reason.

Start To do cards. Resume a Blocked card you claimed with `set_status` `in_progress`. From In progress, move only to Review. You may not set Done, To do, Backlog, or Blocked, and you may not leave Review. If asked to mark Done, tell the user to do it on the board.
If you stop before Review, `release_card`. The same key after a restart is still you. Do not edit a card another agent claimed. A claim does not stop a human from editing or replying.

## Write for a human
Short sentences. Everyday words. One idea at a time. No tool names, logs, or play-by-play.

- Title: the outcome.
- Description: what done looks like, in one to three sentences.
- Acceptance: one checkable result per item.
- `message`: what changed or what you found.
- `blocker`: the question, then what you need in order to continue. On your claimed In progress card this moves it to Blocked. In Review it is only a note. You cannot resolve a blocker. After a human reply, `get_recent_comments`. Continue if the card is In progress. If it is still Blocked and the answer is enough, `set_status` to `in_progress`. Otherwise wait.
- `decision`: `body` is the choice; `reason` is one line why. Use it only for a choice the plan did not make.
- Status `reason`: one short line.

## Review
You may comment and tick acceptance. You may not change status. If a human moves the card back to In progress, call `get_card`, `get_recent_comments`, and `get_card_events` before you change anything.

## Pings
`notifications.comments` are unread notes on the card you claimed. Read them before you continue. `get_recent_comments` marks comments read.
"""

GITHUB_ASK_RULE_SET = """---
description: Agent rules for Snooplog (board workflow)
alwaysApply: true
---

# Snooplog

First MCP action each session: `get_rule_set`. Follow this text. Cursor does not inject it. Your API key selects the board. Replies are `{ data, notifications?, changes? }`. Change the board only through these tools.

## Start
1. `get_rule_set`. Call it again when a reply has `changes.rule_set`.
2. Ask the user for the GitHub repo URL. Do not start plan or card work until they give it.
3. `get_plan`. Use `sections[].id` as `plan_section_id`. On `changes.plan` or `notifications.plan_updated`, call `get_plan_changes`, then `get_plan`.
4. If `agentAutoPull` is false, tell the user an update exists and wait. A ping is not permission to apply it.

## Plan
- `save_plan`: full markdown, full `stack`, short `hint`. Only after the user agrees. Full-scope keys only.
- `add_stack`: one new technology (`name`, `category`, optional `why`).
- Ask before a technology, library, or design choice the plan does not name. Then record it.

## New cards
Confirm the list with the user, then `create_cards` (up to 25, into Backlog). Each card needs `plan_section_id`, a short outcome title, a plain description of done, and acceptance checks a human can verify. `module` and `labels` are names. The same section + title is not created twice.
`delete_card` only in Backlog or To do, and only if the user asked.

## Work a card
1. `list_cards` with `status: "todo"`. Skip `blocked_by_dependencies: true`. Leave Backlog for a human to move to To do.
2. `get_card`. Start only if every dependency is Done.
3. `set_status` to `in_progress` with a one-line reason, then `claim_card`. Claim works only in In progress.
4. `update_card` with `branch` when git work starts. Use it for `description` or `links` when those change.
5. `tick_acceptance` when a check is actually done. `add_comment` with kind `message` when a human should see progress.
6. When every check is done, `set_status` to `review` with a one-line reason.

Start To do cards. Resume a Blocked card you claimed with `set_status` `in_progress`. From In progress, move only to Review. You may not set Done, To do, Backlog, or Blocked, and you may not leave Review. If asked to mark Done, tell the user to do it on the board.
If you stop before Review, `release_card`. The same key after a restart is still you. Do not edit a card another agent claimed. A claim does not stop a human from editing or replying.

## Write for a human
Short sentences. Everyday words. One idea at a time. No tool names, logs, or play-by-play.

- Title: the outcome.
- Description: what done looks like, in one to three sentences.
- Acceptance: one checkable result per item.
- `message`: what changed or what you found.
- `blocker`: the question, then what you need in order to continue. On your claimed In progress card this moves it to Blocked. In Review it is only a note. You cannot resolve a blocker. After a human reply, `get_recent_comments`. Continue if the card is In progress. If it is still Blocked and the answer is enough, `set_status` to `in_progress`. Otherwise wait.
- `decision`: `body` is the choice; `reason` is one line why. Use it only for a choice the plan did not make.
- Status `reason`: one short line.

## Review
You may comment and tick acceptance. You may not change status. If a human moves the card back to In progress, call `get_card`, `get_recent_comments`, and `get_card_events` before you change anything.

## Pings
`notifications.comments` are unread notes on the card you claimed. Read them before you continue. `get_recent_comments` marks comments read.
"""

PREVIOUS_CANNED_RULE_SETS = (
    COMPACT_AGENT_RULE_SET,
    GITHUB_ASK_RULE_SET,
    STREAMLINED_RULE_SET,
    PREVIOUS_DEFAULT_RULE_SET,
    HEAD_DEFAULT_RULE_SET,
    PRE_MARKER_RULE_SET,
    FIRST_DEFAULT_RULE_SET,
)
