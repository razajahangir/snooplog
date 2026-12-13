# Schema changes: structured card context

Modules, dependencies and links are now their own data instead of free text on the card.

## Before → after

| Before (on `Card`)          | After                                                        |
| --------------------------- | ------------------------------------------------------------ |
| `module: string`            | `module_id: string \| null` → `modules.id`                   |
| `dependsOn: string[]`       | rows in `card_dependencies`                                  |
| `links: string[]`           | `links: { id, label, url }[]` (`https?://` only)             |
| (branch was only a field)   | `branch` still on the card; shown in Links as a "branch" row |

## Tables

```sql
CREATE TABLE modules (
  id        TEXT PRIMARY KEY,
  board_id  TEXT NOT NULL REFERENCES boards(id),
  name      TEXT NOT NULL,
  color     TEXT NOT NULL,          -- a theme token name: brand|todo|backlog|progress|review|danger|subtle
  ord       INTEGER NOT NULL,
  UNIQUE (board_id, name COLLATE NOCASE)
);

ALTER TABLE cards ADD COLUMN module_id TEXT REFERENCES modules(id) ON DELETE SET NULL;

CREATE TABLE card_dependencies (
  card_id             TEXT NOT NULL REFERENCES cards(id) ON DELETE CASCADE,
  depends_on_card_id  TEXT NOT NULL REFERENCES cards(id) ON DELETE CASCADE,
  PRIMARY KEY (card_id, depends_on_card_id),
  CHECK (card_id <> depends_on_card_id)
);
```

Cycles cannot be expressed in SQL, so the server must reject an insert when `depends_on_card_id`
already reaches `card_id`. The UI does this in `src/lib/deps.ts` (`dependencyError`); the same rule
belongs in the MCP/API write path.

## Migration

There is no database yet, so the "migration" is the seed in `src/services/memory.ts`:
each old `module: 'mcp'` became `moduleId: 'm-mcp'` pointing at a row in the new `modules` list, and the
old `dependsOn` arrays became rows in `dependencies`. When Turso arrives, backfill with:

```sql
INSERT INTO modules (id, board_id, name, color, ord)
SELECT lower(hex(randomblob(4))), board_id, module, 'subtle', ROW_NUMBER() OVER (PARTITION BY board_id ORDER BY module)
FROM (SELECT DISTINCT board_id, module FROM cards WHERE module <> '');

UPDATE cards SET module_id = (SELECT m.id FROM modules m WHERE m.board_id = cards.board_id AND m.name = cards.module);

INSERT INTO card_dependencies SELECT id, dep.value FROM cards, json_each(cards.depends_on) dep;
```

## MCP

- `get_card` → card plus `dependencies: [{ id, key, title, status, done }]` and `blocked_by_dependencies`.
- `list_cards` → every card carries `blocked_by_dependencies` (true when any dependency is not Done).
  Agents must skip To do cards where it is true (rule added to the downloadable `agent-rules.md`).
- In the frontend seam these are `getCardForAgent` / `listCardsForAgent` in `src/services/agent.ts`.

## Trail

`card_updated` event type: "set module of SL-06 to MCP server", "made SL-06 wait on SL-03",
"removed SL-03 from what SL-06 waits on".

---

# ERD alignment: users, keys, blockers, decisions, stack, checklist

Every type and seed change, in `src/types.ts` and `src/services/memory.ts`.

## Types

| Type | Change |
| ---- | ------ |
| `User` | **New.** `{ id, email, name, avatarUrl }`. |
| `Actor` | `+ userId: string \| null` (humans point at a user, agents are null). |
| `Board` | `+ ownerId`, `+ nextCardNumber`. **Removed** `connectedAgentId`. |
| `BoardKey` | **Removed.** Replaced by `ApiKey`. |
| `ApiKey` | **New.** `{ id, boardId, actorId, name, last4, allLabels, labelIds, lastUsedAt, revokedAt, createdAt }`. The raw key is never stored. |
| `ReadCursor` | **New.** `{ keyId, cardId, lastCommentId, lastPlanVersion }`. |
| `AgentNotifications`, `AgentResult<T>` | **New.** Every agent service call returns `{ data, notifications? }`. |
| `AcceptanceItem` | **New.** `{ id, text, order, done }`. `Card.acceptance` is now `AcceptanceItem[]` (was `string[]`). |
| `Card` | `+ claimedAt`, `+ planSectionId`, `+ idempotencyKey`. `position` is now a fractional number. |
| `Comment` | `+ reason` (decisions), `+ resolvedAt`, `+ resolvedBy` (blockers). |
| `TrailEvent` | `+ commentId`. New `EventType` `blocker_resolved`. |
| `Technology` | **Removed** (no technologies table). |
| `CatalogTech` | **New.** `{ id, name, category, icon }`, read from `src/data/technologies.json`. |
| `StackItem` | **New.** `{ position, name, category, catalogId \| null, why \| null }`. |
| `PlanVersion.stack` | Was `string[]` of technology ids, now `StackItem[]`. |

## Seed (first `memory.ts`, now `server/seed.py`)

