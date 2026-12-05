"""size: documents, lines and maps that are too long to read or to load into a prompt.

Characters are counted, not bytes or words: Korean text takes three bytes per character and
whitespace-separated words undercount CJK.
"""

from collections.abc import Iterator

from shouldercheck.records import sections
from shouldercheck.records.config import SizeOpts
from shouldercheck.records.corpus import Corpus, Doc
from shouldercheck.records.findings import Finding
from shouldercheck.records.markdown import split_lines


def _document(doc: Doc, corpus: Corpus, primary: str) -> list[Finding]:
    opts = corpus.cfg.size
    chars = len(doc.text)
    if chars > opts.high_chars:
        return [
            Finding(
                "size",
                primary,
                doc.path,
                f"{chars} characters (over {opts.high_chars})",
                target="chars",
            )
        ]
    if chars > opts.warn_chars:
        return [
            Finding(
                "size",
                "candidate",
                doc.path,
                f"{chars} characters (over {opts.warn_chars})",
                target="chars",
            )
        ]
    return []


def _longest_line(doc: Doc, corpus: Corpus, primary: str) -> list[Finding]:
    limit = corpus.cfg.size.max_line_chars
    lengths = [len(line) for line in split_lines(doc.text)]
    longest = max(lengths, default=0)
    if longest <= limit:
        return []
    message = f"line of {longest} characters (over {limit}); {sum(n > limit for n in lengths)} long"
    return [Finding("size", primary, doc.path, message, lengths.index(longest) + 1, "line-length")]


def section_spans(doc: Doc, wanted: set[str]) -> tuple[list[str], list[sections.Span]]:
    """The document's lines without a BOM and the spans of the sections `wanted` names."""
    bom = doc.text.startswith("\ufeff")
    lines = split_lines(doc.text.removeprefix("\ufeff"))
    headings = sections.headings(lines) if bom else doc.parsed.headings
    return lines, sections.find_sections(headings, len(lines), wanted)


def _line_items(doc: Doc, opts: SizeOpts) -> Iterator[tuple[int, str]]:
    if opts.line_sections is None:
        yield from enumerate(split_lines(doc.text), 1)
        return
    wanted = {heading for match, heading in opts.line_sections if match(doc.path)}
    if not wanted:
        return
    lines, spans = section_spans(doc, wanted)
    stop = 0
    for span in spans:
        for i in range(max(stop, span.start), span.end):
            yield i + 1, lines[i]
        stop = max(stop, span.end)


def _long_lines(doc: Doc, corpus: Corpus, primary: str) -> list[Finding]:
    limit = corpus.cfg.size.line_chars
    return [
        Finding(
            "size",
            primary,
            doc.path,
            f"line of {len(line)} characters (over {limit})",
            n,
            "line-chars",
        )
        for n, line in _line_items(doc, corpus.cfg.size)
        if len(line) > limit
    ]


def _lines(doc: Doc, corpus: Corpus, primary: str) -> list[Finding]:
    """`line_chars` names every long line and replaces the one-row `max_line_chars` summary."""
    if corpus.cfg.size.line_chars is None:
        return _longest_line(doc, corpus, primary)
    return _long_lines(doc, corpus, primary)


def _map(doc: Doc, corpus: Corpus) -> list[Finding]:
    opts = corpus.cfg.size
    if not opts.maps(doc.path) or len(doc.text) <= opts.map_budget_chars:
        return []
    message = f"map of {len(doc.text)} characters (budget {opts.map_budget_chars})"
    return [Finding("size", "candidate", doc.path, message, target="map-budget")]


def run(corpus: Corpus) -> list[Finding]:
    primary = corpus.cfg.severity("size")
    if primary is None:
        return []
    findings = []
    for doc in corpus.docs.values():
        if corpus.cfg.size.exclude(doc.path):
            continue
        findings += _document(doc, corpus, primary)
        findings += _lines(doc, corpus, primary)
        findings += _map(doc, corpus)
    return findings
