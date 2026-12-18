"""Plan versions, stable section ids, the technology catalog, and what agents read about the plan.

Section ids are the Python port of src/lib/planSections.ts. Every heading carries a short id as an HTML
comment (`## Title <!-- sec:7f2a -->`), so renaming or moving a heading keeps its id and no sections table
is needed.
"""

import json
import re
import secrets
from pathlib import Path

from app.db import Row, Tx, now
from app.events import record_event
from app.limits import PLAN_MARKDOWN_MAX, require_max_chars
from app.safe_input import require_safe_payload, require_safe_text
from app.models import (
    ApiKey,
    AppError,
    CardRef,
    CatalogTech,
    Plan,
    PlanChanges,
    PlanForAgent,
    PlanSection,
    PlanVersion,
    RemovedSection,
    RenamedSection,
    StackItem,
)  # fmt: skip
from app.services.cards import IN_KEY_SCOPE, scope_params

HEADING = re.compile(r"^(#{1,6})[ \t]+(.*)$")
SECTION_ID = re.compile(r"<!--\s*sec:([a-z0-9]+)\s*-->")
SECTION_ID_WITH_SPACE = re.compile(r"[ \t]*<!--\s*sec:[a-z0-9]+\s*-->")
FENCE = re.compile(r"^\s*(```|~~~)")

CATALOG: list[CatalogTech] = [
    CatalogTech(**item) for item in json.loads((Path(__file__).parent.parent / "technologies.json").read_text())
]


# ---- Plan versions ---------------------------------------------------------------------------------


def get_plan(tx: Tx, board_id: str) -> Plan:
    """Every version of the board's plan, oldest first. A board without a plan has no versions."""
    rows = tx.all("SELECT * FROM plan_versions WHERE board_id = :b ORDER BY version", b=board_id)
    return Plan(board_id=board_id, versions=[_to_version(tx, row) for row in rows])


def save_plan(tx: Tx, board_id: str, actor_id: str, markdown: str, hint: str, stack: list[StackItem]) -> int:
    """Store a new plan version and give every heading a stable id. Returns the new version number."""
    require_max_chars(markdown, PLAN_MARKDOWN_MAX, "Plan markdown")
    require_safe_text(markdown, "Plan markdown")
    require_safe_text(hint, "Plan hint")
    require_safe_payload([item.model_dump() for item in stack], label="Plan stack")
    versions = tx.all("SELECT version, markdown FROM plan_versions WHERE board_id = :b ORDER BY version", b=board_id)
    version = (versions[-1]["version"] if versions else 0) + 1
    previous = versions[-1]["markdown"] if versions else ""
    # Never reuse an id the board has ever had, so an old card can never point at the wrong section.
    ever_used = all_section_ids([v["markdown"] for v in versions])
    with_ids = assign_section_ids(markdown, previous, avoid=ever_used)
    tx.run(
        """INSERT INTO plan_versions (board_id, version, author_id, hint, markdown, created_at)
           VALUES (:b, :v, :author, :hint, :markdown, :at)""",
        b=board_id, v=version, author=actor_id, hint=hint, markdown=with_ids, at=now(),
    )  # fmt: skip
    for position, item in enumerate(stack):
        tx.run(
            """INSERT INTO plan_version_technologies (board_id, version, position, name, category, catalog_id, why)
               VALUES (:b, :v, :position, :name, :category, :catalog_id, :why)""",
            b=board_id, v=version, position=position, name=item.name, category=item.category,
            catalog_id=item.catalog_id, why=item.why,
        )  # fmt: skip
    summary = f"posted plan v{version}" if version == 1 else f"updated plan to v{version}"
    record_event(tx, board_id, actor_id, "plan_version", f"{summary} · {hint}" if hint else summary, version=version)
    return version


def stack_item_key(name: str, catalog_id: str | None) -> str:
    """Same identity the board uses: catalog id when there is one, otherwise the lowercase name."""
    if catalog_id:
        return f"catalog:{catalog_id}"
    return f"name:{name.strip().lower()}"


