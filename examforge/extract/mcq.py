"""Split exam text into multiple-choice questions.

Works line by line: a question starts at a line matching ``question_re``; choices start at lines matching
``choice_re`` with the next expected letter; text between the last choice of a question and the next question
(texts, instructions) is kept as the next question's ``pre``.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

QUESTION_RE = r"^(?:QUEST[ÃA]O|Quest[ãa]o|QUESTION|Question)\s*(?:N[ºo°]\.?\s*)?(\d{1,3})\b\s*[-–.:)]?\s*(.*)$"
CHOICE_RE = r"^\(?([A-Ha-h])\)\s*(.*)$"
DROP = [r"^<<<PAGE", r"P[áa]gina\s*\d+\s*(de|/)\s*\d+", r"Page\s*\d+\s*(of|/)\s*\d+", r"^\d+\s*$"]
# Lines that end a question's last choice: reading instructions, text titles, section headers in capitals
SECTION_RE = (r"^(Leia|LEIA|TEXTO|Texto\s*[IVX\d]*\s*$|Considere o texto|Para responder|Observe|As quest[õo]es|"
              r"Instru[çc][ãa]o:|Read |READ |Text\s*[IVX\d]*\s*$|"
              r"[A-ZÇÃÕÉÍÓÚÂÊÔÀ][A-ZÇÃÕÉÍÓÚÂÊÔÀ ,/\-–]{9,}$)")
LETTERS = "ABCDEFGH"


@dataclass
class RawQuestion:
    number: int
    pre: str
    stem: str
    choices: dict[str, str]
    implicit: bool = False
    lines: dict = field(default_factory=dict, repr=False)


def clean(lines: list[str] | str) -> str:
    """Join wrapped lines into one paragraph, undoing end-of-line hyphenation and soft hyphens."""
    text = lines if isinstance(lines, str) else "\n".join(lines)
    text = re.sub(r"\u00ad\s*", "", text).strip()
    text = re.sub(r"\n{2,}", "\n", text)
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    text = re.sub(r"\s*\n\s*", " ", text)
    return re.sub(r"\s{2,}", " ", text).strip()


def split_questions(text: str, question_re: str = QUESTION_RE, choice_re: str = CHOICE_RE,
                    drop: list[str] = (), implicit: bool = False, n_choices: int = 5,
                    section_re: str = SECTION_RE, max_gap: int = 4) -> list[RawQuestion]:
    """Return the questions found in ``text``.

    drop: extra regexes for lines to ignore (running headers, footers, watermarks).
    implicit: some booklets print the number of a question only when it starts a page; with implicit=True a new
        question is assumed when an "A)" choice appears after a complete set of choices.
    n_choices: the usual number of choices in this source; used only to decide when a choice list has ended.
    max_gap: a question number is accepted only if it is at most this much above the previous one (filters out
        numbers inside the text), or restarts at 1 after more than 20 questions.
    """
    drops = [re.compile(r) for r in [*DROP, *drop]]
    lines = [line for line in text.split("\n") if not any(r.search(line) for r in drops)]
    qre, cre, sec = re.compile(question_re), re.compile(choice_re), re.compile(section_re)
    qs: list[dict] = []
    cur = None
    between: list[str] = []
    state = None  # stem | choice | between
    blank = 0
    for line in lines:
        m = qre.match(line)
        if m:
            n = int(m.group(1))
            if not qs or 0 < n - qs[-1]["number"] <= max_gap or (n == 1 and len(qs) > 20):
                cur = {"number": n, "pre": "\n".join(between).strip(), "stem": [m.group(2)] if m.group(2).strip() else [],
                       "choices": {}, "order": []}
                qs.append(cur)
                between, state, blank = [], "stem", 0
                continue
        if cur is None:
            between.append(line)
            continue
        mc = cre.match(line)
        expected = LETTERS[len(cur["order"])] if len(cur["order"]) < len(LETTERS) else None
        if (implicit and mc and mc.group(1).upper() == "A" and state == "between"
                and len(cur["order"]) >= n_choices - 1):
            cur = {"number": cur["number"] + 1, "pre": "", "stem": [x for x in between if x.strip()],
                   "choices": {}, "order": [], "implicit": True}
            qs.append(cur)
            between, expected = [], "A"
        if mc and expected and mc.group(1).upper() == expected:
            cur["order"].append(expected)
            cur["choices"][expected] = [mc.group(2)]
            state, blank = "choice", 0
            continue
        if state == "stem":
            cur["stem"].append(line)
        elif state == "choice":
            if not line.strip():
                blank += 1
                last = cur["choices"][cur["order"][-1]][-1]
                if len(cur["order"]) >= n_choices and re.search(r"[.!?)”\"]\s*$", last):
                    state = "between"
                if blank >= 2 and len(cur["order"]) >= min(4, n_choices):
                    state = "between"
                continue
            if sec.match(line) and len(cur["order"]) >= min(4, n_choices):
                state = "between"
                between.append(line)
                continue
            blank = 0
            cur["choices"][cur["order"][-1]].append(line)
        else:
            between.append(line)
    return [
        RawQuestion(
            number=q["number"],
            pre=q["pre"],
            stem=clean(q["stem"]),
            choices={k: clean(v) for k, v in q["choices"].items()},
            implicit=q.get("implicit", False),
            lines={"stem": q["stem"], "choices": q["choices"]},
        )
        for q in qs
    ]


def summary(questions: list[RawQuestion]) -> str:
    nums = [q.number for q in questions]
    if not nums:
        return "no questions found"
    missing = sorted(set(range(1, max(nums) + 1)) - set(nums))
    hist: dict[int, int] = {}
    for q in questions:
        hist[len(q.choices)] = hist.get(len(q.choices), 0) + 1
    return f"{len(nums)} questions ({nums[0]}–{nums[-1]}), missing {missing or 'none'}, choices per question {hist}"
