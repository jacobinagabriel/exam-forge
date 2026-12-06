import copy

from conftest import demo_questions
from examforge.bank import check_source_data, load_bank
from examforge.io import validate
from examforge.target import load_target


def test_demo_bank_loads_with_tags(demo):
    target = load_target("demo")
    bank = load_bank(target, strict=True)
    assert bank.stats()["questions"] == 10
    q1 = bank.questions["demo-quiz:Q01"]
    assert q1.group == "demo-quiz:G1" and q1.stimulus == "demo-quiz:T1"
    assert q1.primary == "lang.reading" and q1.board == "Demo Board"
    assert bank.questions["demo-quiz:Q10"].excluded
    assert not bank.warnings


def test_referential_errors():
    data = copy.deepcopy(demo_questions())
    validate(data, "questions", "test")
    assert check_source_data(data) == []
    data["groups"][0]["questions"].append("Q99")
    data["questions"][2]["answer"] = "E"
    data["questions"][3]["stimulus"] = "T9"
    errors = check_source_data(data)
    assert any("Q99" in e for e in errors)
    assert any("not one of the choices" in e for e in errors)
    assert any("T9" in e for e in errors)


def test_choice_count_is_free():
    data = demo_questions()
    counts = {len(q["choices"]) for q in data["questions"]}
    assert counts == {4, 5}
    validate(data, "questions", "test")
