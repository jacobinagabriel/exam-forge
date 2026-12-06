---
name: build-exam
description: Generate a practice exam (PDF + Markdown answer key) for a target from the question bank, honouring the target's distribution and keeping grouped questions together. Use when the user asks for a simulado / practice test.
---

# Build an exam

1. `examforge source run --all` (only if extractors changed) and `examforge tags check <target>`.
2. `examforge coverage <target> -v` — if important leaves are gaps, offer `scout-sources` or `author-questions`
   before building.
3. Optional settings in `data/targets/<target>/exams/<name>/exam.yaml`:
   ```yaml
   seed: 1
   pins: [source-slug:Q07]   # questions that must be in (a group member brings its whole group)
   order: tree               # tree (syllabus order) or pins (pins first, in the given order)
   allow_repeats: false      # by default questions used in the target's other exams are skipped
   title: Simulado 2         # booklet title; also subtitle, instructions, labels
   ```
4. `examforge build <target> --exam <name> [--seed N] [--strict]`. It writes `selection.json`, `exam.pdf`,
   `exam.md` and `answer-key.md` in that folder and reports unmet quotas.
5. Check the PDF: `pdftoppm -r 60 -png exam.pdf /tmp/page` and look at a few pages (stimuli before their questions,
   no broken choices). Send the PDF to the user.
