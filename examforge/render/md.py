"""Markdown versions of an exam: the questions (exam.md) and the answer key with origins (answer-key.md)."""
from __future__ import annotations

from pathlib import Path

from ..bank import Bank, Question
from ..target import Target
from . import common


def render_md(exam_dir: Path, target: Target, bank: Bank, questions: list[Question], spec: dict | None = None) -> list[Path]:
    spec = spec or {}
    lab = common.labels(target, spec.get("labels"))
    title, subtitle = common.header_lines(target, spec, lab)
    lines = [f"# {title}", ""]
    if subtitle:
        lines += [f"*{subtitle}*", ""]
    lines += [f"**{lab['instructions']}.** {common.instructions(target, spec, lab, questions)}", ""]
    spans = common.stimulus_spans(questions)
    section = None
    for i, q in enumerate(questions):
        s = common.section_of(q, target)
        if s is not None and s != section:
            section = s
            lines += [f"## {target.sections[s]['title']}", ""]
        if i in spans:
            sid, a, b = spans[i]
            stim = bank.stimuli[sid]
            read = lab["read_one"].format(a=f"{a:02d}") if a == b else lab["read_many"].format(a=f"{a:02d}",
                                                                                              b=f"{b:02d}")
            lines += [f"*{read}*", ""]
            if stim.title:
                lines += [f"> **{common.markup_md(stim.title)}**", ">"]
            for p in stim.body.split("\n\n"):
                lines += [f"> {common.markup_md(p)}", ">"]
            if stim.attribution:
                lines += [f"> {common.markup_md(stim.attribution)}"]
            lines.append("")
        lines += [f"**{i + 1:02d}.** {common.markup_md(q.stem)}", ""]
        lines += [f"- **({k})** {common.markup_md(v)}" for k, v in q.choices.items()]
        lines.append("")
    exam_md = exam_dir / "exam.md"
    exam_md.write_text("\n".join(lines), encoding="utf-8")

    key = [f"# {lab['answer_key']} – {title}", "",
           f"| {lab['col_n']} | {lab['col_answer']} | {lab['col_topic']} | {lab['col_origin']} | id |",
           "|---:|:---:|---|---|---|"]
    for i, q in enumerate(questions, 1):
        key.append(f"| {i:02d} | {q.answer or '–'} | {common.node_title(q, target)} | {common.origin(q, lab)} | "
                   f"`{q.id}` |")
    explained = [(i, q) for i, q in enumerate(questions, 1) if q.explanation]
    if explained:
        key += ["", f"## {lab['explanations']}", ""]
        key += [f"**{i:02d} ({q.answer}).** {common.markup_md(q.explanation)}\n" for i, q in explained]
    key_md = exam_dir / "answer-key.md"
    key_md.write_text("\n".join(key) + "\n", encoding="utf-8")
    return [exam_md, key_md]