def add_stack_item(
    tx: Tx, board_id: str, actor_id: str, name: str, category: str, why: str | None, catalog_id: str | None
) -> int:
    """Append one technology as a new plan version. A duplicate stack key leaves the version unchanged."""
    plan = get_plan(tx, board_id)
    if not plan.versions:
        raise AppError("no_plan", "Save a plan before adding to the stack.", 400)
    latest = plan.versions[-1]
    key = stack_item_key(name, catalog_id)
    if any(stack_item_key(item.name, item.catalog_id) == key for item in latest.stack):
        return latest.version
    added = StackItem(name=name.strip(), category=category.strip(), catalog_id=catalog_id or None, why=why)
    return save_plan(
        tx, board_id, actor_id, latest.markdown, f"Added {name.strip()} to the stack", [*latest.stack, added]
    )


def latest_section_ids(tx: Tx, board_id: str) -> set[str]:
    """Ids of the sections in the latest plan: the only ids `create_cards` accepts."""
    row = tx.one("SELECT markdown FROM plan_versions WHERE board_id = :b ORDER BY version DESC LIMIT 1", b=board_id)
    return {section.id for section in plan_sections(row["markdown"])} if row else set()


# ---- What agents read ----------------------------------------------------------------------------


def get_plan_for_agent(tx: Tx, board_id: str, version: int | None) -> PlanForAgent | None:
    """The latest version (or the one asked for) with its sections. None when the board has no plan yet."""
    plan = get_plan(tx, board_id)
    if version is None:
        chosen = plan.versions[-1] if plan.versions else None
    else:
        chosen = next((v for v in plan.versions if v.version == version), None)
        if chosen is None:
            raise AppError("unknown_version", f"Plan version {version} does not exist.", 404)
    if chosen is None:
        return None
    return PlanForAgent(
        version=chosen.version, author_id=chosen.author_id, hint=chosen.hint, created_at=chosen.created_at,
        stack=chosen.stack, markdown=strip_section_ids(chosen.markdown), sections=plan_sections(chosen.markdown),
    )  # fmt: skip


def plan_changes_for_agent(tx: Tx, key: ApiKey, from_version: int, to_version: int) -> PlanChanges:
    """Sections added, renamed and removed between two versions, matched by id.

    Each removed section lists the cards still pointing at it (that this key may see), so the agent can re-home them.
    """
    plan = get_plan(tx, key.board_id)
    by_number = {v.version: v for v in plan.versions}
    for number in (from_version, to_version):
        if number not in by_number:
            raise AppError("unknown_version", f"Plan version {number} does not exist.", 404)
    before = plan_sections(by_number[from_version].markdown)
    after = plan_sections(by_number[to_version].markdown)
    before_by_id, after_by_id = {s.id: s for s in before}, {s.id: s for s in after}
    removed: list[RemovedSection] = []
    for section in before:
        if section.id in after_by_id:
            continue
        rows = tx.all(
            f"""SELECT c.id, c.key, c.title, c.status FROM cards c
                WHERE c.board_id = :board AND c.plan_section_id = :section AND {IN_KEY_SCOPE} ORDER BY c.key""",
            board=key.board_id, section=section.id, **scope_params(key),
        )  # fmt: skip
        removed.append(RemovedSection(id=section.id, title=section.title, cards=[CardRef(**row) for row in rows]))
    return PlanChanges(
        from_version=from_version,
        to_version=to_version,
        added=[s for s in after if s.id not in before_by_id],
        renamed=[
            RenamedSection(id=s.id, from_title=before_by_id[s.id].title, to=s.title)
            for s in after
            if s.id in before_by_id and before_by_id[s.id].title != s.title
        ],
        removed=removed,
    )  # fmt: skip


# ---- Technology catalog (a file, not a table) -----------------------------------------------------------


def search_technologies(query: str, limit: int = 8) -> list[CatalogTech]:
    """Autocomplete: names that start with the text first, then names that contain it."""
    q = query.strip().lower()
    if not q:
        return CATALOG[:limit]
    starts = [t for t in CATALOG if t.name.lower().startswith(q)]
    contains = [t for t in CATALOG if q in t.name.lower() and not t.name.lower().startswith(q)]
    return (starts + contains)[:limit]


# ---- Section ids (port of src/lib/planSections.ts) --------------------------------------------------


