"""Build, validate and write a source's questions.json."""
from __future__ import annotations

import re
from pathlib import Path

from ..bank import check_source_data
from ..io import DataError, validate, write_json
from .mcq import RawQuestion


def qid(number: int) -> str:
    return f"Q{number:02d}"


class SourceOutput:
    def __init__(self, source: str):
        self.source = source
        self.stimuli: list[dict] = []
        self.groups: list[dict] = []
        self.questions: list[dict] = []

    def stimulus(self, id: str, body: str, title: str | None = None, attribution: str | None = None) -> str:
        self.stimuli.append({"id": id, "title": title, "body": body, "attribution": attribution})
        return id

    def question(self, number: int | None, stem: str, choices: dict[str, str], answer: str | None,
                 status: str | None = None, id: str | None = None, stimulus: str | None = None,
                 explanation: str | None = None, notes: str = "") -> dict:
        """Add one question. Without an explicit status: answer given → ok, no answer → unverified."""
        q = {
            "id": id or qid(number),
            "number": number,
            "type": "single_choice",
            "stem": stem,
            "choices": choices,
            "answer": answer,
            "status": status or ("ok" if answer else "unverified"),
            "stimulus": stimulus,
            "explanation": explanation,
        }
        if notes:
            q["notes"] = notes
        self.questions.append(q)
        return q

    def add_raw(self, raw: list[RawQuestion], key: dict[int, str | None]) -> None:
        """Add split questions with their answers. Missing from the key → unverified; None in the key → annulled."""
        for r in raw:
            if r.number in key:
                ans = key[r.number]
                status = "annulled" if ans is None else "ok"
            else:
                ans, status = None, "unverified"
            if not all(c.strip() for c in r.choices.values()) or len(r.choices) < 2:
                note = "choices not extracted (image or table in the source?)"
                self.question(r.number, r.stem, r.choices, ans, status="unverified", notes=note)
                continue
            if ans is not None and ans not in r.choices:
                status = "unverified"
                note = f"answer key says {ans}, which is not among the extracted choices"
                self.question(r.number, r.stem, r.choices, None, status=status, notes=note)
                continue
            self.question(r.number, r.stem, r.choices, ans, status=status)

    def get(self, id_or_number: str | int) -> dict:
        wanted = qid(id_or_number) if isinstance(id_or_number, int) else id_or_number
        for q in self.questions:
            if q["id"] == wanted:
                return q
        raise KeyError(wanted)

    def group(self, id: str, questions: list[int | str], stimulus: str | None = None, atomic: bool = True,
              keep_order: bool = True, note: str = "") -> None:
        """Questions that may only be shown together (e.g. several questions on one text)."""
        members = [self.get(q)["id"] for q in questions]
        g = {"id": id, "questions": members, "stimulus": stimulus, "atomic": atomic, "keep_order": keep_order}
        if note:
            g["note"] = note
        self.groups.append(g)
        for m in members:
            q = self.get(m)
            q["group"] = id
            if stimulus and not q.get("stimulus"):
                q["stimulus"] = stimulus

    def drop(self, *numbers: int | str) -> None:
        ids = {self.get(n)["id"] for n in numbers}
        self.questions = [q for q in self.questions if q["id"] not in ids]

    def strip_trailing(self, pattern: str, stems: bool = False) -> None:
        """Remove a regex from the end of every choice (and stem), e.g. a section header glued to the last choice."""
        rx = re.compile(r"\s*(?:" + pattern + r")\s*$")
        for q in self.questions:
            if stems:
                q["stem"] = rx.sub("", q["stem"])
            q["choices"] = {k: rx.sub("", v).strip() for k, v in q["choices"].items()}

    def data(self) -> dict:
        def compact(d: dict) -> dict:
            return {k: v for k, v in d.items() if v is not None or k == "answer"}

        return {
            "source": self.source,
            "stimuli": [compact(s) for s in self.stimuli],
            "groups": [compact(g) for g in self.groups],
            "questions": [compact(q) for q in self.questions],
        }

    def write(self, source_dir: Path) -> Path:
        data = self.data()
        path = Path(source_dir) / "questions.json"
        validate(data, "questions", str(path))
        errors = check_source_data(data)
        if errors:
            raise DataError("\n".join(f"{path}: {e}" for e in errors))
        write_json(path, data)
        statuses: dict[str, int] = {}
        for q in data["questions"]:
            statuses[q["status"]] = statuses.get(q["status"], 0) + 1
        print(f"{self.source}: {len(data['questions'])} questions {statuses}, "
              f"{len(data['stimuli'])} stimuli, {len(data['groups'])} groups → {path}")
        return path
