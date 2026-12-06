"""The question bank: every source's questions.json, plus per-target tags.

Global ids are ``<source-slug>:<local id>`` for questions, stimuli and groups.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import paths
from .io import DataError, read_json, read_yaml, validate
from .target import Target


def gid(source: str, local: str | None) -> str | None:
    return f"{source}:{local}" if local else None


@dataclass
class Stimulus:
    id: str
    source: str
    title: str | None
    body: str
    attribution: str | None = None


@dataclass
class Question:
    id: str
    source: str
    local_id: str
    number: int | None
    stem: str
    choices: dict[str, str]
    answer: str | None
    status: str
    stimulus: str | None = None
    group: str | None = None
    explanation: str | None = None
    assets: list[str] = field(default_factory=list)
    notes: str = ""
    meta: dict = field(default_factory=dict)  # the source's source.yaml
    nodes: list[str] = field(default_factory=list)  # tags for the loaded target; nodes[0] is primary
    excluded: bool = False

    @property
    def primary(self) -> str | None:
        return self.nodes[0] if self.nodes else None

    @property
    def board(self) -> str | None:
        return self.meta.get("board")


@dataclass
class Group:
    id: str
    source: str
    questions: list[str]  # global ids, in source order
    stimulus: str | None
    atomic: bool = True
    keep_order: bool = True
    note: str = ""


def check_source_data(data: dict) -> list[str]:
    """Referential checks on one questions.json (schema already validated). Returns error messages."""
    errors = []
    qids = [q["id"] for q in data["questions"]]
    seen = set()
    for qid in qids:
        if qid in seen:
            errors.append(f"duplicate question id {qid!r}")
        seen.add(qid)
    stimuli = {s["id"] for s in data.get("stimuli", [])}
    if len(stimuli) != len(data.get("stimuli", [])):
        errors.append("duplicate stimulus id")
    groups = {}
    for g in data.get("groups", []):
        if g["id"] in groups:
            errors.append(f"duplicate group id {g['id']!r}")
        groups[g["id"]] = g
        for m in g["questions"]:
            if m not in seen:
                errors.append(f"group {g['id']!r}: unknown question {m!r}")
        if g.get("stimulus") and g["stimulus"] not in stimuli:
            errors.append(f"group {g['id']!r}: unknown stimulus {g['stimulus']!r}")
    member_of: dict[str, str] = {}
    for g in groups.values():
        for m in g["questions"]:
            if m in member_of:
                errors.append(f"question {m!r} is in groups {member_of[m]!r} and {g['id']!r}")
            member_of[m] = g["id"]
    for q in data["questions"]:
        where = f"question {q['id']!r}"
        if q.get("stimulus") and q["stimulus"] not in stimuli:
            errors.append(f"{where}: unknown stimulus {q['stimulus']!r}")
        if q.get("group"):
            if q["group"] not in groups:
                errors.append(f"{where}: unknown group {q['group']!r}")
            elif member_of.get(q["id"]) != q["group"]:
                errors.append(f"{where}: says group {q['group']!r} but is not listed in it")
        if q["answer"] is not None and q["answer"] not in q["choices"]:
            errors.append(f"{where}: answer {q['answer']!r} is not one of the choices")
        if q["status"] == "ok" and q["answer"] is None:
            errors.append(f"{where}: status ok needs an answer")
        if q["status"] == "ok" and not q["stem"].strip() or q["status"] == "ok" and not all(
                c.strip() for c in q["choices"].values()):
            errors.append(f"{where}: status ok needs a stem and non-empty choices")
    return errors


def load_source_meta(slug: str) -> dict:
    path = paths.source_dir(slug) / "source.yaml"
    if not path.exists():
        raise DataError(f"{slug}: missing {path}")
    meta = read_yaml(path) or {}
    validate(meta, "source", str(path))
    if meta["slug"] != slug:
        raise DataError(f"{path}: slug {meta['slug']!r} does not match folder {slug!r}")
    return meta


def load_source_questions(slug: str) -> dict:
    path = paths.source_dir(slug) / "questions.json"
    if not path.exists():
        raise DataError(f"{slug}: no questions.json yet (run `examforge source run {slug}`)")
    data = read_json(path)
    validate(data, "questions", str(path))
    if data["source"] != slug:
        raise DataError(f"{path}: source {data['source']!r} does not match folder {slug!r}")
    errors = check_source_data(data)
    if errors:
        raise DataError("\n".join(f"{path}: {e}" for e in errors))
    return data


def source_slugs() -> list[str]:
    root = paths.sources_dir()
    if not root.exists():
        return []
    return sorted(p.name for p in root.iterdir() if p.is_dir() and (p / "source.yaml").exists())


class Bank:
    def __init__(self) -> None:
        self.questions: dict[str, Question] = {}
        self.groups: dict[str, Group] = {}
        self.stimuli: dict[str, Stimulus] = {}
        self.sources: dict[str, dict] = {}
        self.warnings: list[str] = []

    def add_source(self, slug: str, meta: dict, data: dict) -> None:
        self.sources[slug] = meta
        for s in data.get("stimuli", []):
            g = gid(slug, s["id"])
            self.stimuli[g] = Stimulus(g, slug, s.get("title"), s["body"], s.get("attribution"))
        group_of = {}
        for grp in data.get("groups", []):
            g = gid(slug, grp["id"])
            self.groups[g] = Group(
                id=g,
                source=slug,
                questions=[gid(slug, m) for m in grp["questions"]],
                stimulus=gid(slug, grp.get("stimulus")),
                atomic=grp.get("atomic", True),
                keep_order=grp.get("keep_order", True),
                note=grp.get("note", ""),
            )
            for m in grp["questions"]:
                group_of[m] = g
        for q in data["questions"]:
            g = gid(slug, q["id"])
            group = group_of.get(q["id"])
            stimulus = gid(slug, q.get("stimulus")) or (self.groups[group].stimulus if group else None)
            self.questions[g] = Question(
                id=g,
                source=slug,
                local_id=q["id"],
                number=q.get("number"),
                stem=q["stem"],
                choices=q["choices"],
                answer=q["answer"],
                status=q["status"],
                stimulus=stimulus,
                group=group,
                explanation=q.get("explanation"),
                assets=q.get("assets", []),
                notes=q.get("notes", ""),
                meta=meta,
            )

    def apply_tags(self, target: Target) -> None:
        """Load data/targets/<target>/tags/*.json onto the questions."""
        for q in self.questions.values():
            q.nodes, q.excluded = [], False
        for slug, tags in load_tags(target.id).items():
            if slug not in self.sources:
                self.warnings.append(f"tags/{slug}.json: source not in the bank")
                continue
            for local, tag in tags.items():
                q = self.questions.get(gid(slug, local))
                if q is None:
                    self.warnings.append(f"tags/{slug}.json: unknown question {local!r}")
                    continue
                unknown = [n for n in tag["nodes"] if n not in target.nodes]
                if unknown:
                    self.warnings.append(f"tags/{slug}.json: {local}: unknown nodes {unknown}")
                q.nodes = [n for n in tag["nodes"] if n in target.nodes]
                q.excluded = tag.get("exclude", False)

    def stats(self) -> dict[str, int]:
        return {
            "sources": len(self.sources),
            "questions": len(self.questions),
            "ok": sum(q.status == "ok" for q in self.questions.values()),
            "groups": len(self.groups),
            "stimuli": len(self.stimuli),
        }


def load_tags(target_id: str) -> dict[str, dict]:
    tag_dir = paths.target_dir(target_id) / "tags"
    out = {}
    if not tag_dir.exists():
        return out
    for path in sorted(tag_dir.glob("*.json")):
        data = read_json(path)
        validate(data, "tags", str(path))
        out[path.stem] = data
    return out


def load_bank(target: Target | None = None, sources: list[str] | None = None, strict: bool = False) -> Bank:
    """Load every source that has a questions.json. Broken sources are skipped with a warning unless strict."""
    bank = Bank()
    for slug in sources or source_slugs():
        try:
            meta = load_source_meta(slug)
            if not (paths.source_dir(slug) / "questions.json").exists():
                bank.warnings.append(f"{slug}: no questions.json yet")
                continue
            bank.add_source(slug, meta, load_source_questions(slug))
        except DataError as e:
            if strict:
                raise
            bank.warnings.append(str(e))
    if target is not None:
        bank.apply_tags(target)
    return bank
