"""Moved-path tables: `moved.tsv` files that map old paths to the paths they moved to.

`shck check` (`dead-link`, `redirect`) and `shck find` read the tables only through this
module, so a lookup and a link diagnosis can never disagree about where a path went.
"""

import posixpath
from dataclasses import dataclass, field

from shouldercheck.records.config import Config
from shouldercheck.records.scan import Scan

TABLE_NAME = "moved.tsv"


@dataclass(frozen=True)
class Entry:
    old: str
    new: str
    table: str
    line: int


@dataclass(frozen=True)
class Problem:
    """A table row that cannot be used; `shck check` reports it as a `redirect` finding."""

    table: str
    line: int
    old: str
    message: str


@dataclass
class Redirects:
    files: set[str]
    dirs: set[str]
    entries: dict[str, Entry] = field(default_factory=dict)
    refused: set[str] = field(default_factory=set)
    problems: list[Problem] = field(default_factory=list)

    def resolve(self, path: str) -> str | None:
        """The existing path that `path` moved to; None when no table moves it or it is refused."""
        found, _ = self._follow(path)
        return found

    def _step(self, path: str) -> str | None:
        """The table key that moves `path`: the path itself, else its longest moved folder."""
        if path in self.entries:
            return path
        parts = path.split("/")
        for depth in range(len(parts), 0, -1):
            key = "/".join(parts[:depth]) + "/"
            if key in self.entries:
                return key
        return None

    def _follow(self, path: str) -> tuple[str | None, str | None]:
        """(target, None), or (None, reason) when the chain is refused or moves nothing."""
        used: list[str] = []
        current = path
        while (key := self._step(current)) is not None:
            if key in self.refused:
                return None, "conflict"
            if key in used:
                chain = " -> ".join([*used, key])
                return None, f"cycle: {chain}"
            used.append(key)
            entry = self.entries[key]
            if key.endswith("/"):
                rest = current[len(key) :] if current.startswith(key) else ""
                current = (entry.new + rest).rstrip("/")
            else:
                current = entry.new
        if not used:
            return None, None
        if current in self.files or current in self.dirs:
            return current, None
        return None, f"target not found: {current}"


def _clean(value: str) -> str | None:
    """A root-relative POSIX path with a kept trailing `/`, or None when it leaves the root."""
    if not value or value.startswith(("/", "~")):
        return None
    path = posixpath.normpath(value)
    if path in (".", "..") or path.startswith("../"):
        return None
    return path + "/" if value.endswith("/") else path


def _parse(rel: str, text: str) -> tuple[list[Entry], list[Problem]]:
    entries, problems = [], []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        cells = line.split("\t")
        old = _clean(cells[0].strip()) if len(cells) == 2 else None
        new = _clean(cells[1].strip()) if len(cells) == 2 else None
        if old is None or new is None:
            message = "expected `old<TAB>new` with paths relative to the root"
            problems.append(Problem(rel, number, cells[0].strip(), message))
        elif old.endswith("/") != new.endswith("/"):
            message = "a folder (ending in /) must move to a folder"
            problems.append(Problem(rel, number, old, message))
        else:
            entries.append(Entry(old, new, rel, number))
    return entries, problems


def _read(cfg: Config, scan: Scan, rel: str) -> str | None:
    try:
        raw = (scan.root / rel).read_bytes()
        if len(raw) > cfg.max_read_chars:
            return None
        return raw.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def load_redirects(cfg: Config, scan: Scan) -> Redirects:
    """Read every `moved.tsv` under the root and record each row that cannot be used."""
    found = Redirects(scan.all_files, scan.all_dirs)
    rows: list[Entry] = []
    for rel in sorted(scan.all_files):
        if posixpath.basename(rel) != TABLE_NAME:
            continue
        text = _read(cfg, scan, rel)
        if text is None:
            found.problems.append(Problem(rel, 1, "", "unreadable table"))
            continue
        entries, problems = _parse(rel, text)
        rows += entries
        found.problems += problems
    targets: dict[str, set[str]] = {}
    for entry in rows:
        targets.setdefault(entry.old, set()).add(entry.new)
        found.entries.setdefault(entry.old, entry)
    found.refused = {old for old, news in targets.items() if len(news) > 1}
    for entry in rows:
        if entry.old in found.refused:
            others = ", ".join(sorted(targets[entry.old]))
            message = f"conflicting targets: {others}"
            found.problems.append(Problem(entry.table, entry.line, entry.old, message))
        elif found.entries[entry.old] is entry:
            _, reason = found._follow(entry.old.rstrip("/"))
            if reason and reason != "conflict":
                found.problems.append(Problem(entry.table, entry.line, entry.old, reason))
    found.problems.sort(key=lambda p: (p.table, p.line))
    return found
