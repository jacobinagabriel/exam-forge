"""Where the (uncommitted) data lives.

Layout::

    <data>/sources/registry.json
    <data>/sources/<source-slug>/{source.yaml, raw/, extract_<source-slug>.py, questions.json}
    <data>/targets/<target-slug>/{target.yaml, tags/, scout/, exams/, coverage.md, gaps.json}
"""
from __future__ import annotations

import os
from pathlib import Path

_override: Path | None = None


def set_data_dir(path: str | os.PathLike | None) -> None:
    global _override
    _override = Path(path).resolve() if path else None


def data_dir() -> Path:
    if _override:
        return _override
    return Path(os.environ.get("EXAMFORGE_DATA", "data")).resolve()


def sources_dir() -> Path:
    return data_dir() / "sources"


def source_dir(slug: str) -> Path:
    return sources_dir() / slug


def registry_path() -> Path:
    return sources_dir() / "registry.json"


def targets_dir() -> Path:
    return data_dir() / "targets"


def target_dir(slug: str) -> Path:
    return targets_dir() / slug


def exam_dir(target: str, exam: str) -> Path:
    return target_dir(target) / "exams" / exam
