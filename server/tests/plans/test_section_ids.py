"""Stable plan section ids."""

from app.plans.section_ids import assign_section_ids, plan_sections


def test_every_heading_gets_a_section_id() -> None:
    saved = assign_section_ids("# Plan\n\n## Goals\ntext\n")

    assert [section.title for section in plan_sections(saved)] == ["Plan", "Goals"]


def test_headings_inside_code_fences_are_ignored() -> None:
    saved = assign_section_ids("# Plan\n\n```\n# not a heading\n```\n")

    assert [section.title for section in plan_sections(saved)] == ["Plan"]


def test_a_deleted_sections_id_is_never_given_to_another_section() -> None:
    avoid = {"aaaa"}
    saved = assign_section_ids("# New\n", avoid=avoid)

    assert plan_sections(saved)[0].id != "aaaa"


def test_a_copy_pasted_id_stays_on_the_first_heading_only() -> None:
    saved = assign_section_ids("## One <!-- sec:abcd -->\n\n## Two <!-- sec:abcd -->\n")

    ids = [section.id for section in plan_sections(saved)]
    assert ids[0] == "abcd"
    assert ids[1] != "abcd"
