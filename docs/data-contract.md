# Data contract (UI lock → ERD)

Everything the locked UI reads or writes. Source of truth: `src/types.ts`. Demo data: `server/seed.py`.
The UI talks to the server through `src/services/*`.

## Entities

| Entity            | Fields (stored)                                                                                         | Notes |
| ----------------- | ------------------------------------------------------------------------------------------------------- | ----- |
| **users**         | id, email, name, avatar_url (nullable)                                                                   | People who sign in (Google). **Single user per board in v1**: no members, invites or roles. `DELETE /api/me` removes the user and everything they own. |
| **actors**        | id, name, kind (`human`\|`agent`), initials, user_id → users (nullable)                                  | Humans and agents share one table so comments, claims and events point at one thing. `user_id` is set for humans only. Every API key creates its own agent actor. |
| **boards**        | id, name, key_prefix, background, owner_id → users, next_card_number, created_at, git_remote, rule_set, rule_set_version, rule_set_hint   | `key_prefix` (SL) is unique; card keys are `prefix-n` using `next_card_number`, which only goes up. One owner per board. Agents read `gitRemote`, rule `version`, and `hint` from `get_rule_set`. |
| **labels**        | id, board_id, name, color                                                                                | Today stored as an array on the board; make it a table. Names are lowercase, unique per board. Color is a fixed set of 7. |
| **card_labels**   | card_id, label_id                                                                                        | Many-to-many. |
| **modules**       | id, board_id, name, color, order                                                                         | Color is a theme token name, not a hex. Unique name per board (case-insensitive). |
| **cards**         | id, board_id, key, lane (status), title, description, module_id → modules (nullable), claimed_by → actors (nullable), claimed_at (nullable), branch (nullable), plan_section_id (nullable, a section id from the plan), idempotency_key (nullable, unique), position (real), created_at, later, owner_task, review_note, review_url | `key` unique per board. `position` is fractional: a dropped card takes the midpoint of its neighbours, no renumbering. `idempotency_key` = `board_id:plan_section_id:title`, set by agent card creation. `later` and `owner_task` are marks, not lanes. Agents skip marked cards unless they ask. Setting a mark releases the claim. An agent move to Review needs `review_note` and `review_url`. |
| **acceptance**    | id, card_id, text, order, done, note                                                                     | A checklist: tick, edit, reorder. Agents may tick by 1-based `check` number. `note` is optional text stored on the check. |
| **card_dependencies** | card_id, depends_on_card_id                                                                          | PK on both. No self-reference. **No cycles** (enforce in the write path; see `src/lib/deps.ts`). Both cards on the same board. |
| **card_links**    | id, card_id, label, url                                                                                  | `http(s)` only. The agent's branch is `cards.branch`, shown as a derived "branch" row. |
| **comments**      | id, card_id, actor_id, body, kind (`message`\|`blocker`\|`decision`), reason (nullable, decisions), resolved_at / resolved_by (nullable, blockers), created_at | `pinned` is just "kind = decision"; do not store it. |
| **events** (trail)| id, board_id, card_id (nullable), comment_id (nullable), actor_id, type, at, summary, reason (nullable), detail (nullable), version (nullable) | Append-only. One row per MCP call or UI action. `comment_id` lets a Trail row open its comment. `version` is set only for `plan_version`. |
| **plan_versions** | board_id, version, author_id → actors, hint, markdown, created_at                                        | PK (board_id, version). Latest = highest version. `markdown` stores each heading's section id as an HTML comment (see Plan section ids). |
| **plan_version_technologies** | board_id, version, position, name, category, catalog_id (nullable), why (nullable)          | The stack of each plan version, stored on the version. `catalog_id` is set when the item came from `src/data/technologies.json` and is null for a custom entry. There is **no technologies table**: the catalog is a file. A stack-only change is a new version. |
| **api_keys**      | id, board_id, actor_id → actors, name, key_hash, last4, all_labels, last_used_at, revoked_at, created_at  | Several per board, one agent each. Store a hash; the raw key is shown once. "Connected" = any non-revoked key used in the last 5 minutes. |
| **api_key_labels** | api_key_id, label_id                                                                                    | Which labels a key may see (ignored when `all_labels`). |
| **read_cursors**  | api_key_id, card_id (nullable), last_comment_id (nullable), last_plan_version, last_rule_set_version, last_event_at, last_event_id | What each key has already read, for notifications. The key-level row (`card_id` null) also stores the `get_updates` cursor. |

Statuses (`lane`): `backlog`, `todo`, `in_progress`, `blocked`, `review`, `done`.
Event types: `plan_version`, `card_created`, `card_moved`, `claimed`, `unclaimed`, `blocker`, `decision`,
`blocker_resolved`, `branch_pushed`, `comment`, `locked_move`, `connection_tested`, `card_updated`.

## Relationships

```
boards 1─* cards 1─* comments            actors 1─* comments / events / claims / plan_versions
boards 1─* labels *─* cards  (card_labels)
boards 1─* modules 1─* cards
cards  *─* cards  (card_dependencies)
cards  1─* card_links, acceptance, comments
users  1─* boards (owner)   users 1─* actors (humans)
boards 1─* plan_versions, events, api_keys   api_keys 1─1 actors (agent)   api_keys 1─* read_cursors
```

## Plan section ids

Every heading in `plan_versions.markdown` carries a short random id as an HTML comment after its text:
`## Title <!-- sec:7f2a -->`. It is stored in the markdown itself, so there is no sections table.

