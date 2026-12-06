"""Exam targets: a content tree plus how many questions each part of it gets."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

from . import paths
from .io import DataError, read_yaml, validate


@dataclass
class Node:
    id: str
    title: str
    description: str = ""
    keywords: list[str] = field(default_factory=list)
    references: list[str] = field(default_factory=list)
    weight: float = 1.0
    count: int | None = None
    children: list["Node"] = field(default_factory=list)
    parent: "Node | None" = field(default=None, repr=False)
    depth: int = 0

    def walk(self) -> Iterator["Node"]:
        yield self
        for child in self.children:
            yield from child.walk()

    @property
    def is_leaf(self) -> bool:
        return not self.children


@dataclass
class Part:
    section: int
    section_title: str
    node: str
    count: int


class Target:
    def __init__(self, data: dict, path: Path | None = None):
        self.data = data
        self.path = path
        self.id: str = data["id"]
        self.title: str = data["title"]
        self.exam: dict = data.get("exam") or {}
        self.search: dict = data.get("search") or {}
        self.roots = [self._build(n, None, 0) for n in data["content"]]
        self.nodes: dict[str, Node] = {}
        for root in self.roots:
            for node in root.walk():
                if node.id in self.nodes:
                    raise DataError(f"{self.id}: duplicate node id {node.id!r}")
                self.nodes[node.id] = node
        # depth-first position, used to order questions like the syllabus
        self.order = {nid: i for i, nid in enumerate(self.nodes)}
        self.sections = data["sections"]
        self.parts: list[Part] = []
        for si, section in enumerate(self.sections):
            for p in section["parts"]:
                if p["node"] not in self.nodes:
                    raise DataError(f"{self.id}: section {section['title']!r} uses unknown node {p['node']!r}")
                self.parts.append(Part(si, section["title"], p["node"], p["count"]))
        self._part_of: dict[str, Part] = {}
        for part in self.parts:
            for node in self.nodes[part.node].walk():
                if node.id in self._part_of:
                    raise DataError(f"{self.id}: parts {self._part_of[node.id].node!r} and {part.node!r} overlap")
                self._part_of[node.id] = part
        self.quotas = self._resolve_quotas()

    @staticmethod
    def _build(raw: dict, parent: Node | None, depth: int) -> Node:
        node = Node(
            id=raw["id"],
            title=raw["title"],
            description=raw.get("description", ""),
            keywords=list(raw.get("keywords", [])),
            references=list(raw.get("references", [])),
            weight=float(raw.get("weight", 1.0)),
            count=raw.get("count"),
            parent=parent,
            depth=depth,
        )
        node.children = [Target._build(c, node, depth + 1) for c in raw.get("children", [])]
        return node

    def _resolve_quotas(self) -> dict[str, int]:
        quotas = {nid: 0 for nid in self.nodes}

        def distribute(node: Node, quota: int) -> None:
            quotas[node.id] = quota
            if not node.children:
                return
            fixed = [c for c in node.children if c.count is not None]
            weighted = [c for c in node.children if c.count is None]
            explicit = sum(c.count for c in fixed)
            if explicit > quota:
                raise DataError(f"{self.id}: children of {node.id!r} ask for {explicit} questions, parent has {quota}")
            for c in fixed:
                distribute(c, c.count)
            rest = quota - explicit
            if not weighted:
                return  # any remainder stays at this node and is filled from the whole subtree
            total = sum(c.weight for c in weighted)
            exact = [rest * c.weight / total for c in weighted]
            shares = [int(x) for x in exact]
            # largest remainder; ties go to the earlier child
            by_remainder = sorted(range(len(weighted)), key=lambda i: (-(exact[i] - shares[i]), i))
            for i in by_remainder[: rest - sum(shares)]:
                shares[i] += 1
            for c, share in zip(weighted, shares):
                distribute(c, share)

        for part in self.parts:
            distribute(self.nodes[part.node], part.count)
        return quotas

    def part_of(self, node_id: str) -> Part | None:
        return self._part_of.get(node_id)

    def ancestors(self, node_id: str, include_self: bool = True) -> list[str]:
        node = self.nodes[node_id]
        out = [node.id] if include_self else []
        while node.parent is not None:
            node = node.parent
            out.append(node.id)
        return out

    def leaves(self) -> list[Node]:
        return [n for n in self.nodes.values() if n.is_leaf]

    @property
    def total(self) -> int:
        return sum(p.count for p in self.parts)

    def tree_lines(self) -> list[str]:
        """Indented outline with resolved quotas, for `examforge target check`."""
        lines = []
        for node in self.nodes.values():
            q = self.quotas[node.id]
            mark = f"[{q}]" if self.part_of(node.id) else "[-]"
            lines.append(f"{'  ' * node.depth}{mark:>5} {node.id}  {node.title}")
        return lines


def target_path(slug_or_path: str | Path) -> Path:
    p = Path(slug_or_path)
    if p.suffix in (".yaml", ".yml") and p.exists():
        return p
    return paths.target_dir(str(slug_or_path)) / "target.yaml"


def load_target(slug_or_path: str | Path) -> Target:
    path = target_path(slug_or_path)
    if not path.exists():
        raise DataError(f"target not found: {path}")
    data = read_yaml(path)
    validate(data, "target", str(path))
    return Target(data, path)
