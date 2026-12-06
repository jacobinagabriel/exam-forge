"""Pick questions for one exam so that every node of the target gets its quota.

A *unit* is what the selector picks at once: a single question, or every usable member of an atomic group.
Each selected question counts toward its primary node and all of that node's ancestors.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from . import paths
from .bank import Bank, Question
from .io import DataError, read_json, read_yaml
from .target import Target


@dataclass
class Unit:
    key: str
    questions: list[Question]
    stimulus: str | None = None

    @property
    def size(self) -> int:
        return len(self.questions)


@dataclass
class Selection:
    target: str
    exam: str | None
    seed: int
    questions: list[Question]
    counts: dict[str, int]
    quotas: dict[str, int]
    unmet: dict[str, tuple[int, int]] = field(default_factory=dict)  # node -> (quota, selected)
    warnings: list[str] = field(default_factory=list)

    def to_json(self, target: Target) -> dict:
        items = []
        for n, q in enumerate(self.questions, 1):
            part = target.part_of(q.primary) if q.primary else None
            items.append({
                "n": n,
                "id": q.id,
                "node": q.primary,
                "section": target.sections[part.section]["title"] if part else None,
                "part": part.node if part else None,
                "answer": q.answer,
            })
        return {
            "target": self.target,
            "exam": self.exam,
            "seed": self.seed,
            "items": items,
            "unmet": {k: {"quota": v[0], "selected": v[1]} for k, v in self.unmet.items()},
            "warnings": self.warnings,
        }


def load_exam_spec(target_id: str, exam: str) -> dict:
    path = paths.exam_dir(target_id, exam) / "exam.yaml"
    return (read_yaml(path) or {}) if path.exists() else {}


def used_in_other_exams(target_id: str, exam: str | None) -> set[str]:
    root = paths.target_dir(target_id) / "exams"
    used: set[str] = set()
    if not root.exists():
        return used
    for sel in root.glob("*/selection.json"):
        if sel.parent.name != exam:
            used |= {item["id"] for item in read_json(sel)["items"]}
    return used


def usable(q: Question, target: Target) -> bool:
    return (q.status == "ok" and q.answer is not None and not q.excluded
            and q.primary is not None and target.part_of(q.primary) is not None)


def build_units(bank: Bank, target: Target, skip: set[str], warnings: list[str]) -> dict[str, Unit]:
    units: dict[str, Unit] = {}
    in_atomic: set[str] = set()
    for g in bank.groups.values():
        if not g.atomic:
            continue
        in_atomic |= set(g.questions)
        members = [bank.questions[m] for m in g.questions]
        if any(m.id in skip for m in members):
            continue  # a group that was already shown is not split
        ok = [m for m in members if usable(m, target)]
        if not ok:
            continue
        if len(ok) < len(members) and any(m.status == "ok" and not m.excluded and m.primary is None for m in members):
            warnings.append(f"group {g.id}: untagged members are left out: "
                            f"{[m.id for m in members if m.primary is None]}")
        units[g.id] = Unit(g.id, ok, g.stimulus)
    for q in bank.questions.values():
        if q.id in in_atomic or q.id in skip or not usable(q, target):
            continue
        units[q.id] = Unit(q.id, [q], q.stimulus)
    return units


def select(target: Target, bank: Bank, *, exam: str | None = None, seed: int = 0, pins: list[str] = (),
           allow_repeats: bool = False, order: str = "tree") -> Selection:
    warnings: list[str] = list(bank.warnings)
    quotas = target.quotas
    skip = set() if allow_repeats else used_in_other_exams(target.id, exam)
    units = build_units(bank, target, skip, warnings)
    unit_of = {q.id: u for u in units.values() for q in u.questions}

    boards = [b.lower() for b in target.search.get("boards", [])]

    def board_rank(u: Unit) -> int:
        b = (u.questions[0].board or "").lower()
        return boards.index(b) if b in boards else len(boards)

    rng = random.Random(seed)
    tiebreak = {k: rng.random() for k in sorted(units)}

    counts = {nid: 0 for nid in target.nodes}
    chosen: list[Unit] = []
    taken: set[str] = set()

    def contributions(u: Unit) -> dict[str, int]:
        c: dict[str, int] = {}
        for q in u.questions:
            if q.primary not in target.nodes:
                continue
            for nid in target.ancestors(q.primary):
                if target.part_of(nid):
                    c[nid] = c.get(nid, 0) + 1
        return c

    shown: set[str] = set()

    def take(u: Unit) -> None:
        chosen.append(u)
        taken.add(u.key)
        if u.stimulus:
            shown.add(u.stimulus)
        for nid, k in contributions(u).items():
            counts[nid] += k

    # 1. pins
    for pin in pins:
        u = unit_of.get(pin)
        if u is None:
            q = bank.questions.get(pin)
            if q is None:
                raise DataError(f"pinned question {pin!r} is not in the bank")
            if q.group and bank.groups[q.group].atomic:
                u = Unit(q.group, [bank.questions[m] for m in bank.groups[q.group].questions],
                         bank.groups[q.group].stimulus)
            else:
                u = Unit(q.id, [q], q.stimulus)
            warnings.append(f"pinned {pin} is not normally selectable (untagged, excluded, annulled or reused)")
        if u.key not in taken:
            take(u)

    def overflow(u: Unit) -> int | None:
        """How far the unit would push nodes past their quota; None if it would overflow a part."""
        total = 0
        for nid, k in contributions(u).items():
            over = counts[nid] + k - quotas[nid]
            if over > 0:
                if target.part_of(nid).node == nid:
                    return None
                total += over
        return total

    def best_for(node_id: str) -> Unit | None:
        subtree = {n.id for n in target.nodes[node_id].walk()}
        best, best_key = None, None
        for u in units.values():
            if u.key in taken or not any(q.primary in subtree for q in u.questions):
                continue
            o = overflow(u)
            if o is None:
                continue
            # prefer texts already in the exam, so reading questions cluster on few texts
            new_text = 1 if u.stimulus and u.stimulus not in shown else 0
            key = (o, new_text, board_rank(u), tiebreak[u.key])
            if best_key is None or key < best_key:
                best, best_key = u, key
        return best

    # 2. round-robin over leaves with a deficit
    leaves = [n.id for n in target.leaves() if target.part_of(n.id)]
    progress = True
    while progress:
        progress = False
        for leaf in leaves:
            if counts[leaf] < quotas[leaf]:
                u = best_for(leaf)
                if u:
                    take(u)
                    progress = True

    # 3. remaining deficits on inner nodes, deepest first
    inner = sorted((n for n in target.nodes.values() if n.children and target.part_of(n.id)),
                   key=lambda n: -n.depth)
    for node in inner:
        while counts[node.id] < quotas[node.id]:
            u = best_for(node.id)
            if u is None:
                break
            take(u)

    unmet = {nid: (quotas[nid], counts[nid]) for nid in target.nodes
             if target.part_of(nid) and counts[nid] < quotas[nid]}
    questions = order_questions(chosen, target, bank, pins if order == "pins" else ())
    return Selection(target.id, exam, seed, questions, counts, dict(quotas), unmet, warnings)


def order_questions(chosen: list[Unit], target: Target, bank: Bank, pins: list[str] = ()) -> list[Question]:
    """Section → part → syllabus order. Groups stay together; questions sharing a stimulus are kept adjacent."""
    blocks: list[list[Question]] = []
    by_stimulus: dict[str, list[Question]] = {}
    for u in chosen:
        if len(u.questions) > 1 or u.key in bank.groups:
            group = bank.groups.get(u.key)
            qs = list(u.questions)
            if not (group and group.keep_order):
                qs.sort(key=lambda q: _tree_key(q, target))
            blocks.append(qs)
        elif u.stimulus:
            by_stimulus.setdefault(u.stimulus, []).append(u.questions[0])
        else:
            blocks.append(list(u.questions))
    pin_pos = {p: i for i, p in enumerate(pins)}
    for qs in by_stimulus.values():
        blocks.append(sorted(qs, key=lambda q: (pin_pos.get(q.id, len(pin_pos)), q.number or 0, q.local_id)))

    def block_key(qs: list[Question]):
        if pin_pos:
            positions = [pin_pos[q.id] for q in qs if q.id in pin_pos]
            if positions:
                return (0, min(positions))
            return (1, min(_tree_key(q, target) for q in qs))
        return (0, min(_tree_key(q, target) for q in qs))

    blocks.sort(key=block_key)
    return [q for b in blocks for q in b]


def _tree_key(q: Question, target: Target):
    part = target.part_of(q.primary) if q.primary in target.nodes else None
    part_idx = target.parts.index(part) if part else len(target.parts)
    return (part_idx, target.order.get(q.primary, 10**6), q.source, q.number or 0, q.local_id)
