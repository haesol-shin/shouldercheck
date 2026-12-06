"""`shck pack`: print the sections a session must read, with a receipt of what was printed.

A selector is `path` (the whole file) or `path#heading`. The receipt (selector, characters,
sha256) lets a later reader prove which text was shown without keeping the text.
"""

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from shouldercheck.records import markdown, sections
from shouldercheck.records.config import Config

LANGUAGE = "md"
BACKTICKS = re.compile(r"`+")


class PackError(Exception):
    """A selector cannot be served, or the output would be too large (exit 2)."""


@dataclass(frozen=True)
class Piece:
    selector: str
    text: str
    chars: int
    sha256: str


def _file(cfg: Config, rel: str) -> Path:
    try:
        root = cfg.root.resolve()
        target = (root / rel).resolve()
        if not target.is_relative_to(root):
            raise PackError("path leaves the record base")
        if not target.is_file():
            raise PackError("no such file")
    except (OSError, ValueError, RuntimeError) as exc:
        raise PackError(f"invalid file path ({exc})") from exc
    return target


def _lines(target: Path) -> list[str]:
    try:
        raw = target.read_bytes().decode("utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise PackError(f"cannot read the file as UTF-8 ({exc})") from exc
    return markdown.split_lines(raw)


def select(cfg: Config, selector: str) -> list[str]:
    """The lines a selector names. The error gives the reason; callers name the selector."""
    try:
        rel, wanted = sections.split_selector(selector)
        lines = _lines(_file(cfg, rel))
        return lines if wanted is None else sections.section(lines, wanted)
    except sections.SectionError as exc:
        raise PackError(str(exc)) from exc


def pick(cfg: Config, selector: str) -> Piece:
    try:
        lines = select(cfg, selector)
    except PackError as exc:
        raise PackError(f"selector {selector!r}: {exc}") from exc
    # Keep internal whitespace; only the end of the selected text is trimmed.
    text = "\n".join(lines).rstrip()
    return Piece(selector, text, len(text), hashlib.sha256(text.encode("utf-8")).hexdigest())


def pack(
    cfg: Config, selectors: tuple[str, ...], max_chars: int, cap: str = "[resume] max_chars"
) -> list[Piece]:
    """Select every piece or none; `cap` names the setting the caller drew `max_chars` from."""
    if not selectors:
        raise PackError("no selectors: name some, or set `selectors` in [resume]")
    pieces = [pick(cfg, selector) for selector in selectors]
    total = sum(piece.chars for piece in pieces)
    if total > max_chars:
        raise PackError(
            f"{total} characters selected, over max_chars {max_chars}; "
            f"narrow the selectors or raise {cap}"
        )
    return pieces


def _fenced(text: str, info: str = "") -> str:
    # The fence must be longer than any backtick run inside, or the text would close it.
    longest = max((len(run) for run in BACKTICKS.findall(text)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}{info}\n{text}\n{fence}\n"


def render_text(pieces: list[Piece]) -> str:
    out = ["shck pack\n"]
    for number, piece in enumerate(pieces, 1):
        out.append(f"\n[{number}] {piece.selector}\n{_fenced(piece.text, LANGUAGE)}")
    receipt = "\n".join(f"{p.sha256}  {p.chars}  {p.selector}" for p in pieces)
    out.append(f"\nreceipt\n{_fenced(receipt, 'text')}")
    return "".join(out)


def to_json(pieces: list[Piece]) -> dict:
    return {
        "total_chars": sum(piece.chars for piece in pieces),
        "sections": [
            {"selector": p.selector, "chars": p.chars, "sha256": p.sha256, "text": p.text}
            for p in pieces
        ],
    }
