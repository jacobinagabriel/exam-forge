from examforge.bank import load_bank
from examforge.io import write_json
from examforge.select import select
from examforge.target import load_target
from examforge import paths


def run(seed=0, **kw):
    target = load_target("demo")
    bank = load_bank(target, strict=True)
    return target, select(target, bank, seed=seed, **kw)


def test_fills_parts_and_keeps_group(demo):
    for seed in range(20):
        target, sel = run(seed)
        ids = [q.id for q in sel.questions]
        assert sel.counts["lang"] == 4 and sel.counts["math"] == 3
        assert "demo-quiz:Q01" in ids and "demo-quiz:Q02" in ids
        assert ids.index("demo-quiz:Q02") == ids.index("demo-quiz:Q01") + 1
        assert "demo-quiz:Q10" not in ids  # excluded by its tag
        assert len(ids) == len(set(ids)) == 7


def test_unmet_quota_reported(demo):
    _, sel = run()
    # reading asks for 3 but the bank only has the 2-question group
    assert sel.unmet["lang.reading"] == (3, 2)
    assert "lang" not in sel.unmet


def test_seed_is_deterministic(demo):
    a = [q.id for q in run(3)[1].questions]
    b = [q.id for q in run(3)[1].questions]
    assert a == b


def test_pins_and_pin_order(demo):
    _, sel = run(pins=["demo-quiz:Q09", "demo-quiz:Q02"], order="pins")
    ids = [q.id for q in sel.questions]
    assert ids[0] == "demo-quiz:Q09"
    assert ids[1:3] == ["demo-quiz:Q01", "demo-quiz:Q02"]  # pinning a member brings its whole group


def test_previous_exams_are_not_repeated(demo):
    target, first = run()
    write_json(paths.exam_dir("demo", "first") / "selection.json", first.to_json(target))
    _, second = run(exam="second")
    assert not {q.id for q in first.questions} & {q.id for q in second.questions}
    _, again = run(exam="second", allow_repeats=True)
    assert len(again.questions) == 7


def test_part_quota_never_exceeded(demo):
    # with a part of 1 the 2-question atomic group can't be used
    t = paths.target_dir("demo") / "target.yaml"
    t.write_text(t.read_text().replace("{node: lang, count: 4}", "{node: lang, count: 1}"))
    _, sel = run()
    assert sel.counts["lang"] == 1
    assert "demo-quiz:Q01" not in [q.id for q in sel.questions]
