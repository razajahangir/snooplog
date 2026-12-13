"""Loads the demo data from the frontend's src/services/memory.ts into the database.

    uv run python seed.py --email you@gmail.com --name "Your Name"

Use the email of the Google account you will sign in with: the boards then belong to you.
Prints the two demo API keys (shown once, like in the app). Safe to run twice: it skips if the data exists.
"""

import argparse
from datetime import UTC, datetime, timedelta

from app.auth import upsert_user
from app.config import load_settings
from app.db import Database, Tx
from app.models import ApiKey
from app.services import keys
from app.services.plans import all_section_ids, assign_section_ids

B1, B2, B3 = "board-mvp", "board-side", "board-voice"


def ago(hours: float) -> str:
    """An ISO timestamp `hours` in the past, in the same format as db.now()."""
    moment = datetime.now(UTC) - timedelta(hours=hours)
    return moment.isoformat(timespec="microseconds").replace("+00:00", "Z")


# ---- The data (copied from memory.ts) -----------------------------------------------------------------

BOARDS = [  # id, name, prefix, background, next card number, hours old
    (B1, "Snooplog MVP", "SL", "warm", 15, 120),
    (B2, "Intelara v2", "SQ", "dusk", 3, 48),
    (B3, "Voice assistant", "VA", "peach", 1, 24),
]

MODULES = [  # id, board, name, color, order
    ("m-ui", B1, "Board UI", "todo", 0), ("m-mcp", B1, "MCP server", "brand", 1), ("m-auth", B1, "Auth", "progress", 2),
    ("m-data", B1, "Data", "subtle", 3), ("m-trail", B1, "Trail", "backlog", 4), ("m-plan", B1, "Plan", "review", 5),
    ("m-report", B1, "Report", "danger", 6), ("m-launch", B2, "Launch", "brand", 0), ("m-content", B2, "Content", "todo", 1),
]  # fmt: skip

# card id, key, board, lane, title, description, module, labels, acceptance, ticked, claimed by, claimed hours ago,
# branch, position, hours old
CARDS = [
    ("c1", "SL-1", B1, "backlog", "Design the trail timeline", "Vertical memory of the board: who did what, and why.", "m-trail", ["design"], ["Filter by decisions / blockers / agent", "Clicking an event opens the card"], 0, None, None, None, 0, 90),
    ("c2", "SL-2", B1, "todo", "Auth with magic link", "Email-only sign in. No passwords in v1.", "m-auth", ["dev"], ["Request link", "Consume token once", "Session cookie"], 0, None, None, None, 0, 80),
    ("c3", "SL-3", B1, "in_progress", "MCP tools: list, move, comment", "Agents pick up cards through MCP. Every tool call must leave a trail event.", "m-mcp", ["dev"], ["list_cards respects label scope", "set_status logs a reason", "add_comment can be a blocker"], 0, "cursor", 0.2, None, 0, 70),
    ("c4", "SL-4", B1, "review", "Schema for boards, cards, trail", "Postgres tables plus a JSONB payload for event metadata.", "m-data", ["dev"], ["Migrations are additive", "Events are append-only"], 1, None, None, "feat/sl-4-schema", 0, 60),
    ("c5", "SL-5", B1, "todo", "Card modal tabs", "Centered modal with Overview, Brief, Context and Thread tabs.", "m-ui", ["design"], ["No scrolling inside a tab", "Thread distinguishes agent vs human"], 0, None, None, None, 1, 55),
    ("c6", "SL-6", B1, "backlog", "API keys scoped by label", "A key can only see cards whose labels it is allowed to sniff.", "m-mcp", ["dev"], ["Generate once, mask after", "Label picker"], 0, None, None, None, 1, 50),
    ("c7", "SL-7", B1, "backlog", "Plan versioning", "Keep v1/v2/v3 of the markdown plan with a short diff hint.", "m-plan", ["dev"], ["Switcher", "Plan versions switch"], 0, None, None, None, 2, 46),
    ("c8", "SL-8", B1, "todo", "Command palette", "Jump to a board, card, or trail event. Create a card. Switch lane.", "m-ui", ["design", "dev"], ["⌘K", "Keyboard-only use"], 0, None, None, None, 2, 40),
    ("c9", "SL-9", B1, "blocked", "Agent presence beacon", "Pulse mint when connected, grey when idle.", "m-mcp", ["design"], ["Sidebar beacon", "Counts only keys used in the last 5 minutes"], 0, None, None, None, 1, 30),
    ("c10", "SL-10", B1, "backlog", "Report export", "Download the project report as markdown.", "m-report", ["dev"], ["Includes decisions and why", "Includes progress by module"], 0, None, None, None, 3, 28),
    ("c11", "SL-11", B1, "todo", "Rule-set file download", "A short markdown file agents can drop into their project.", "m-mcp", ["dev"], ["Download from Connect agent", "Mentions trail + blockers"], 0, None, None, None, 3, 22),
    ("c12", "SL-12", B1, "backlog", "Theme registry", "Adding a theme is adding one object. Semantic tokens only.", "m-ui", ["design"], ["No hex in components", "No flash on load"], 0, None, None, None, 4, 18),
    ("c13", "SL-13", B1, "done", "Status tabs with pagination", "One tab per status, eight cards per page.", "m-ui", ["design"], ["Tab badges show counts", "Page survives a refresh"], 2, None, None, "feat/sl-13-status-tabs", 0, 12),
    ("c14", "SL-14", B1, "review", "Board background picker", "Soft named washes, not uploaded photos for v1.", "m-ui", ["design"], ["Five presets", "Tile preview on home"], 0, None, None, "feat/sl-14-boards", 1, 8),
    ("c15", "SQ-1", B2, "todo", "Write the launch tweet", "One sentence, no jargon.", "m-launch", ["design"], ["Fits in 280", "Includes domain"], 0, None, None, None, 0, 10),
    ("c16", "SQ-2", B2, "backlog", "Record a 30s demo", "Show the plan, a blocker, and an agent finishing a card.", "m-content", ["design"], ["No voiceover required"], 0, None, None, None, 0, 9),
]  # fmt: skip

