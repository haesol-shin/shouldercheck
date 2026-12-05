"""selectors: a profile selector that reads nothing, or reads two places, fails only when used.

`shck pack` stops at the start of a session on such a `[resume]` selector, and a
`[size] line_sections` entry that matches no section limits nothing. Both use the section
contract in `shouldercheck.records.sections`; this check runs the same code before either.
"""

from pathlib import PurePosixPath

from shouldercheck.memory.pack import PackError, select
from shouldercheck.memory.settings import resume_settings
from shouldercheck.records import sections
from shouldercheck.records.checks.size import section_spans
from shouldercheck.records.config import ConfigError
from shouldercheck.records.corpus import Corpus
from shouldercheck.records.findings import Finding

RESUME = "[resume] selectors"
LINES = "[size] line_sections"


def _resume_path(selector: str, fallback: str) -> str:
    """The selector's file, so `--paths` on that file lists it; the profile when unparsable."""
    try:
        return PurePosixPath(sections.split_selector(selector)[0]).as_posix()
    except sections.SectionError:
        return fallback


def _resume(corpus: Corpus, severity: str, profile: str) -> list[Finding]:
    try:
        selectors = resume_settings(corpus.cfg).selectors
    except ConfigError as exc:
        return [Finding("selectors", severity, profile, str(exc), target="[resume]")]
    findings = []
    for selector in selectors:
        try:
            select(corpus.cfg, selector)
        except PackError as exc:
            path = _resume_path(selector, profile)
            message = f"{RESUME}: {exc}"
            findings.append(Finding("selectors", severity, path, message, None, selector))
    return findings


def _line_sections(corpus: Corpus, severity: str) -> list[Finding]:
    """A file without the section is fine; a glob none of whose files has it limits nothing."""
    opts = corpus.cfg.size
    docs = [doc for doc in corpus.docs.values() if not opts.exclude(doc.path)]
    findings = []
    for match, heading in opts.line_sections or ():
        glob = match.patterns[0]
        matched = [doc for doc in docs if match(doc.path)]
        if not matched:
            reason = "no file in scope matches the glob"
        elif not any(section_spans(doc, {heading})[1] for doc in matched):
            reason = f"no heading matches in {len(matched)} matching file(s)"
        else:
            continue
        message = f"{LINES}: {reason}"
        findings.append(Finding("selectors", severity, glob, message, None, f"{glob}#{heading}"))
    return findings


def run(corpus: Corpus) -> list[Finding]:
    severity = corpus.cfg.severity("selectors")
    if severity is None:
        return []
    profile = corpus.cfg.display_path or "built-in profile"
    return _resume(corpus, severity, profile) + _line_sections(corpus, severity)
