"""Parse answer keys ("gabaritos") printed as number/letter pairs."""
from __future__ import annotations

import re

PAIR_RE = r"(?<!\d)(\d{1,3})\s*[:\-–.)]?\s*([A-H]|X|\*|NULA|ANULADA|Anulada|ANNULLED)(?![a-zA-Z])"
ANNULLED = {"X", "*", "NULA", "ANULADA", "ANNULLED"}


def cut(text: str, start: str | None = None, end: str | None = None) -> str:
    """Text after the first match of ``start`` and before the next match of ``end`` (regexes)."""
    if start:
        m = re.search(start, text)
        if not m:
            raise ValueError(f"answer key start {start!r} not found")
        text = text[m.end():]
    if end:
        m = re.search(end, text)
        if m:
            text = text[: m.start()]
    return text


def parse_answer_key(text: str, start: str | None = None, end: str | None = None,
                     pair_re: str = PAIR_RE) -> dict[int, str | None]:
    """{question number: letter}; annulled questions map to None. The first pair seen for a number wins."""
    key: dict[int, str | None] = {}
    for n, ans in re.findall(pair_re, cut(text, start, end)):
        n = int(n)
        if n not in key:
            key[n] = None if ans.upper() in ANNULLED else ans.upper()
    return key


def key_string(key: dict[int, str | None], last: int | None = None) -> str:
    """Compact one-line view, '?' for missing and 'X' for annulled; handy when debugging an extractor."""
    last = last or max(key, default=0)
    return "".join("?" if n not in key else (key[n] or "X") for n in range(1, last + 1))