DEPENDENCIES = [  # the first card waits on the second
    ("c2", "c4"), ("c6", "c3"), ("c7", "c4"), ("c10", "c3"), ("c11", "c6"), ("c12", "c5"), ("c8", "c13"),
]  # fmt: skip

# id, card, actor, body, hours ago, kind, reason, resolved hours ago, resolved by
COMMENTS = [
    ("m1", "c3", "you", "Keep tool names boring: list_cards, move_card, add_comment. Agents guess less.", 26, "decision", "Boring names, fewer surprises", None, None),
    ("m2", "c9", "cursor", "Should card IDs be per board (SL-1) or global?", 6, "blocker", None, None, None),
    ("m3", "c3", "cursor", "Listing by label scope first. Move will wait on the backlog toggle.", 4, "message", None, None, None),
    ("m4", "c4", "you", "Use SQLite WAL for the local cache. Postgres stays the source of truth.", 20, "decision", "Readers never block the single writer, and claim_card stays atomic with one UPDATE … WHERE claimed_by IS NULL.", None, None),
    ("m5", "c13", "cursor", "Eight tabs would be too many, so Blocked and Review stay separate but share the pager.", 11, "message", None, None, None),
    ("m6", "c12", "you", "Semantic tokens only. No hex in components.", 16, "decision", "Keeps themes swappable in one file", None, None),
    ("m7", "c3", "cursor", "Which label does the agent get when none match the key scope?", 7, "blocker", None, 6.5, "you"),
    ("m8", "c3", "you", "None match means an empty list, not an error. Also return blocked_by_dependencies in list_cards.", 0.03, "message", None, None, None),
]  # fmt: skip

