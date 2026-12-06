import json

from examforge import paths
from examforge.cli import main
from examforge.registry import Registry


def test_plan_and_merge(demo):
    reg = Registry.load()
    reg.add(["https://old.org/blocked.pdf"], status="blocked", reason="captcha")
    reg.save()
    assert main(["scout", "plan", "demo", "--run", "r1"]) == 0
    d = paths.target_dir("demo") / "scout" / "r1"
    tasks = json.loads((d / "tasks.json").read_text())["tasks"]
    strategies = [t["strategy"] for t in tasks]
    assert "same_role_board" in strategies and "content_gaps" in strategies
    gap_task = next(t for t in tasks if t["strategy"] == "content_gaps")
    assert gap_task["focus_nodes"][0]["keywords"] is not None
    assert "old.org/blocked.pdf" in json.loads((d / "known.json").read_text())["urls"]

    report = {
        "task": tasks[0]["id"],
        "candidates": [
            {"urls": ["https://exams.org/clerk-2027", "https://exams.org/clerk-2027.pdf"], "kind": "past_exam",
             "access": "open", "board": "Demo Board", "organization": "Other Town", "year": 2027, "role": "Clerk",
             "has_answer_key": True, "nodes": ["lang.reading", "nope"]},
            {"urls": ["http://www.old.org/blocked.pdf"], "kind": "past_exam", "access": "captcha"},
        ],
        "rejected": [{"urls": ["https://exams.org/teacher-2027.pdf"], "reason": "different role: teacher"}],
    }
    (d / "report-01.json").write_text(json.dumps(report))
    (d / "report-02.json").write_text('{"task": "x"}')  # invalid: no candidates/rejected
    assert main(["scout", "merge", "demo", "r1"]) == 1
    result = json.loads((d / "candidates.json").read_text())
    assert result["new"] == ["fp:demo-board|other-town|2027|clerk"]
    assert result["rejected"] == ["url:exams.org/teacher-2027.pdf"]
    assert "url:old.org/blocked.pdf" in result["known"]
    assert len(result["invalid_reports"]) == 1
    reg = Registry.load()
    assert reg.lookup("https://old.org/blocked.pdf")["status"] == "blocked"
    assert reg.lookup("https://exams.org/teacher-2027.pdf")["status"] == "discarded"