def _headings(lines: list[str]) -> list[tuple[int, int, str]]:
    """(line number, level, text) of every heading that is not inside a fenced code block."""
    found: list[tuple[int, int, str]] = []
    fenced = False
    for i, line in enumerate(lines):
        if FENCE.match(line):
            fenced = not fenced
        match = None if fenced else HEADING.match(line)
        if match:
            found.append((i, len(match.group(1)), match.group(2)))
    return found


def _title(text: str) -> str:
    return SECTION_ID_WITH_SPACE.sub("", text).strip()


def strip_section_ids(markdown: str) -> str:
    """The plan as people read it: no id comments."""
    lines = markdown.split("\n")
    for i, _level, text in _headings(lines):
        lines[i] = lines[i].replace(text, _title(text), 1).rstrip(" \t")
    return "\n".join(lines)


def all_section_ids(markdowns: list[str]) -> set[str]:
    """Every id that appears in any of these plan versions, at any heading level."""
    ids: set[str] = set()
    for markdown in markdowns:
        for _i, _level, text in _headings(markdown.split("\n")):
            match = SECTION_ID.search(text)
            if match:
                ids.add(match.group(1))
    return ids


def assign_section_ids(markdown: str, previous: str = "", avoid: set[str] | None = None) -> str:
    """Give every heading without an id a new one, and keep the ids it already has.

    - A heading retyped from scratch reuses the id of a heading with the same title in `previous`.
    - An id that appears twice (copy-paste) stays on the first heading; the second gets a new one.
    - A brand-new id never equals one in `avoid`.
    """
    avoid = avoid or set()
    lines = markdown.split("\n")
    found: list[tuple[int, str, str | None]] = []  # (line number, text, id)
    taken: set[str] = set()
    for i, _level, text in _headings(lines):
        match = SECTION_ID.search(text)
        section_id = match.group(1) if match else None
        if section_id in taken:
            section_id = None
        if section_id:
            taken.add(section_id)
        found.append((i, text, section_id))

    reusable: dict[str, str] = {}  # ids of the previous version, by lowercase title, that nobody here uses
    for _i, _level, text in _headings(previous.split("\n")):
        match = SECTION_ID.search(text)
        title = _title(text).lower()
        if match and match.group(1) not in taken and title not in reusable:
            reusable[title] = match.group(1)

    for i, text, section_id in found:
        if section_id is None:
            old = reusable.get(_title(text).lower())
            section_id = old if old and old not in taken else secrets.token_hex(2)
            while section_id in taken or (section_id != old and section_id in avoid):
                section_id = secrets.token_hex(2)
            taken.add(section_id)
        level = HEADING.match(lines[i])
        assert level is not None
        lines[i] = f"{level.group(1)} {_title(text)} <!-- sec:{section_id} -->"
    return "\n".join(lines)


def plan_sections(markdown: str) -> list[PlanSection]:
    """One section per `#` or `##` heading: its id, title and the text up to the next such heading."""
    lines = markdown.split("\n")
    heads: list[tuple[int, str, str]] = []
    for i, level, text in _headings(lines):
        match = SECTION_ID.search(text)
        if level <= 2 and match:
            heads.append((i, match.group(1), _title(text)))
    sections: list[PlanSection] = []
    for n, (start, section_id, title) in enumerate(heads):
        end = heads[n + 1][0] if n + 1 < len(heads) else len(lines)
        body = strip_section_ids("\n".join(lines[start:end])).rstrip()
        sections.append(PlanSection(id=section_id, title=title, markdown=body))
    return sections


def _to_version(tx: Tx, row: Row) -> PlanVersion:
    items = tx.all(
        "SELECT * FROM plan_version_technologies WHERE board_id = :b AND version = :v ORDER BY position",
        b=row["board_id"], v=row["version"],
    )  # fmt: skip
    stack = [
        StackItem(
            position=i["position"], name=i["name"], category=i["category"], catalog_id=i["catalog_id"], why=i["why"]
        )
        for i in items
    ]  # fmt: skip
    return PlanVersion(
        version=row["version"], author_id=row["author_id"], stack=stack, markdown=row["markdown"],
        hint=row["hint"], created_at=row["created_at"],
    )  # fmt: skip
