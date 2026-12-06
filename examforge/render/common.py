"""Things both renderers need: labels in the exam's language, markup, origins, stimulus spans."""
from __future__ import annotations

import re
from xml.sax.saxutils import escape

from ..bank import Question
from ..target import Target

LABELS = {
    "en": {
        "instructions": "Instructions",
        "intro": "This exam has {total} questions: {parts}.",
        "duration": "Time: {duration}.",
        "mark": "Mark your answers on the answer sheet and check them against the answer key on the last pages.",
        "read_one": "Read the text to answer question {a}.",
        "read_many": "Read the text to answer questions {a} to {b}.",
        "answer_sheet": "ANSWER SHEET",
        "answer_key": "ANSWER KEY",
        "explanations": "EXPLANATIONS",
        "col_n": "No.", "col_answer": "Ans.", "col_topic": "Topic", "col_origin": "Origin",
        "origin_question": "question {n}",
        "authored": "Original question written for this exam",
        "page": "Page {n}",
        "date": "exam on {date}",
        "minutes": "{h} h {m:02d} min",
        "hours": "{h} h",
        "only_minutes": "{m} min",
    },
    "pt": {
        "instructions": "Instruções",
        "intro": "Esta prova tem {total} questões: {parts}.",
        "duration": "Tempo: {duration}.",
        "mark": "Marque as respostas na folha de respostas e confira no gabarito, nas últimas páginas.",
        "read_one": "Leia o texto para responder à questão {a}.",
        "read_many": "Leia o texto para responder às questões de {a} a {b}.",
        "answer_sheet": "FOLHA DE RESPOSTAS",
        "answer_key": "GABARITO",
        "explanations": "COMENTÁRIOS",
        "col_n": "Nº", "col_answer": "Resp.", "col_topic": "Tópico", "col_origin": "Origem da questão",
        "origin_question": "questão {n}",
        "authored": "Questão inédita, elaborada para este simulado",
        "page": "Página {n}",
        "date": "prova em {date}",
        "minutes": "{h} h {m:02d} min",
        "hours": "{h} horas",
        "only_minutes": "{m} minutos",
    },
}


def labels(target: Target, overrides: dict | None = None) -> dict:
    lang = (target.data.get("language") or target.search.get("language") or "en").split("-")[0].lower()
    out = dict(LABELS.get(lang, LABELS["en"]))
    out.update(overrides or {})
    return out


def duration_text(minutes: int | None, lab: dict) -> str | None:
    if not minutes:
        return None
    h, m = divmod(minutes, 60)
    if h == 0:
        return lab["only_minutes"].format(m=m)
    return lab["hours"].format(h=h) if m == 0 else lab["minutes"].format(h=h, m=m)


# __underline__, but not a run of underscores used as a fill-in blank ("a _____ desvalidos")
UNDERLINE = re.compile(r"(?<!_)__(?!_)(.+?)(?<!_)__(?!_)")


def markup_html(text: str) -> str:
    """Escape for reportlab and turn **bold** / __underline__ into tags."""
    t = escape(text)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    return UNDERLINE.sub(r"<u>\1</u>", t)


def blocks(text: str) -> list[str | list[list[str]]]:
    """Split text on blank lines; a block made only of `| a | b |` lines becomes a table (list of rows)."""
    out: list[str | list[list[str]]] = []
    for block in text.split("\n\n"):
        lines = [ln.strip() for ln in block.strip().splitlines()]
        if not lines or not lines[0]:
            continue
        if all(ln.startswith("|") and ln.endswith("|") for ln in lines):
            rows = [[c.strip() for c in ln[1:-1].split("|")] for ln in lines]
            out.append([r for r in rows if not all(re.fullmatch(r":?-+:?", c) for c in r)])
        else:
            out.append(block.strip())
    return out


def markup_md(text: str) -> str:
    return UNDERLINE.sub(r"<u>\1</u>", text)


def origin(q: Question, lab: dict) -> str:
    m = q.meta
    if m.get("kind") == "authored":
        return lab["authored"]
    parts = [m.get("board"), m.get("organization"), m.get("year"), m.get("role")]
    head = " – ".join(str(p) for p in parts if p) or m.get("title") or q.source
    num = q.number if q.number is not None else q.local_id
    return f"{head} ({lab['origin_question'].format(n=num)})"


def stimulus_spans(questions: list[Question]) -> dict[int, tuple[str, int, int]]:
    """Index of the first question of each run sharing a stimulus → (stimulus id, first no., last no.)."""
    spans: dict[int, tuple[str, int, int]] = {}
    i = 0
    while i < len(questions):
        sid = questions[i].stimulus
        j = i
        while sid and j + 1 < len(questions) and questions[j + 1].stimulus == sid:
            j += 1
        if sid:
            spans[i] = (sid, i + 1, j + 1)
        i = j + 1
    return spans


def part_summary(target: Target, questions: list[Question]) -> str:
    counts = {p.node: 0 for p in target.parts}
    for q in questions:
        part = target.part_of(q.primary) if q.primary in target.nodes else None
        if part:
            counts[part.node] += 1
    return "; ".join(f"{counts[p.node]} – {target.nodes[p.node].title}" for p in target.parts if counts[p.node])


def header_lines(target: Target, spec: dict, lab: dict) -> tuple[str, str]:
    title = spec.get("title") or target.title
    bits = [spec.get("subtitle")]
    if target.exam.get("date"):
        bits.append(lab["date"].format(date=target.exam["date"]))
    return title, " · ".join(b for b in bits if b)


def instructions(target: Target, spec: dict, lab: dict, questions: list[Question]) -> str:
    out = [lab["intro"].format(total=len(questions), parts=part_summary(target, questions))]
    d = duration_text(target.exam.get("duration_min"), lab)
    if d:
        out.append(lab["duration"].format(duration=d))
    out.append(lab["mark"])
    if spec.get("instructions"):
        out.append(spec["instructions"])
    return " ".join(out)


def section_of(q: Question, target: Target) -> int | None:
    part = target.part_of(q.primary) if q.primary in target.nodes else None
    return part.section if part else None


def node_title(q: Question, target: Target) -> str:
    return target.nodes[q.primary].title if q.primary in target.nodes else ""

