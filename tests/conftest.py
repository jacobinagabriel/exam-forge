import shutil
from pathlib import Path

import pytest

from examforge import paths
from examforge.cli import run_extractor

DEMO = Path(__file__).resolve().parent.parent / "examples" / "demo"


def demo_questions() -> dict:
    """questions.json for the demo source, as its extractor would write it."""
    answers = "B C B A B B B B C C".split()
    qs = []
    for i, ans in enumerate(answers, 1):
        letters = "ABCDE" if i in (2, 7) else "ABCD"
        qs.append({
            "id": f"Q{i:02d}", "number": i, "type": "single_choice", "stem": f"Question {i}",
            "choices": {c: f"option {c}" for c in letters}, "answer": ans, "status": "ok",
        })
    qs[0]["stimulus"] = qs[1]["stimulus"] = "T1"
    qs[0]["group"] = qs[1]["group"] = "G1"
    return {
        "source": "demo-quiz",
        "stimuli": [{"id": "T1", "title": "The Lighthouse", "body": "For forty years the keeper climbed the stairs."}],
        "groups": [{"id": "G1", "questions": ["Q01", "Q02"], "stimulus": "T1"}],
        "questions": qs,
    }


@pytest.fixture
def demo(tmp_path):
    """A writable copy of examples/demo used as the data dir."""
    root = tmp_path / "data"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("questions.json", "selection.json", "*.md"))
    paths.set_data_dir(root)
    assert run_extractor("demo-quiz") == 0
    yield root
    paths.set_data_dir(None)