- `users`: one user, Raza (`u-raza`). `actors`: `you` has `userId: 'u-raza'`; the agents are named after their keys ("Cursor – dev", "Claude Code – design").
- `boards`: `ownerId: 'u-raza'`; `nextCardNumber` 15 / 3 / 1; `connectedAgentId` removed.
- `keys` → `apiKeys`: two keys on Snooplog MVP (`k1` Cursor – dev, used about 2 minutes ago, so the board shows as connected; `k2` Claude Code – design, last used 2 days ago).
- `readCursors`: `k1` has read SL-3 up to comment `m3` and seen plan v2 (so it has one unread comment and `plan_updated`).
- Cards: acceptance criteria are checklist items (SL-4 and SL-13 partly ticked); SL-3 has `claimedAt`; new fields default to null.
- Comments: decisions carry a `reason`; `m7` is a resolved blocker on SL-3; `m8` is an unread human comment.
- Events: five events link to their comment through `commentId`.
- `technologies` table **removed**. Plan v1 to v3 stacks use the new `StackItem` shape, with a `why` on each item.

## Catalog

`src/data/technologies.json`: 90 technologies in 8 categories (Language, Frontend, Backend, Database, Infra, AI & agents, Tooling, Other). `icon` holds a simple-icons slug, or is empty when there is no good match. The UI currently draws one lucide icon per category (and a generic icon for custom items) and does not render the slug. `src/services/technologies.ts` only reads the file (`listTechnologies`, `searchTechnologies`).

## Services

- New: `users.ts`, `agent.ts` (`createCardsForAgent`, `notificationsFor`, and the agent reads/claims), `lib/position.ts`, `lib/connection.ts`, `lib/planSections.ts`.
- `keys.ts`: `createKey`, `revokeKey`, `setKeyLabels`, `touchKey` (several keys per board; creating one creates its agent actor).
- `comments.ts`: `resolveComment`. `cards.ts`: keys come from `nextCardNumber`; `moveCard` takes a midpoint position; `claimCard` stamps `claimedAt`.
- `plans.ts`/`versions.ts`: `stackOrigins` and `sameStack` compare by `catalogId`, else lowercase name.

## SQL sketch

```sql
ALTER TABLE boards ADD COLUMN owner_id TEXT NOT NULL;
ALTER TABLE boards ADD COLUMN next_card_number INTEGER NOT NULL DEFAULT 1;
ALTER TABLE boards DROP COLUMN connected_agent_id;
ALTER TABLE actors ADD COLUMN user_id TEXT REFERENCES users(id);
ALTER TABLE cards ADD COLUMN claimed_at TEXT, ADD COLUMN plan_section_id TEXT, ADD COLUMN idempotency_key TEXT UNIQUE;
ALTER TABLE cards ALTER COLUMN position TYPE REAL;
ALTER TABLE comments ADD COLUMN reason TEXT, ADD COLUMN resolved_at TEXT, ADD COLUMN resolved_by TEXT;
ALTER TABLE events ADD COLUMN comment_id TEXT;
ALTER TABLE acceptance ADD COLUMN done INTEGER NOT NULL DEFAULT 0;
DROP TABLE technologies;
ALTER TABLE plan_version_technologies DROP COLUMN technology_id;
ALTER TABLE plan_version_technologies ADD COLUMN position INTEGER, ADD COLUMN name TEXT, ADD COLUMN category TEXT, ADD COLUMN catalog_id TEXT, ADD COLUMN why TEXT;
```

---

# Stable plan section ids

- **No new column or table.** Section ids live in `plan_versions.markdown` as `<!-- sec:xxxx -->` after each heading. Format: 4 lowercase hex characters, unique within a plan version.
- `Card.planSectionId` now holds that id (it used to be specified as a heading slug). `Card.idempotencyKey` is still `boardId:planSectionId`.
- `src/lib/planSections.ts`: `assignSectionIds` (on save), `stripSectionIds` (display and diff), `planSections` (`{ id, title, markdown }[]`), `seedId` (deterministic ids for the seed).
- `getPlanForAgent` returns `{ version, authorId, hint, createdAt, stack, markdown (comments stripped), sections }`. `createCardsForAgent` throws on a `planSectionId` that is not in the latest plan.
- Seed: all three plan versions of every board now contain ids; headings with the same title share an id across versions.
- Backfill for existing rows: run `assignSectionIds` over each board's versions in order, passing the previous version's markdown so ids carry over.

## Follow-ups: ids never recycled, plan changes, orphan warning

- `assignSectionIds` takes an `avoid` set; `addPlanVersion` and the seed pass `allSectionIds` of every earlier version of the board.
- New in `src/lib/planSections.ts`: `allSectionIds`, `diffSections`, `orphanedCards`.
- New agent function `getPlanChangesForAgent(boardId, fromVersion, toVersion, keyId)` in `src/services/agent.ts`. Returns `{ data: { fromVersion, toVersion, added, renamed, removed }, notifications? }`.
- `createCardsForAgent`: cards without `labelIds` default to the key's label scope.
- Plan page: warning listing cards whose `planSectionId` no longer resolves. No schema change.
