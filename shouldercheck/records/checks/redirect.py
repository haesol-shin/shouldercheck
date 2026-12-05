"""redirect: a moved-path table row that cannot be used, so lookups would miss or disagree."""

from shouldercheck.records.corpus import Corpus
from shouldercheck.records.findings import Finding


def run(corpus: Corpus) -> list[Finding]:
    severity = corpus.cfg.severity("redirect")
    if severity is None:
        return []
    return [
        Finding("redirect", severity, p.table, p.message, p.line, p.old or None)
        for p in corpus.moves.problems
    ]
