"""Stable plan section ids. Python port of src/lib/planSections.ts.

Every heading carries a short id as an HTML comment (`## Title <!-- sec:7f2a -->`), so renaming or
moving a heading keeps its id and no sections table is needed.
"""

import re
import secrets

from app.plans.models import PlanSection

HEADING = re.compile(r"^(#{1,6})[ \t]+(.*)$")
SECTION_ID = re.compile(r"<!--\s*sec:([a-z0-9]+)\s*-->")
SECTION_ID_WITH_SPACE = re.compile(r"[ \t]*<!--\s*sec:[a-z0-9]+\s*-->")
FENCE = re.compile(r"^\s*(```|~~~)")


def _headings(lines: list[str]) -> list[tuple[int, int, str]]:
    """(line number, level, text) of every heading that is not inside a fenced code block."""
    found: list[tuple[int, int, str]] = []
    fenced = False
    for index, line in enumerate(lines):
        if FENCE.match(line):
            fenced = not fenced
        match = None if fenced else HEADING.match(line)
        if match:
            found.append((index, len(match.group(1)), match.group(2)))
    return found


def _title(text: str) -> str:
    return SECTION_ID_WITH_SPACE.sub("", text).strip()


def strip_section_ids(markdown: str) -> str:
    """The plan as people read it: no id comments."""
    lines = markdown.split("\n")
    for index, _level, text in _headings(lines):
        lines[index] = lines[index].replace(text, _title(text), 1).rstrip(" \t")
    return "\n".join(lines)


def all_section_ids(markdowns: list[str]) -> set[str]:
    """Every id that appears in any of these plan versions, at any heading level."""
    ids: set[str] = set()
    for markdown in markdowns:
        for _index, _level, text in _headings(markdown.split("\n")):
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
    for index, _level, text in _headings(lines):
        match = SECTION_ID.search(text)
        section_id = match.group(1) if match else None
        if section_id in taken:
            section_id = None
        if section_id:
            taken.add(section_id)
        found.append((index, text, section_id))

    reusable: dict[str, str] = {}  # ids of the previous version, by lowercase title, that nobody here uses
    for _index, _level, text in _headings(previous.split("\n")):
        match = SECTION_ID.search(text)
        title = _title(text).lower()
        if match and match.group(1) not in taken and title not in reusable:
            reusable[title] = match.group(1)

    for index, text, section_id in found:
        if section_id is None:
            old = reusable.get(_title(text).lower())
            section_id = old if old and old not in taken else secrets.token_hex(2)
            while section_id in taken or (section_id != old and section_id in avoid):
                section_id = secrets.token_hex(2)
            taken.add(section_id)
        level = HEADING.match(lines[index])
        assert level is not None
        lines[index] = f"{level.group(1)} {_title(text)} <!-- sec:{section_id} -->"
    return "\n".join(lines)


def plan_sections(markdown: str) -> list[PlanSection]:
    """One section per `#` or `##` heading: its id, title and the text up to the next such heading."""
    lines = markdown.split("\n")
    heads: list[tuple[int, str, str]] = []
    for index, level, text in _headings(lines):
        match = SECTION_ID.search(text)
        if level <= 2 and match:
            heads.append((index, match.group(1), _title(text)))
    sections: list[PlanSection] = []
    for number, (start, section_id, title) in enumerate(heads):
        end = heads[number + 1][0] if number + 1 < len(heads) else len(lines)
        body = strip_section_ids("\n".join(lines[start:end])).rstrip()
        sections.append(PlanSection(id=section_id, title=title, markdown=body))
    return sections
