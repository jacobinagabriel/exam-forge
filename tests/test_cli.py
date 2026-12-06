import json

from examforge import paths
from examforge.cli import main


def test_source_lifecycle(demo, capsys):
    assert main(["source", "new", "acme-2020", "--board", "Acme", "--organization", "Town", "--year", "2020",
                 "--role", "Clerk", "--url", "https://example.org/acme-2020.pdf"]) == 0
    d = paths.source_dir("acme-2020")
    assert (d / "extract_acme-2020.py").read_text().count('SourceOutput("acme-2020")') == 1
    assert main(["registry", "check", "https://www.example.org/acme-2020.pdf?x=1"]) == 0
    assert json.loads(capsys.readouterr().out.split("\n", 1)[1])["status"] == "candidate"
    # the same exam can't become a second source
    assert main(["source", "new", "acme-copy", "--board", "Acme", "--organization", "Town", "--year", "2020",
                 "--role", "Clerk"]) == 2


def test_discarded_source_cannot_be_created(demo):
    assert main(["registry", "add", "--url", "https://bad.org/x.pdf", "--status", "discarded",
                 "--reason", "image-only scan"]) == 0
    assert main(["source", "new", "bad", "--url", "https://bad.org/x.pdf"]) == 2
    assert main(["registry", "add", "--url", "https://bad.org/y.pdf", "--status", "discarded"]) == 2


def test_run_check_and_tags(demo):
    assert main(["source", "run", "--all"]) == 0
    assert main(["source", "check", "demo-quiz"]) == 0
    assert main(["tags", "check", "demo"]) == 0
    assert main(["target", "check", "demo"]) == 0


def test_coverage_and_build(demo):
    assert main(["coverage", "demo"]) == 0
    gaps = json.loads((paths.target_dir("demo") / "gaps.json").read_text())["gaps"]
    assert "lang.reading" in [g["node"] for g in gaps]
    assert main(["build", "demo", "--exam", "smoke"]) == 0
    d = paths.exam_dir("demo", "smoke")
    sel = json.loads((d / "selection.json").read_text())
    assert len(sel["items"]) == 7 and sel["seed"] == 7
    assert (d / "exam.pdf").read_bytes().startswith(b"%PDF")
    assert "The Lighthouse" in (d / "exam.md").read_text()
    assert main(["build", "demo", "--exam", "strict", "--strict"]) == 1
