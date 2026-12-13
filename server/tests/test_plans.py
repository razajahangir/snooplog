"""Plan versions: stable section ids, never-recycled ids, and what changed between versions."""

from collections.abc import Callable

import pytest

from app.db import Database
from app.models import ApiKey, AppError, CardCreate, NewAgentCard, StackItem
from app.services import cards, plans
from tests.conftest import World

MakeKey = Callable[..., tuple[str, ApiKey]]

PLAN_V1 = "# Plan\n\n## Goals\nShip it.\n\n## Keys\nScoped.\n"


def save(db: Database, world: World, markdown: str, hint: str = "") -> int:
    with db.transaction() as tx:
        return plans.save_plan(tx, world.board_id, world.actor_id, markdown, hint, [])


def sections_of(db: Database, world: World, version: int) -> dict[str, str]:
    """title -> id for one plan version."""
    with db.transaction() as tx:
        agent_plan = plans.get_plan_for_agent(tx, world.board_id, version)
    assert agent_plan is not None
    return {s.title: s.id for s in agent_plan.sections}


def test_every_heading_gets_a_section_id() -> None:
    saved = plans.assign_section_ids("# Plan\n\n## Goals\ntext\n")

    assert [s.title for s in plans.plan_sections(saved)] == ["Plan", "Goals"]


def test_headings_inside_code_fences_are_ignored() -> None:
    saved = plans.assign_section_ids("# Plan\n\n```\n# not a heading\n```\n")

    assert [s.title for s in plans.plan_sections(saved)] == ["Plan"]


def test_renaming_a_heading_keeps_its_id(db: Database, world: World) -> None:
    version_1 = save(db, world, PLAN_V1)
    goals_id = sections_of(db, world, version_1)["Goals"]
    with db.transaction() as tx:
        latest = tx.one(
            "SELECT markdown FROM plan_versions WHERE board_id = :b AND version = :v", b=world.board_id, v=version_1
        )
    assert latest is not None
    renamed = latest["markdown"].replace("## Goals", "## Objectives")

    version_2 = save(db, world, renamed)

    assert sections_of(db, world, version_2)["Objectives"] == goals_id


def test_a_retyped_heading_with_the_same_title_reuses_its_id(db: Database, world: World) -> None:
    version_1 = save(db, world, PLAN_V1)
    version_2 = save(db, world, PLAN_V1)  # no ids in the text at all

    assert sections_of(db, world, version_2) == sections_of(db, world, version_1)


def test_a_deleted_sections_id_is_never_given_to_another_section() -> None:
    avoid = {"aaaa"}
    saved = plans.assign_section_ids("# New\n", avoid=avoid)

    assert plans.plan_sections(saved)[0].id != "aaaa"


def test_a_copy_pasted_id_stays_on_the_first_heading_only() -> None:
    saved = plans.assign_section_ids("## One <!-- sec:abcd -->\n\n## Two <!-- sec:abcd -->\n")

    ids = [s.id for s in plans.plan_sections(saved)]
    assert ids[0] == "abcd"
    assert ids[1] != "abcd"


def test_get_plan_hides_the_id_comments(db: Database, world: World) -> None:
    version = save(db, world, PLAN_V1)

    with db.transaction() as tx:
        agent_plan = plans.get_plan_for_agent(tx, world.board_id, version)

    assert agent_plan is not None
    assert "sec:" not in agent_plan.markdown
    assert "sec:" not in agent_plan.sections[0].markdown


def test_saving_a_plan_increments_the_version_and_stores_the_stack(db: Database, world: World) -> None:
    stack = [StackItem(name="FastAPI", category="Backend", catalog_id="fastapi", why="Typed")]
    with db.transaction() as tx:
        version = plans.save_plan(tx, world.board_id, world.actor_id, PLAN_V1, "Second", stack)
        plan = plans.get_plan(tx, world.board_id)

    assert version == 2  # the world fixture already saved version 1
    assert plan.versions[-1].stack[0].name == "FastAPI"


def test_plan_changes_report_added_renamed_and_removed_sections(db: Database, world: World, make_key: MakeKey) -> None:
    _, agent = make_key()
    version_1 = save(db, world, PLAN_V1)
    ids = sections_of(db, world, version_1)
    with db.transaction() as tx:
        row = tx.one(
            "SELECT markdown FROM plan_versions WHERE board_id = :b AND version = :v", b=world.board_id, v=version_1
        )
    assert row is not None
    edited = (
        row["markdown"]
        .replace("## Goals", "## Objectives")
        .replace(f"## Keys <!-- sec:{ids['Keys']} -->\nScoped.\n", "")
    )
    edited += "\n## Report\nExport.\n"
    version_2 = save(db, world, edited)

    with db.transaction() as tx:
        changes = plans.plan_changes_for_agent(tx, agent, version_1, version_2)

    assert [s.title for s in changes.added] == ["Report"]
    assert [(r.from_title, r.to) for r in changes.renamed] == [("Goals", "Objectives")]
    assert [s.title for s in changes.removed] == ["Keys"]


def test_removed_sections_list_the_cards_that_point_at_them(db: Database, world: World, make_key: MakeKey) -> None:
    _, agent = make_key()
    version_1 = save(db, world, PLAN_V1)
    keys_id = sections_of(db, world, version_1)["Keys"]
    with db.transaction() as tx:
        cards.create_cards_for_agent(tx, agent, [NewAgentCard(plan_section_id=keys_id, title="Scoped keys")], {keys_id})
    version_2 = save(db, world, "# Plan\n\n## Goals\nShip it.\n")

    with db.transaction() as tx:
        changes = plans.plan_changes_for_agent(tx, agent, version_1, version_2)

    assert [c.title for c in changes.removed[0].cards] == ["Scoped keys"]


def test_plan_changes_with_an_unknown_version_fails(db: Database, world: World, make_key: MakeKey) -> None:
    _, agent = make_key()

    with pytest.raises(AppError) as error, db.transaction() as tx:
        plans.plan_changes_for_agent(tx, agent, 1, 99)

    assert error.value.code == "unknown_version"


def test_card_creation_uses_the_ids_of_the_latest_plan(db: Database, world: World) -> None:
    with db.transaction() as tx:
        ids = plans.latest_section_ids(tx, world.board_id)
        card = cards.create_card(tx, world.board_id, world.actor_id, CardCreate(title="From plan"), next(iter(ids)))

    assert card.plan_section_id in ids
