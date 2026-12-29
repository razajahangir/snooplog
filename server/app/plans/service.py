"""Plan versions, the technology catalog, and what agents read about the plan."""

import json
from pathlib import Path

from app.db import Row, Tx, now
from app.events import record_event
from app.keys.models import ApiKey
from app.limits import (
    MAX_PLAN_VERSIONS,
    MAX_STACK_ITEMS,
    PLAN_MARKDOWN_MAX,
    RULE_HINT_MAX,
    STACK_CATALOG_ID_MAX,
    STACK_CATEGORY_MAX,
    STACK_NAME_MAX,
    STACK_WHY_MAX,
    require_max_chars,
)
from app.plans import queries
from app.plans.errors import NoPlan, TooManyPlanVersions, TooManyStackItems, UnknownVersion
from app.plans.models import (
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
)
from app.plans.section_ids import (
    all_section_ids,
    assign_section_ids,
    plan_sections,
    strip_section_ids,
)
from app.safe_input import require_safe_payload, require_safe_text

CATALOG: list[CatalogTech] = [
    CatalogTech(**item) for item in json.loads((Path(__file__).parent / "technologies.json").read_text())
]


def get_plan(tx: Tx, board_id: str) -> Plan:
    """Every version of the board's plan, oldest first. A board without a plan has no versions."""
    rows = queries.plan_versions_for_board(tx, board_id)
    stacks: dict[int, list[Row]] = {}
    for item in queries.stacks_for_board(tx, board_id):
        stacks.setdefault(item["version"], []).append(item)
    return Plan(board_id=board_id, versions=[_to_version(row, stacks.get(row["version"], [])) for row in rows])


def save_plan(tx: Tx, board_id: str, actor_id: str, markdown: str, hint: str, stack: list[StackItem]) -> int:
    """Store a new plan version and give every heading a stable id. Returns the new version number."""
    require_max_chars(markdown, PLAN_MARKDOWN_MAX, "Plan markdown")
    require_safe_text(markdown, "Plan markdown")
    require_max_chars(hint, RULE_HINT_MAX, "Plan hint")
    require_safe_text(hint, "Plan hint")
    require_safe_payload([item.model_dump() for item in stack], label="Plan stack")
    _check_stack(stack)
    versions = queries.plan_versions_for_board(tx, board_id)
    if len(versions) >= MAX_PLAN_VERSIONS:
        raise TooManyPlanVersions(MAX_PLAN_VERSIONS)
    version = (versions[-1]["version"] if versions else 0) + 1
    previous = versions[-1]["markdown"] if versions else ""
    # Never reuse an id the board has ever had, so an old card can never point at the wrong section.
    ever_used = all_section_ids([row["markdown"] for row in versions])
    with_ids = assign_section_ids(markdown, previous, avoid=ever_used)
    queries.insert_plan_version(tx, board_id, version, actor_id, hint, with_ids, now())
    for position, item in enumerate(stack):
        queries.insert_stack_item(
            tx, board_id, version, position, item.name, item.category, item.catalog_id, item.why
        )
    summary = f"posted plan v{version}" if version == 1 else f"updated plan to v{version}"
    record_event(tx, board_id, actor_id, "plan_version", f"{summary} · {hint}" if hint else summary, version=version)
    return version


def _check_stack(stack: list[StackItem]) -> None:
    if len(stack) > MAX_STACK_ITEMS:
        raise TooManyStackItems(MAX_STACK_ITEMS)
    for item in stack:
        require_max_chars(item.name, STACK_NAME_MAX, "Stack name")
        require_max_chars(item.category, STACK_CATEGORY_MAX, "Stack category")
        if item.catalog_id:
            require_max_chars(item.catalog_id, STACK_CATALOG_ID_MAX, "Stack catalog id")
        if item.why:
            require_max_chars(item.why, STACK_WHY_MAX, "Stack reason")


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
        raise NoPlan()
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
    row = queries.latest_plan_markdown(tx, board_id)
    return {section.id for section in plan_sections(row["markdown"])} if row else set()


def get_plan_for_agent(tx: Tx, board_id: str, version: int | None) -> PlanForAgent | None:
    """The latest version (or the one asked for) with its sections. None when the board has no plan yet."""
    plan = get_plan(tx, board_id)
    chosen = _chosen_version(plan, version)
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
    by_number = {version.version: version for version in plan.versions}
    for number in (from_version, to_version):
        if number not in by_number:
            raise UnknownVersion(number)
    before = plan_sections(by_number[from_version].markdown)
    after = plan_sections(by_number[to_version].markdown)
    before_by_id, after_by_id = {section.id: section for section in before}, {section.id: section for section in after}
    removed = [_removed_section(tx, key, section) for section in before if section.id not in after_by_id]
    return PlanChanges(
        from_version=from_version,
        to_version=to_version,
        added=[section for section in after if section.id not in before_by_id],
        renamed=[
            RenamedSection(id=section.id, from_title=before_by_id[section.id].title, to=section.title)
            for section in after
            if section.id in before_by_id and before_by_id[section.id].title != section.title
        ],
        removed=removed,
    )


def search_technologies(query: str, limit: int = 8) -> list[CatalogTech]:
    """Autocomplete: names that start with the text first, then names that contain it."""
    query_text = query.strip().lower()
    if not query_text:
        return CATALOG[:limit]
    starts = [tech for tech in CATALOG if tech.name.lower().startswith(query_text)]
    contains = [
        tech for tech in CATALOG if query_text in tech.name.lower() and not tech.name.lower().startswith(query_text)
    ]
    return (starts + contains)[:limit]


def _chosen_version(plan: Plan, version: int | None) -> PlanVersion | None:
    if version is None:
        return plan.versions[-1] if plan.versions else None
    chosen = next((item for item in plan.versions if item.version == version), None)
    if chosen is None:
        raise UnknownVersion(version)
    return chosen


def _removed_section(tx: Tx, key: ApiKey, section: PlanSection) -> RemovedSection:
    rows = queries.cards_pointing_at_section(tx, key.board_id, section.id, int(key.all_labels), key.id)
    return RemovedSection(id=section.id, title=section.title, cards=[CardRef(**row) for row in rows])


def _to_version(row: Row, items: list[Row]) -> PlanVersion:
    stack = [
        StackItem(
            position=item["position"], name=item["name"], category=item["category"],
            catalog_id=item["catalog_id"], why=item["why"],
        )
        for item in items
    ]
    return PlanVersion(
        version=row["version"], author_id=row["author_id"], stack=stack, markdown=row["markdown"],
        hint=row["hint"], created_at=row["created_at"],
    )  # fmt: skip
