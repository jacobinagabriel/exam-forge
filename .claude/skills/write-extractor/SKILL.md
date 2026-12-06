---
name: write-extractor
description: Write data/sources/<slug>/extract_<slug>.py so that it turns the source's raw files into a valid questions.json (questions, answers, shared texts and groups of questions that must be shown together). Use after fetch-source.
---

# Write a source's extractor

The extractor lives next to the raw files and holds every quirk of that source. It is run as
`python -I extract_<slug>.py <source dir>` by `examforge source run <slug>` and must write `questions.json`
(schema `examforge/schemas/questions.schema.json`) with `examforge.extract.output.SourceOutput`.

1. Look at the raw text first: `pdftotext -layout raw/questions.pdf - | less`, or in Python
   `pdf_text.pdf_to_text(path)` (splits two-column pages; markers `<<<PAGE nL>>>`).
2. Edit the skeleton:
   - `mcq.split_questions(text, question_re=..., choice_re=..., drop=[...], implicit=..., n_choices=...)`.
     Common layouts: `QUESTÃO 12`, `12.`, `12)`, `{12}`; choices `(A)`, `A)`, `A ( )`. Add `drop` regexes for running
     headers/footers that land inside questions. `implicit=True` when the booklet omits some question numbers.
   - `answer_key.parse_answer_key(text, start=..., end=...)` — narrow to the right role and booklet version.
     Annulled questions come back as `None` and become `status: annulled`.
   - Shared texts: slice them from `raw[i].pre` (text before question i) with `stimulus.slice_between` and clean with
     `stimulus.reflow` (use `paragraph_re` to restore paragraphs). Register with `out.stimulus(...)`.
   - Questions that only make sense together (same text, "based on the previous question", a table used by several):
     `out.group("G1", [3, 4, 6, 7], stimulus="T1")`. Groups are atomic by default: an exam takes all or none.
   - Restore emphasis lost by pdftotext with `**bold**` / `__underline__` when the stem refers to it.
   - Manual fixes go at the end, each with a comment saying why.
   Keep the number of choices the source has; never pad or trim choices.
3. Run `examforge source run <slug>` then `examforge source check <slug>`. Iterate until: no missing question
   numbers, every question has its choices, answers cover all non-annulled questions, stimuli/groups are right.
   Spot-check a few questions against the PDF.
4. On success `source run` marks the registry entry `extracted`.