# id, type, hours ago, summary, card, actor, reason, detail, comment, plan version
EVENTS = [
    ("e1", "plan_version", 100, "posted plan v1", None, "you", None, None, None, 1),
    ("e2", "card_created", 90, "created SL-01 Design the trail timeline", "c1", "you", None, None, None, None),
    ("e3", "card_created", 80, "created SL-02 Auth with magic link", "c2", "you", None, None, None, None),
    ("e4", "card_created", 70, "created SL-03 MCP tools", "c3", "you", None, None, None, None),
    ("e5", "card_created", 60, "created SL-04 Schema", "c4", "you", None, None, None, None),
    ("e6", "plan_version", 58, "updated plan to v2 · added MCP section", None, "claude", None, None, None, 2),
    ("e7", "card_moved", 56, "moved SL-02 to To do", "c2", "you", "Ready to pick up", None, None, None),
    ("e8", "card_created", 55, "created SL-05 Card modal tabs", "c5", "you", None, None, None, None),
    ("e9", "card_created", 50, "created SL-06 API keys", "c6", "you", None, None, None, None),
    ("e10", "decision", 48, "Semantic tokens only, no hex in components", "c12", "you", "Keeps themes swappable in one file", None, "m6", None),
    ("e11", "card_created", 46, "created SL-07 Plan versioning", "c7", "you", None, None, None, None),
    ("e12", "card_created", 40, "created SL-08 Command palette", "c8", "you", None, None, None, None),
    ("e13", "claimed", 38, "claimed SL-04", "c4", "cursor", None, "claim_card", None, None),
    ("e14", "decision", 0.03, "Use SQLite WAL for the local cache", "c4", "cursor", "Readers never block the single writer, and claim_card stays atomic with one UPDATE … WHERE claimed_by IS NULL.", None, "m4", None),
    ("e15", "branch_pushed", 19, "pushed feat/sl-4-schema", "c4", "cursor", None, None, None, None),
    ("e16", "card_moved", 0.1, "moved SL-04 to Review", "c4", "cursor", None, None, None, None),
    ("e17", "card_created", 18, "created SL-12 Theme registry", "c12", "you", None, None, None, None),
    ("e18", "claimed", 16, "claimed SL-13", "c13", "cursor", None, None, None, None),
    ("e19", "card_created", 16, "created SL-13 Status tabs with pagination", "c13", "you", None, None, None, None),
    ("e20", "branch_pushed", 12, "pushed feat/sl-13-status-tabs", "c13", "cursor", None, None, None, None),
    ("e21", "card_moved", 12, "moved SL-13 to Done", "c13", "cursor", None, None, None, None),
    ("e22", "plan_version", 14, "updated plan to v3 · scoped keys by label", None, "cursor", None, None, None, 3),
    ("e23", "card_created", 10, "created SL-14 Board backgrounds", "c14", "you", None, None, None, None),
    ("e24", "claimed", 0.01, "claimed SL-03", "c3", "cursor", None, "claim_card with atomic lock", None, None),
    ("e25", "card_moved", 8, "moved SL-03 to In progress", "c3", "cursor", None, None, None, None),
    ("e26", "blocker", 0.07, "Should card IDs be per board (SL-1) or global?", "c9", "cursor", None, None, "m2", None),
    ("e27", "decision", 26, "Ten small MCP tools; move and status are one tool", "c3", "you", "Boring names, fewer surprises", None, "m1", None),
    ("e28", "claimed", 5, "claimed SL-09", "c9", "claude", None, None, None, None),
    ("e29", "card_moved", 5, "moved SL-09 to In progress", "c9", "claude", None, None, None, None),
    ("e30", "comment", 4, "commented on SL-03", "c3", "cursor", None, None, "m3", None),
    ("e31", "branch_pushed", 3, "pushed feat/sl-14-boards", "c14", "cursor", None, None, None, None),
    ("e32", "card_moved", 3, "moved SL-14 to Review", "c14", "cursor", None, None, None, None),
]  # fmt: skip

STACK = {  # name, category, catalog id, why
    "react": ("React", "Frontend", "react", "Component model the whole UI is built on"),
    "ts": ("TypeScript", "Language", "typescript", "Types shared between UI and services"),
    "tailwind": ("Tailwind CSS", "Frontend", "tailwindcss", "Semantic tokens map straight onto utilities"),
    "mcp": ("MCP", "AI & agents", "mcp", "The only way agents talk to the board"),
    "python": ("Python", "Language", "python", "Backend language"),
    "fastapi": ("FastAPI", "Backend", "fastapi", "Small, typed HTTP layer over the services"),
    "turso": ("Turso", "Database", "turso", "Hosted SQLite: one writer, cheap reads, claim_card stays atomic"),
}

INTRO = "# Snooplog MVP\n\nA board where agents pick up cards, and every why is kept.\n\n"
GOALS = "## Goals\n- A task list that agents can drive through MCP\n- A trail of decisions, blockers, and branches\n"
MCP_SECTION = (
    "\n## MCP\nTools: save_plan, get_plan, create_cards, list_cards, get_card, claim_card, set_status, update_card, "
    "add_comment, get_recent_comments.\nEvery call writes an event.\n"
)
KEYS_SECTION = (
    "\n## Keys\nKeys are scoped by label. An agent with only `dev` cannot sniff design cards.\n"
    "Backlog → To do stays human unless the board toggle is on.\n"
)

