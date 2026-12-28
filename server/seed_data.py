"""Demo board rows loaded by seed.py."""

B1, B2, B3 = "board-mvp", "board-side", "board-voice"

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
    "A human moves a card from Backlog into To do. Agents do not.\n"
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
