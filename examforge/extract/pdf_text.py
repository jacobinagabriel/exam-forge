"""PDF → text with poppler's pdftotext, splitting two-column pages at the gutter."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path


def page_count(pdf: Path) -> int:
    info = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True, check=True).stdout
    return int(re.search(r"Pages:\s+(\d+)", info).group(1))


def plain_text(pdf: Path, layout: bool = True, first: int | None = None, last: int | None = None) -> str:
    cmd = ["pdftotext"] + (["-layout"] if layout else [])
    if first:
        cmd += ["-f", str(first)]
    if last:
        cmd += ["-l", str(last)]
    return subprocess.run(cmd + [str(pdf), "-"], capture_output=True, text=True, check=True).stdout


def find_gutter(lines: list[str], threshold: float = 0.06, min_lines: int = 8) -> int | None:
    """Column position (30–70% of the width) where almost every long line has a space, or None."""
    width = max((len(line) for line in lines), default=0)
    best = None
    for pos in range(int(width * 0.3), int(width * 0.7)):
        long = [line for line in lines if len(line) > pos + 3 and line.strip()]
        if len(long) < min_lines:
            continue
        score = sum(1 for line in long if line[pos] != " ") / len(long)
        if (best is None or score < best[0] - 1e-9
                or (abs(score - best[0]) < 1e-9 and abs(pos - width / 2) < abs(best[1] - width / 2))):
            best = (score, pos)
    return best[1] if best and best[0] <= threshold else None


def pdf_to_text(pdf: Path, columns: str = "auto", threshold: float = 0.06) -> str:
    """Whole PDF as text, page by page, with ``<<<PAGE n>>>`` markers (``nL``/``nR`` for split columns).

    columns: "auto" detects a two-column layout per page, "1" never splits, "2" always splits at the best gutter.
    """
    out = []
    for p in range(1, page_count(pdf) + 1):
        lines = plain_text(pdf, first=p, last=p).replace("\f", "").split("\n")
        pos = None
        if columns != "1":
            pos = find_gutter(lines, threshold=1.0 if columns == "2" else threshold)
        if pos:
            out.append(f"\n<<<PAGE {p}L>>>\n" + "\n".join(line[:pos].strip() for line in lines))
            out.append(f"\n<<<PAGE {p}R>>>\n" + "\n".join(line[pos:].strip() for line in lines))
        else:
            out.append(f"\n<<<PAGE {p}>>>\n" + "\n".join(line.strip() for line in lines))
    return "\n".join(out)