PLAN_VERSIONS = [  # version, author, hint, hours ago, stack, markdown
    (1, "you", "Outline", 100, ["react", "ts", "tailwind"], INTRO + GOALS),
    (2, "claude", "Added MCP section", 58, ["react", "ts", "tailwind", "mcp", "python", "fastapi"], INTRO + GOALS + MCP_SECTION),
    (3, "cursor", "Scoped keys by label", 14, ["react", "ts", "tailwind", "mcp", "python", "fastapi", "turso"],
     INTRO + GOALS.replace("branches\n", "branches\n- Plans keep every version, so the why is never lost\n") + MCP_SECTION + KEYS_SECTION),
]  # fmt: skip

DEMO_KEYS = [  # name, actor id, label, hours since last used, hours old
    ("Cursor – dev", "cursor", "dev", 0.03, 20),
    ("Claude Code – design", "claude", "design", 52, 60),
]


# ---- Loading ---------------------------------------------------------------------------------------


def seed(tx: Tx, email: str, name: str) -> list[tuple[ApiKey, str]]:
    """Insert everything. Returns the demo keys with their raw values."""
    user = upsert_user(tx, email, name, None)
    me = tx.one("SELECT id FROM actors WHERE user_id = :u", u=user.id)
    assert me is not None
    actor = {"you": me["id"], "cursor": "cursor", "claude": "claude"}
    for actor_id, actor_name, initials in (("cursor", "Cursor – dev", "Cu"), ("claude", "Claude Code – design", "CC")):
        tx.run(
            "INSERT INTO actors (id, name, kind, initials) VALUES (:id, :n, 'agent', :i)",
            id=actor_id,
            n=actor_name,
            i=initials,
        )

    for board_id, board_name, prefix, background, next_number, hours in BOARDS:
        tx.run(
            """INSERT INTO boards (id, name, key_prefix, background, theme_id, owner_id, next_card_number, created_at)
               VALUES (:id, :name, :prefix, :bg, 'paper-mint', :owner, :next, :at)""",
            id=board_id, name=board_name, prefix=prefix, bg=background, owner=user.id, next=next_number, at=ago(hours),
        )  # fmt: skip
        for label, color in (("design", "purple"), ("dev", "blue")):
            tx.run(
                "INSERT INTO labels (id, board_id, name, color) VALUES (:id, :b, :n, :c)",
                id=f"{board_id}-{label}", b=board_id, n=label, c=color,
            )  # fmt: skip

    for module_id, board_id, module_name, color, order in MODULES:
        tx.run(
            "INSERT INTO modules (id, board_id, name, color, ord) VALUES (:id, :b, :n, :c, :o)",
            id=module_id, b=board_id, n=module_name, c=color, o=order,
        )  # fmt: skip

    for c in CARDS:
        (
            card_id,
            key,
            board_id,
            lane,
            title,
            description,
            module_id,
            labels,
            acceptance,
            ticked,
            claimed_by,
            claimed_ago,
            branch,
            position,
            card_hours,
        ) = c
        tx.run(
            """INSERT INTO cards (id, board_id, key, status, title, description, module_id, claimed_by, claimed_at,
                                  branch, position, created_at)
               VALUES (:id, :b, :key, :status, :title, :description, :module, :claimed_by, :claimed_at, :branch, :pos, :at)""",
            id=card_id, b=board_id, key=key, status=lane, title=title, description=description, module=module_id,
            claimed_by=claimed_by, claimed_at=ago(claimed_ago) if claimed_ago else None, branch=branch,
            pos=position, at=ago(card_hours),
        )  # fmt: skip
        for label in labels:
            tx.run("INSERT INTO card_labels (card_id, label_id) VALUES (:c, :l)", c=card_id, l=f"{board_id}-{label}")
        for order, text in enumerate(acceptance):
            tx.run(
                "INSERT INTO acceptance_items (id, card_id, text, ord, done) VALUES (:id, :c, :t, :o, :d)",
                id=f"{card_id}-{order + 1}", c=card_id, t=text, o=order, d=int(order < ticked),
            )  # fmt: skip
    tx.run(
        "INSERT INTO card_links (id, card_id, label, url) VALUES ('l1', 'c1', 'Timeline spec', 'https://example.com/trail-timeline-spec')"
    )
    for card_id, depends_on in DEPENDENCIES:
        tx.run("INSERT INTO card_dependencies (card_id, depends_on_card_id) VALUES (:c, :d)", c=card_id, d=depends_on)

    for comment_id, card_id, who, body, comment_hours, kind, comment_reason, resolved_ago, resolved_by in COMMENTS:
        tx.run(
            """INSERT INTO comments (id, card_id, actor_id, body, kind, reason, resolved_at, resolved_by, created_at)
               VALUES (:id, :c, :a, :body, :kind, :reason, :rat, :rby, :at)""",
            id=comment_id, c=card_id, a=actor[who], body=body, kind=kind, reason=comment_reason,
            rat=ago(resolved_ago) if resolved_ago else None, rby=actor[resolved_by] if resolved_by else None,
            at=ago(comment_hours),
        )  # fmt: skip

    for (
        event_id,
        event_type,
        event_hours,
        summary,
        event_card,
        who,
        event_reason,
        detail,
        event_comment,
        version,
    ) in EVENTS:
        tx.run(
            """INSERT INTO events (id, board_id, card_id, comment_id, actor_id, type, at, summary, reason, detail, version)
               VALUES (:id, :b, :card, :comment, :a, :type, :at, :summary, :reason, :detail, :v)""",
            id=event_id, b=B1, card=event_card, comment=event_comment, a=actor[who], type=event_type, at=ago(event_hours),
            summary=summary, reason=event_reason, detail=detail, v=version,
        )  # fmt: skip

    seed_plans(tx, actor)
    return seed_keys(tx, actor)


