from examforge.extract import answer_key, mcq, stimulus
from examforge.extract.output import SourceOutput

BOOKLET = """
Leia o texto para responder às questões 1 e 2.

Texto I
A casa ficava no alto do mor-
ro e tinha vista para o mar.

QUESTÃO 1
O texto diz que a casa
(A) ficava na praia.
(B) tinha vista para o mar.
(C) era pequena.
(D) foi vendida.

QUESTÃO 2 Assinale a alternativa correta.
(A) um
(B) dois
(C) três
(D) quatro
(E) cinco

Página 1 de 2
QUESTÃO 3
Quanto é 2 + 2?
A) 3
B) 4
C) 5
D) 6
"""


def test_split_questions_and_pre():
    raw = mcq.split_questions(BOOKLET, n_choices=4)
    assert [q.number for q in raw] == [1, 2, 3]
    assert raw[0].choices["B"] == "tinha vista para o mar."
    assert raw[1].stem == "Assinale a alternativa correta." and len(raw[1].choices) == 5
    assert "mor-\nro" in raw[0].pre
    assert stimulus.reflow(stimulus.slice_between(raw[0].pre, "A casa")) == "A casa ficava no alto do morro e tinha vista para o mar."


def test_answer_key_with_annulled_and_window():
    text = "CARGO X\n1-A 2-B 3-C\nCARGO Y\n1 - D 2 - ANULADA 3 - B"
    assert answer_key.parse_answer_key(text, start="CARGO Y") == {1: "D", 2: None, 3: "B"}
    assert answer_key.parse_answer_key(text, end="CARGO Y") == {1: "A", 2: "B", 3: "C"}
    assert answer_key.key_string({1: "D", 2: None, 4: "A"}) == "DX?A"


def test_output_statuses_and_groups(tmp_path):
    raw = mcq.split_questions(BOOKLET, n_choices=4)
    out = SourceOutput("s")
    out.add_raw(raw, {1: "B", 2: None, 3: "Z"})
    out.stimulus("T1", "A casa...")
    out.group("G1", [1, 2], stimulus="T1")
    data = out.data()
    status = {q["id"]: q["status"] for q in data["questions"]}
    assert status == {"Q01": "ok", "Q02": "annulled", "Q03": "unverified"}
    assert data["questions"][1]["group"] == "G1" and data["questions"][1]["stimulus"] == "T1"
    out.write(tmp_path)
    assert (tmp_path / "questions.json").exists()


def test_empty_choices_become_unverified(tmp_path):
    raw = mcq.split_questions("QUESTÃO 1\nVeja a figura.\n(A)\n(B)\n(C)\n(D)\n", n_choices=4)
    out = SourceOutput("s")
    out.add_raw(raw, {1: "A"})
    assert out.get(1)["status"] == "unverified"
    out.write(tmp_path)
    out.get(1).update(status="ok", answer="A")
    try:
        out.write(tmp_path)
    except Exception as e:
        assert "non-empty choices" in str(e)
    else:
        raise AssertionError("ok question with empty choices was accepted")
