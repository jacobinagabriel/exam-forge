from examforge.bank import Question
from examforge.render.common import LABELS, blocks, duration_text, markup_html, markup_md, origin, stimulus_spans


def q(local_id: str, stimulus: str | None = None, number: int | None = None, meta: dict | None = None) -> Question:
    return Question(id=f"s:{local_id}", source="s", local_id=local_id, number=number, stem="", choices={},
                    answer=None, status="ok", stimulus=stimulus, meta=meta or {})


def test_underline_markup():
    assert markup_html("o __tenaz__ menino") == "o <u>tenaz</u> menino"
    assert markup_md("**a** __b__") == "**a** <u>b</u>"


def test_blanks_are_not_underline_markup():
    text = "levaria seu filho a _____ desvalidos, e não o _____ noções; (___) Você"
    assert markup_html(text) == text
    assert markup_md("a ______ lei e __negrito__") == "a ______ lei e <u>negrito</u>"


def test_blocks_split_paragraphs_and_tables():
    text = "Veja a tabela:\n\n| Ano | Total |\n|---|---:|\n| 2018 | 48 |\n\nÉ correto afirmar que"
    assert blocks(text) == ["Veja a tabela:", [["Ano", "Total"], ["2018", "48"]], "É correto afirmar que"]
    assert blocks("a | b\n\n\n\nc") == ["a | b", "c"]


def test_stimulus_spans_mark_each_run_of_a_shared_text():
    qs = [q("a", "T1"), q("b", "T1"), q("c"), q("d", "T2"), q("e", "T1"), q("f", "T1"), q("g", "T1")]
    # numbering is 1-based; T1 coming back after other questions opens a new span
    assert stimulus_spans(qs) == {0: ("T1", 1, 2), 3: ("T2", 4, 4), 4: ("T1", 5, 7)}
    assert stimulus_spans([]) == {}


def test_origin_and_duration_labels():
    en, pt = LABELS["en"], LABELS["pt"]
    meta = {"board": "FGV", "organization": "TJ-SP", "year": 2023}
    assert origin(q("Q07", number=7, meta=meta), pt) == "FGV – TJ-SP – 2023 (questão 7)"
    assert origin(q("Q07", meta={"title": "Old bank"}), en) == "Old bank (question Q07)"  # no number: local id
    assert origin(q("x", meta={"kind": "authored", "board": "FGV"}), pt) == pt["authored"]
    assert [duration_text(m, pt) for m in (None, 0, 45, 120, 270)] == [None, None, "45 minutos", "2 horas",
                                                                       "4 h 30 min"]