def seed_plans(tx: Tx, actor: dict[str, str]) -> None:
    """Plan v1 to v3 of the first board. Each heading gets a section id; the same title keeps its id."""
    saved: list[str] = []
    for version, author, hint, hours, stack, markdown in PLAN_VERSIONS:
        with_ids = assign_section_ids(markdown, saved[-1] if saved else "", avoid=all_section_ids(saved))
        saved.append(with_ids)
        tx.run(
            """INSERT INTO plan_versions (board_id, version, author_id, hint, markdown, created_at)
               VALUES (:b, :v, :a, :hint, :md, :at)""",
            b=B1, v=version, a=actor[author], hint=hint, md=with_ids, at=ago(hours),
        )  # fmt: skip
        for position, name in enumerate(stack):
            tech, category, catalog_id, why = STACK[name]
            tx.run(
                """INSERT INTO plan_version_technologies (board_id, version, position, name, category, catalog_id, why)
                   VALUES (:b, :v, :p, :n, :c, :cid, :why)""",
                b=B1, v=version, p=position, n=tech, c=category, cid=catalog_id, why=why,
            )  # fmt: skip


def seed_keys(tx: Tx, actor: dict[str, str]) -> list[tuple[ApiKey, str]]:
    """The two demo keys, acting as the demo agents. Returns each key with its raw value."""
    made = []
    for key_name, actor_id, label, used_ago, hours in DEMO_KEYS:
        raw, key_id = keys.new_raw_key(), f"k-{actor_id}"
        tx.run(
            """INSERT INTO api_keys (id, board_id, actor_id, name, key_hash, last4, all_labels, last_used_at, created_at)
               VALUES (:id, :b, :a, :name, :hash, :last4, 0, :used, :at)""",
            id=key_id, b=B1, a=actor_id, name=key_name, hash=keys.hash_key(raw), last4=raw[-4:],
            used=ago(used_ago), at=ago(hours),
        )  # fmt: skip
        tx.run("INSERT INTO api_key_labels (api_key_id, label_id) VALUES (:k, :l)", k=key_id, l=f"{B1}-{label}")
        made.append((keys.get_key(tx, key_id), raw))
    # The first key has read SL-3 up to comment m3 and has seen plan v2, so it has news waiting.
    tx.run("INSERT INTO read_cursors (api_key_id, card_id, last_comment_id) VALUES ('k-cursor', 'c3', 'm3')")
    keys.mark_plan_seen(tx, "k-cursor", 2)
    return made


def main() -> None:
    parser = argparse.ArgumentParser(description="Load the Snooplog demo data.")
    parser.add_argument("--email", default="raza@example.com", help="the Google account that will own the boards")
    parser.add_argument("--name", default="Raza")
    args = parser.parse_args()

    db = Database(load_settings())
    with db.transaction() as tx:
        if tx.one("SELECT 1 AS x FROM boards WHERE id = :id", id=B1):
            print("Demo data is already loaded. Nothing to do.")
            return
        made = seed(tx, args.email, args.name)
    print(f"Loaded 3 boards, 16 cards and plan v1-v3 for {args.email}. Demo API keys (shown once):")
    for key, raw in made:
        print(f"  {key.name}: {raw}")


if __name__ == "__main__":
    main()
