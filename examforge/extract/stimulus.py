"""Shared texts (stimuli) that several questions refer to."""
from __future__ import annotations

import re


def slice_between(text: str, start: str | None = None, end: str | None = None, include_end: bool = True) -> str:
    """Substring from the literal ``start`` up to (and including) the literal ``end``. Raises if a marker is missing."""
    i = 0
    if start:
        i = text.find(start)
        if i < 0:
            raise ValueError(f"stimulus start {start!r} not found")
    j = len(text)
    if end:
        j = text.find(end, i)
        if j < 0:
            raise ValueError(f"stimulus end {end!r} not found")
        if include_end:
            j += len(end)
    return text[i:j]


def reflow(text: str, remove: list[str] = (), paragraph_re: str | None = None, split_on_blank: bool = True) -> str:
    """Clean a stimulus copied from pdftotext output.

    remove: regexes deleted first (running headers, line numbers...).
    Paragraphs are separated by blank lines (unless ``split_on_blank`` is False, for layouts where blank lines are
    just column or page breaks); with ``paragraph_re`` a new paragraph also starts at each matching line
    (e.g. r"^\\s{2,}" for indented first lines, or a list of known paragraph openings).
    Lines inside a paragraph are joined and end-of-line hyphenation undone.
    """
    for rx in remove:
        text = re.sub(rx, "", text, flags=re.M)
    text = re.sub(r"\u00ad\s*", "", text)
    paragraphs: list[list[str]] = [[]]
    para = re.compile(paragraph_re, re.M) if paragraph_re else None
    for line in text.split("\n"):
        if not line.strip():
            if split_on_blank and paragraphs[-1]:
                paragraphs.append([])
            continue
        if para and para.search(line) and paragraphs[-1]:
            paragraphs.append([])
        paragraphs[-1].append(line.strip())
    out = []
    for p in paragraphs:
        if not p:
            continue
        joined = "\n".join(p)
        joined = re.sub(r"(\w)-\n(\w)", r"\1\2", joined)
        out.append(re.sub(r"\s+", " ", joined).strip())
    return "\n\n".join(out)
