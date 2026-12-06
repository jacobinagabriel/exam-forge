"""Plan web searches for new sources and merge what the scouts report back into the registry.

`plan` turns a target (+ its gaps + the registry) into independent tasks that agents can run in parallel.
Each agent writes one report (scout_report.schema.json); `merge` validates the reports and registers every
candidate and every rejected source, so nothing is proposed twice.
"""
from __future__ import annotations

from datetime import datetime

from . import paths
from .coverage import gaps as find_gaps, node_stats
from .bank import Bank
from .io import DataError, read_json, validate, write_json
from .registry import Registry
from .target import Target


def run_id() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def scout_dir(target_id: str, run: str):
    return paths.target_dir(target_id) / "scout" / run


def plan(target: Target, bank: Bank, run: str | None = None, max_tasks: int = 12) -> tuple[str, list[dict]]:
    run = run or run_id()
    d = scout_dir(target.id, run)
    reg = Registry.load()
    write_json(d / "known.json", reg.snapshot())
    s = target.search
    roles = s.get("role_aliases") or [target.title]
    boards = s.get("boards") or []
    common = {
        "target": target.id,
        "target_title": target.title,
        "role_aliases": roles,
        "region": s.get("region"),
        "language": s.get("language") or target.data.get("language"),
        "notes": s.get("notes", ""),
        "known_sources": str(d / "known.json"),
    }
    gap_list = find_gaps(target, node_stats(target, bank))
    tasks: list[dict] = []

    def add(strategy: str, brief: str, **extra) -> None:
        n = len(tasks) + 1
        tasks.append({"id": f"{run}-{n:02d}", "run": run, "strategy": strategy, "brief": brief,
                      "report": str(d / f"report-{n:02d}.json"), **common, **extra})

    for board in boards:
        add("same_role_board", f"Past exams by the board {board} for this role (or the closest roles), any year, "
            "with answer keys.", boards=[board])
    add("same_role_other_boards", "Past exams for this role from boards not listed, preferably in the same region.",
        exclude_boards=boards)
    for org in s.get("organizations") or []:
        add("same_organization", f"Earlier exams by {org} (any board) for this or related roles.", organizations=[org])
    by_part: dict[str, list[dict]] = {}
    for g in gap_list:
        part = target.part_of(g["node"])
        by_part.setdefault(part.node, []).append(g)
    for part_node, part_gaps in by_part.items():
        add("content_gaps", f"Exams or open question banks with questions on these topics of "
            f"{target.nodes[part_node].title!r}; any role whose syllabus includes them.",
            focus_nodes=part_gaps[:15])
    tasks = tasks[:max_tasks]
    write_json(d / "tasks.json", {"run": run, "target": target.id, "tasks": tasks})
    return run, tasks


def merge(target: Target, run: str) -> dict:
    d = scout_dir(target.id, run)
    if not d.exists():
        raise DataError(f"no scout run {run!r} for {target.id}")
    with Registry.editing() as reg:
        result = {"run": run, "new": [], "known": [], "rejected": [], "invalid_reports": [], "warnings": []}
        for path in sorted(d.glob("report-*.json")):
            try:
                report = read_json(path)
                validate(report, "scout_report", str(path))
            except (DataError, ValueError) as e:
                result["invalid_reports"].append(f"{path.name}: {e}")
                continue
            by = f"{run}/{report['task']}"
            for c in report["candidates"]:
                bad = [n for n in c.get("nodes", []) if n not in target.nodes]
                if bad:
                    result["warnings"].append(f"{path.name}: unknown nodes {bad}")
                entry, created = reg.add(
                    c["urls"], status="candidate", seen_by=by, nodes=[n for n in c.get("nodes", []) if n in target.nodes],
                    title=c.get("title"), kind=c.get("kind"), board=c.get("board"), organization=c.get("organization"),
                    year=c.get("year"), role=c.get("role"), access=c.get("access"), has_answer_key=c.get("has_answer_key"))
                (result["new"] if created else result["known"]).append(entry["key"])
                if created and c.get("access") in ("login", "captcha", "paywall"):
                    reg.set_status(entry["key"], "blocked", reason=f"access: {c['access']}", by=by)
            for r in report["rejected"]:
                entry, created = reg.add(
                    r["urls"], status=r.get("status", "discarded"), reason=r["reason"], seen_by=by, title=r.get("title"),
                    board=r.get("board"), organization=r.get("organization"), year=r.get("year"), role=r.get("role"))
                (result["rejected"] if created else result["known"]).append(entry["key"])
    for k in ("new", "known", "rejected"):
        result[k] = sorted(set(result[k]))
    result["candidates"] = [reg.get(k) for k in result["new"] if reg.get(k)["status"] == "candidate"]
    write_json(d / "candidates.json", result)
    return result
