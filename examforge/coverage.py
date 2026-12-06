"""How well the bank covers a target: per node, the quota vs. the questions available.

Writes data/targets/<target>/coverage.md (for people) and gaps.json (for the scouts).
"""
from __future__ import annotations

from datetime import datetime, timezone

from . import paths
from .bank import Bank
from .io import write_json
from .select import usable
from .target import Target


def node_stats(target: Target, bank: Bank) -> dict[str, dict]:
    stats = {nid: {"quota": target.quotas[nid], "available": 0, "tagged": 0, "sources": set()} for nid in target.nodes}
    for q in bank.questions.values():
        if q.status != "ok" or q.excluded:
            continue
        seen = set()
        for n in q.nodes:
            for a in target.ancestors(n):
                if a not in seen:
                    stats[a]["tagged"] += 1
                    seen.add(a)
        if usable(q, target):
            for a in target.ancestors(q.primary):
                stats[a]["available"] += 1
                stats[a]["sources"].add(q.source)
    return stats


def is_gap(s: dict) -> bool:
    return s["available"] < max(2 * s["quota"], 1)


def gaps(target: Target, stats: dict[str, dict]) -> list[dict]:
    out = []
    for node in target.leaves():
        if target.part_of(node.id) is None:
            continue
        s = stats[node.id]
        if is_gap(s):
            path = [target.nodes[a].title for a in reversed(target.ancestors(node.id))]
            out.append({
                "node": node.id,
                "path": path,
                "keywords": node.keywords,
                "references": node.references,
                "quota": s["quota"],
                "available": s["available"],
            })
    out.sort(key=lambda g: (g["available"] - 2 * g["quota"], g["node"]))
    return out


def write_coverage(target: Target, bank: Bank) -> tuple[str, list[dict]]:
    stats = node_stats(target, bank)
    gap_list = gaps(target, stats)
    st = bank.stats()
    lines = [
        f"# Coverage – {target.title}", "",
        f"Bank: {st['questions']} questions from {st['sources']} sources ({st['ok']} with status ok), "
        f"{st['groups']} groups, {st['stimuli']} stimuli.", "",
        "*available* = usable questions whose primary node is in the subtree; *tagged* also counts secondary tags. "
        "A leaf is a **gap** when available < 2 × quota (or 0).", "",
        "| Node | Title | Quota | Available | Tagged | Sources | |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    for node in target.nodes.values():
        if target.part_of(node.id) is None:
            continue
        s = stats[node.id]
        flag = "**gap**" if node.is_leaf and is_gap(s) else ""
        lines.append(f"| {'&nbsp;' * 2 * node.depth}`{node.id}` | {node.title} | {s['quota']} | {s['available']} | "
                     f"{s['tagged']} | {len(s['sources'])} | {flag} |")
    if bank.warnings:
        lines += ["", "## Warnings", ""] + [f"- {w}" for w in bank.warnings]
    text = "\n".join(lines) + "\n"
    tdir = paths.target_dir(target.id)
    (tdir / "coverage.md").write_text(text, encoding="utf-8")
    write_json(tdir / "gaps.json", {
        "target": target.id,
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "gaps": gap_list,
    })
    return text, gap_list
