"""The section contract: one definition of a `path#heading` selector, shared by every reader.

`shck pack` prints a section and hashes it; `[size] line_sections` limits lines inside one.
Both call this module, so a heading means the same in each. The written contract and the
shared vectors are in docs/pack.md and tests/memory/section_vectors.json.
"""

from typing import NamedTuple

from shouldercheck.records import markdown


class SectionError(Exception):
    """A selector is malformed, or its heading matches no section or several."""


class Span(NamedTuple):
    """A section as indexes into the line list: `start` is the heading line, `end` is exclusive."""

    start: int
    end: int


def split_selector(selector: str) -> tuple[str, str | None]:
    """`path` or `path#heading` to (path, heading or None); both parts are stripped."""
    path, mark, heading = selector.partition("#")
    path, heading = path.strip(), heading.strip()
    if not path or (mark and not heading):
        raise SectionError("expected path or path#heading")
    return path, heading if mark else None


def _matches(title: str, wanted: str) -> bool:
    return title == wanted or title.startswith((wanted + " ", wanted + "("))


def headings(lines: list[str]) -> list[markdown.Heading]:
    """Only headings outside front matter and code can open or close a section."""
    return [
        heading
        for number, text in markdown.prose_lines(lines, markdown.body_start(lines))
        for heading in markdown.find_headings(text, number)
    ]


def find_sections(
    headings: list[markdown.Heading], line_count: int, wanted: set[str]
) -> list[Span]:
    """Matching spans in source order; end each before a peer or higher heading."""
    spans = []
    for index, first in enumerate(headings):
        if not any(_matches(first.text, title) for title in wanted):
            continue
        end = line_count
        for after in range(index + 1, len(headings)):
            if headings[after].level <= first.level:
                end = headings[after].line - 1
                break
        spans.append(Span(first.line - 1, end))
    return spans


def section(lines: list[str], wanted: str) -> list[str]:
    """The lines of the one section `wanted` names; no match or several is an error."""
    spans = find_sections(headings(lines), len(lines), {wanted})
    if not spans:
        raise SectionError("no heading matches")
    if len(spans) > 1:
        where = ", ".join(str(span.start + 1) for span in spans)
        raise SectionError(f"{len(spans)} headings match (lines {where})")
    return lines[spans[0].start : spans[0].end]
