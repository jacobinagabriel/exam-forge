"""Command line: `examforge --help`."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from importlib import resources
from string import Template

from . import paths
from .bank import check_source_data, load_bank, load_source_meta, load_tags, source_slugs
from .io import DataError, read_json, validate, write_json, write_yaml
from .registry import STATUSES, Registry
from .target import load_target


def out(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=1))


# ---------------------------------------------------------------- target

def cmd_target_check(a) -> int:
    t = load_target(a.target)
    print(f"{t.id}: {t.title} — {t.total} questions")
    for si, section in enumerate(t.sections):
        parts = ", ".join(f"{p.node}={p.count}" for p in t.parts if p.section == si)
        print(f"  section {section['title']!r}: {parts}")
    print("\n".join(t.tree_lines()))
    return 0


# ---------------------------------------------------------------- sources

def cmd_source_new(a) -> int:
    d = paths.source_dir(a.slug)
    if (d / "source.yaml").exists():
        raise DataError(f"{d} already exists")
    meta = {
        "slug": a.slug, "kind": a.kind, "title": a.title, "board": a.board, "organization": a.organization,
        "year": a.year, "role": a.role, "language": a.language, "registry_key": None, "urls": a.url or [],
        "files": [], "notes": "",
    }
    if a.kind != "authored" and (a.url or all([a.board, a.organization, a.year, a.role])):
        with Registry.editing() as reg:
            entry, created = reg.add(a.url or [], status="candidate", slug=a.slug, title=a.title, kind=a.kind,
                                     board=a.board, organization=a.organization, year=a.year, role=a.role)
            if not created and entry["status"] in ("discarded", "blocked"):
                raise DataError(f"registry: {entry['key']} is {entry['status']}: {entry['reason']}")
            if not created and entry.get("slug") and entry["slug"] != a.slug:
                raise DataError(f"registry: {entry['key']} is already source {entry['slug']!r}")
            entry["slug"] = a.slug
            meta["registry_key"] = entry["key"]
    validate(meta, "source", "source.yaml")
    (d / "raw").mkdir(parents=True, exist_ok=True)
    write_yaml(d / "source.yaml", meta)
    if a.kind == "authored":  # written by hand, no extractor
        write_json(d / "questions.json", {"source": a.slug, "stimuli": [], "groups": [], "questions": []})
    else:
        tmpl = resources.files("examforge.templates").joinpath("extract_source.py.tmpl").read_text(encoding="utf-8")
        (d / f"extract_{a.slug}.py").write_text(Template(tmpl).safe_substitute(slug=a.slug), encoding="utf-8")
    print(f"created {d}" + (f" (registry {meta['registry_key']})" if meta["registry_key"] else ""))
    return 0


def _registry_update(slug: str, status: str, reason: str | None = None) -> None:
    meta = load_source_meta(slug)
    if not meta.get("registry_key"):
        return
    with Registry.editing() as reg:
        entry = reg.get(meta["registry_key"])
        if entry and entry["status"] != status:
            reg.set_status(entry["key"], status, reason=reason, slug=slug)


def cmd_source_fetch(a) -> int:
    from .extract.fetch import FetchError, fetch

    d = paths.source_dir(a.slug)
    load_source_meta(a.slug)
    try:
        entry = fetch(d, a.url, name=a.name, role=a.role, expect=None if a.any else "pdf")
    except FetchError as e:
        print(f"fetch failed: {e}", file=sys.stderr)
        return 1
    print(f"saved {entry['path']} sha256={entry['sha256'][:12]}")
    _registry_update(a.slug, "fetched")
    return 0


def run_extractor(slug: str) -> int:
    d = paths.source_dir(slug)
    script = d / f"extract_{slug}.py"
    if not script.exists():
        raise DataError(f"missing {script}")
    res = subprocess.run([sys.executable, "-I", str(script), str(d)])
    return res.returncode


def cmd_source_run(a) -> int:
    slugs = source_slugs() if a.all else [a.slug]
    failed = []
    for slug in slugs:
        if not (paths.source_dir(slug) / f"extract_{slug}.py").exists():
            continue  # e.g. authored sources keep questions.json by hand
        if run_extractor(slug) != 0 or source_problems(slug):
            failed.append(slug)
        else:
            _registry_update(slug, "extracted")
    if failed:
        print(f"failed: {failed}", file=sys.stderr)
    return 1 if failed else 0


def source_problems(slug: str) -> list[str]:
    path = paths.source_dir(slug) / "questions.json"
    if not path.exists():
        return [f"{slug}: no questions.json"]
    data = read_json(path)
    try:
        validate(data, "questions", str(path))
    except DataError as e:
        return str(e).splitlines()
    return [f"{slug}: {e}" for e in check_source_data(data)]


def cmd_source_check(a) -> int:
    slugs = source_slugs() if a.all else [a.slug]
    bad = 0
    for slug in slugs:
        load_source_meta(slug)
        problems = source_problems(slug)
        if problems:
            bad += 1
            print("\n".join(problems))
            continue
        data = read_json(paths.source_dir(slug) / "questions.json")
        qs = data["questions"]
        status: dict[str, int] = {}
        nchoices: dict[int, int] = {}
        for q in qs:
            status[q["status"]] = status.get(q["status"], 0) + 1
            nchoices[len(q["choices"])] = nchoices.get(len(q["choices"]), 0) + 1
        nums = sorted(q["number"] for q in qs if q.get("number"))
        missing = sorted(set(range(1, nums[-1] + 1)) - set(nums)) if nums else []
        short = [q["id"] for q in qs if any(len(c) < 1 for c in q["choices"].values())]
        print(f"{slug}: {len(qs)} questions {status}; choices {nchoices}; "
              f"{len(data.get('stimuli', []))} stimuli; {len(data.get('groups', []))} groups"
              + (f"; missing numbers {missing}" if missing else "") + (f"; empty choices {short}" if short else ""))
    return 1 if bad else 0


# ---------------------------------------------------------------- registry

def cmd_registry_check(a) -> int:
    entry = Registry.load().lookup(a.query)
    if entry is None:
        out({"known": False, "query": a.query})
        return 0
    out({"known": True, **{k: entry.get(k) for k in ("key", "status", "reason", "slug", "title", "urls")}})
    return 0


def cmd_registry_add(a) -> int:
    with Registry.editing() as reg:
        entry, created = reg.add(a.url, status=a.status, reason=a.reason, seen_by=a.by, nodes=a.node or [],
                                 title=a.title, kind=a.kind, board=a.board, organization=a.organization, year=a.year,
                                 role=a.role, access=a.access)
    print(f"{'added' if created else 'already known'}: {entry['key']} [{entry['status']}]")
    return 0


def cmd_registry_discard(a) -> int:
    with Registry.editing() as reg:
        entry = reg.discard(a.key, a.reason, blocked=a.blocked, by=a.by)
    print(f"{entry['key']} → {entry['status']}: {entry['reason']}")
    return 0


def cmd_registry_set_status(a) -> int:
    with Registry.editing() as reg:
        entry = reg.set_status(a.key, a.status, reason=a.reason, slug=a.slug, by=a.by)
    print(f"{entry['key']} → {entry['status']}")
    return 0


def cmd_registry_list(a) -> int:
    entries = Registry.load().list(a.status)
    if a.json:
        out(entries)
        return 0
    for e in entries:
        label = e.get("title") or (e["urls"][0] if e["urls"] else "")
        reason = f" — {e['reason']}" if e.get("reason") else ""
        print(f"{e['status']:<10} {e['key']}  {label}{reason}")
    print(f"{len(entries)} entries")
    return 0


# ---------------------------------------------------------------- tags

def cmd_tags_check(a) -> int:
    t = load_target(a.target)
    bank = load_bank(t)
    tags = load_tags(t.id)
    problems = list(bank.warnings)
    for slug in bank.sources:
        qs = [q for q in bank.questions.values() if q.source == slug and q.status == "ok"]
        untagged = [q.local_id for q in qs if not q.nodes and not q.excluded]
        if slug not in tags:
            problems.append(f"{slug}: no tags/{slug}.json for {t.id}")
        elif untagged:
            problems.append(f"{slug}: {len(untagged)} untagged questions: {untagged[:10]}")
    print("\n".join(problems) or "tags OK")
    return 1 if problems else 0


# ---------------------------------------------------------------- coverage and build

def cmd_coverage(a) -> int:
    from .coverage import write_coverage

    t = load_target(a.target)
    text, gaps = write_coverage(t, load_bank(t))
    print(text if a.verbose else f"{len(gaps)} gaps → {paths.target_dir(t.id) / 'coverage.md'}, gaps.json")
    return 0


def cmd_build(a) -> int:
    from .render.md import render_md
    from .render.pdf import render_pdf
    from .select import load_exam_spec, select

    t = load_target(a.target)
    spec = load_exam_spec(t.id, a.exam)
    seed = a.seed if a.seed is not None else spec.get("seed", 0)
    pins = (spec.get("pins") or []) + (a.pin or [])
    bank = load_bank(t)
    sel = select(t, bank, exam=a.exam, seed=seed, pins=pins,
                 allow_repeats=a.allow_repeats or spec.get("allow_repeats", False), order=spec.get("order", "tree"))
    for w in sel.warnings:
        print(f"warning: {w}", file=sys.stderr)
    for nid, (quota, got) in sel.unmet.items():
        print(f"unmet: {nid} {got}/{quota}", file=sys.stderr)
    if sel.unmet and a.strict:
        return 1
    d = paths.exam_dir(t.id, a.exam)
    d.mkdir(parents=True, exist_ok=True)
    write_json(d / "selection.json", sel.to_json(t))
    written = [d / "selection.json"]
    formats = a.format.split(",")
    if "pdf" in formats:
        written.append(render_pdf(d / "exam.pdf", t, bank, sel.questions, spec))
    if "md" in formats:
        written += render_md(d, t, bank, sel.questions, spec)
    print(f"{len(sel.questions)}/{t.total} questions → " + ", ".join(str(p) for p in written))
    return 0


# ---------------------------------------------------------------- scouting

def cmd_scout_plan(a) -> int:
    from .scout import plan

    t = load_target(a.target)
    run, tasks = plan(t, load_bank(t), run=a.run, max_tasks=a.max_tasks)
    for task in tasks:
        print(f"{task['id']}  {task['strategy']:<24} {task['brief'][:90]}")
    print(f"run {run}: {len(tasks)} tasks → {paths.target_dir(t.id) / 'scout' / run / 'tasks.json'}")
    return 0


def cmd_scout_merge(a) -> int:
    from .scout import merge

    t = load_target(a.target)
    r = merge(t, a.run)
    for line in r["invalid_reports"] + r["warnings"]:
        print(f"warning: {line}", file=sys.stderr)
    print(f"run {a.run}: {len(r['new'])} new ({len(r['candidates'])} open candidates), "
          f"{len(r['rejected'])} newly rejected, {len(r['known'])} already known")
    for e in r["candidates"]:
        print(f"  {e['key']}  {e.get('title') or e['urls'][0]}")
    return 1 if r["invalid_reports"] else 0


# ---------------------------------------------------------------- parser

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="examforge", description=__doc__)
    p.add_argument("--data", help="data directory (default: $EXAMFORGE_DATA or ./data)")
    sub = p.add_subparsers(dest="cmd", required=True)

    tg = sub.add_parser("target", help="exam targets").add_subparsers(dest="sub", required=True)
    c = tg.add_parser("check", help="validate a target and print the resolved quotas")
    c.add_argument("target")
    c.set_defaults(func=cmd_target_check)

    src = sub.add_parser("source", help="sources (past exams, question banks)").add_subparsers(dest="sub", required=True)
    c = src.add_parser("new", help="create data/sources/<slug> with source.yaml and an extractor skeleton")
    c.add_argument("slug")
    c.add_argument("--kind", choices=["past_exam", "question_bank", "authored"], default="past_exam")
    c.add_argument("--title")
    c.add_argument("--board")
    c.add_argument("--organization")
    c.add_argument("--year", type=int)
    c.add_argument("--role")
    c.add_argument("--language")
    c.add_argument("--url", action="append", help="page or file URL (repeatable)")
    c.set_defaults(func=cmd_source_new)
    c = src.add_parser("fetch", help="download a file into the source's raw/ folder")
    c.add_argument("slug")
    c.add_argument("url")
    c.add_argument("--name", help="file name inside raw/")
    c.add_argument("--role", help="e.g. questions, answer_key")
    c.add_argument("--any", action="store_true", help="accept any file type (default: must be a PDF)")
    c.set_defaults(func=cmd_source_fetch)
    for name, func, helptext in (("run", cmd_source_run, "run the source's extractor and validate the output"),
                                 ("check", cmd_source_check, "validate questions.json and print a summary")):
        c = src.add_parser(name, help=helptext)
        g = c.add_mutually_exclusive_group(required=True)
        g.add_argument("slug", nargs="?")
        g.add_argument("--all", action="store_true")
        c.set_defaults(func=func)

    rg = sub.add_parser("registry", help="every source ever proposed").add_subparsers(dest="sub", required=True)
    c = rg.add_parser("check", help="is this URL / fingerprint / key already known?")
    c.add_argument("query")
    c.set_defaults(func=cmd_registry_check)
    c = rg.add_parser("add", help="register a source (no-op if already known)")
    c.add_argument("--url", action="append", default=[], required=True)
    c.add_argument("--status", choices=STATUSES, default="candidate")
    c.add_argument("--reason")
    for f in ("title", "kind", "board", "organization", "role", "access", "by"):
        c.add_argument(f"--{f}")
    c.add_argument("--year", type=int)
    c.add_argument("--node", action="append")
    c.set_defaults(func=cmd_registry_add)
    c = rg.add_parser("discard", help="mark a source discarded (or blocked) with a reason")
    c.add_argument("key", help="key, URL or fingerprint")
    c.add_argument("--reason", required=True)
    c.add_argument("--blocked", action="store_true", help="unreachable (captcha, login, 403) rather than unwanted")
    c.add_argument("--by")
    c.set_defaults(func=cmd_registry_discard)
    c = rg.add_parser("set-status")
    c.add_argument("key")
    c.add_argument("status", choices=STATUSES)
    c.add_argument("--reason")
    c.add_argument("--slug")
    c.add_argument("--by")
    c.set_defaults(func=cmd_registry_set_status)
    c = rg.add_parser("list")
    c.add_argument("--status", choices=STATUSES)
    c.add_argument("--json", action="store_true")
    c.set_defaults(func=cmd_registry_list)

    tags = sub.add_parser("tags", help="per-target classification").add_subparsers(dest="sub", required=True)
    c = tags.add_parser("check", help="report unknown nodes and untagged questions")
    c.add_argument("target")
    c.set_defaults(func=cmd_tags_check)

    sc = sub.add_parser("scout", help="plan and merge web searches for new sources").add_subparsers(dest="sub",
                                                                                                    required=True)
    c = sc.add_parser("plan", help="write scout/<run>/tasks.json for parallel source-scout agents")
    c.add_argument("target")
    c.add_argument("--run", help="run id (default: timestamp)")
    c.add_argument("--max-tasks", type=int, default=12)
    c.set_defaults(func=cmd_scout_plan)
    c = sc.add_parser("merge", help="validate the run's reports and register their sources")
    c.add_argument("target")
    c.add_argument("run")
    c.set_defaults(func=cmd_scout_merge)

    c = sub.add_parser("coverage", help="write coverage.md and gaps.json for a target")
    c.add_argument("target")
    c.add_argument("-v", "--verbose", action="store_true", help="print the table")
    c.set_defaults(func=cmd_coverage)

    c = sub.add_parser("build", help="select questions and render an exam")
    c.add_argument("target")
    c.add_argument("--exam", default="default", help="exam name; settings come from exams/<name>/exam.yaml")
    c.add_argument("--seed", type=int)
    c.add_argument("--pin", action="append", help="question id to include (repeatable)")
    c.add_argument("--format", default="pdf,md")
    c.add_argument("--allow-repeats", action="store_true", help="reuse questions from the target's other exams")
    c.add_argument("--strict", action="store_true", help="fail when a quota can't be met")
    c.set_defaults(func=cmd_build)
    return p


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    if a.data:
        paths.set_data_dir(a.data)
    try:
        return a.func(a) or 0
    except DataError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