- **Assigned on save** (`assignSectionIds`, called by `addPlanVersion`): a heading without an id gets one; existing ids are kept.
- **Stable:** renaming a heading keeps its id (the comment is on its line), and so does moving it. A heading retyped from scratch reuses the id of a heading with the same title in the previous version. If an id appears twice (copy-paste), the first heading keeps it and the second gets a new one. Headings inside fenced code are ignored.
- **Ids are never recycled:** a new id is checked against every id that has ever appeared in any version of the board's plan (all heading levels, `allSectionIds`), not just the latest. A section deleted in v4 can never have its id given to a different section in v5, so an old `plan_section_id` on a card can never point at the wrong section. (The only deliberate reuse is a heading retyped with the same title as one in the previous version.)
- **Hidden:** the editor never shows the comment and the cursor skips it. Plan highlighting, the viewer and the diff all see the plan with the comments stripped (`stripSectionIds`), so adding ids is never a "change".
- **Agents:** `get_plan` returns `sections: [{ id, title, markdown }]` (one per `#`/`##` heading, text up to the next one, comments removed). That `id` is the `planSectionId` for `create_cards`, `cards.plan_section_id` and the idempotency key `board_id:plan_section_id:title`. A card whose section id is not in the latest plan is skipped with a warning.
- Code: `src/lib/planSections.ts`, `src/features/plan/liveMarkdown.ts` (`hideSectionIds`), `src/services/plans.ts`, `server/app/plans/`. The seed plans carry ids too (deterministic, same title keeps the same id across versions).
- **Removed sections:** if a section is deleted, cards made from it keep their `plan_section_id`; the id just no longer resolves.
  - The Plan page shows a warning, "N cards point at a plan section that is gone", listing each card with a link that opens it (`orphanedCards` in `src/lib/planSections.ts`). It is computed from the latest plan and the cards; nothing is stored.
  - `get_plan_changes(boardId, fromVersion, toVersion)` (`getPlanChangesForAgent`) returns `{ added: [{ id, title, markdown }], renamed: [{ id, from, to }], removed: [{ id, title, cards: [{ id, key, title, status }] }] }`. Sections are matched by id (`diffSections`); a renamed section keeps its id. `cards` on a removed section are the cards that point at it and that the calling key may see (label scope). Unknown versions throw.
- Agent-created cards without `labelIds` get the key's own label scope (otherwise a label-scoped key could not see the cards it made).

## Derived in the UI, never stored

- **Blocker state on a card**: the latest `blocker` comment that is not resolved (`cardInfo.ts`).
- **Connected agents**: non-revoked keys with `last_used_at` in the last 5 minutes (`src/lib/connection.ts`).
- **Notifications for a key**: unread comments on the card it has claimed (after its read cursor), `plan_updated` when a newer plan version exists, and `updates` when someone else changed the board since `get_updates` (`notificationsFor`).
- **"Waiting on SL-xx"**: dependencies whose card is not Done.
- **`blocked_by_dependencies`** (MCP `list_cards` / `get_card`): any dependency not Done.
- **MCP `list_cards`**: short rows (`key`, `title`, `status`, `checks`, marks). Full detail stays on `get_card`.
- **Which version added a technology**: first version of its current unbroken run in `plan_version_technologies`, items compared by `catalog_id` when set, otherwise by lowercase name (`stackOrigins` in `src/lib/versions.ts`).
- **Plan highlighting** (which version each line came from): line diff across `plan_versions` (`src/lib/versions.ts`). Not stored; recompute.
- Tab counts, report totals: aggregates over cards.
- **Version colors**: by version number. Module colors: stored token name.

## Rules the backend must enforce

1. A card can only depend on cards of the same board, and never create a cycle.
2. Agents cannot move a card to To do, Backlog, or Done. A human moves Backlog → To do. A refused agent move writes a `locked_move` event.
3. A `blocker` comment on an In progress card moves it to Blocked (and writes a `card_moved` event with reason "Blocker raised"). Resolving the last open blocker on a Blocked card moves it back to In progress (`card_moved`, reason "Blocker resolved") and writes a `blocker_resolved` event.
4. Removing a label removes it from cards and from key scopes. Deleting a module (not in the UI yet) sets `cards.module_id` to null.
5. `claim_card` is atomic (one `UPDATE … WHERE claimed_by IS NULL`). A claim stops other agents from editing the card. Humans may still edit, comment, move, and unblock a claimed card.
6. Every write (UI or MCP) appends an `events` row.
7. Agent card creation is idempotent per `board_id + plan_section_id + title`: a repeat returns the existing card. A bad card in the batch is skipped with a warning; the rest are still made.
8. Revoked keys are rejected. Every agent response is `{ data, notifications? }`; `notifications` is left out when empty.
9. `set_status` to `in_progress` also claims the card for that key. Moving to Review still drops the claim. Only a human can mark Done.
10. Later and Owner's task are marks. Agents skip those cards in `list_cards` unless `include_marked` is true.

## Decided

- **Blockers can be resolved** (`comments.resolved_at/resolved_by`).
- **Decisions carry a reason** (`comments.reason`); the event copies it so the Trail can show it.
- **Single user per board in v1.** Each board has one owner. No members, invites or roles anywhere. Adding teams later means a `board_members` table; nothing here blocks it.
- **Technologies are a file** (`src/data/technologies.json`), not a table.

## Open points to settle in the ERD

- **Tokens were removed** from the UI and the model. Add `token_estimate` / `tokens_used` back to `cards` only when the numbers can be trusted.
