# exam-forge

Build practice exams from a question bank you collect yourself, shaped like the real exam you are preparing for.

1. **Target** – describe the exam: a content tree (Portuguese → Grammar → Crase) and how many questions each part
   has. Quotas flow down the tree by weight or fixed counts.
2. **Scout** – agents search the web in parallel for past exams and question banks that match the target, guided by
   its gaps. Every source found or dismissed goes into a registry, so nothing is proposed twice.
3. **Extract** – each source lives in its own folder with its raw files and its own extractor script, which turns
   them into a normalized `questions.json` (questions, answers, shared texts, groups of questions that must appear
   together).
4. **Classify** – tag questions against the target tree.
5. **Build** – select questions that meet the quotas (never splitting a group, never repeating earlier exams) and
   render a PDF booklet with answer sheet and answer key.

Data you collect stays in `data/` and is never committed. The code, schemas, Claude Code skills and agents are
generic.

## Install

```bash
git clone https://github.com/jacobinagabriel/exam-forge && cd exam-forge
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
```

PDF sources need poppler-utils (`pdftotext`, `pdfinfo`).

## Quick start with the demo

`examples/demo` is a tiny synthetic data dir.

```bash
.venv/bin/examforge --data examples/demo target check demo
.venv/bin/examforge --data examples/demo source run demo-quiz
.venv/bin/examforge --data examples/demo coverage demo -v
.venv/bin/examforge --data examples/demo build demo --exam smoke
```

The exam lands in `examples/demo/targets/demo/exams/smoke/` (`exam.pdf`, `exam.md`, `answer-key.md`).

## Your own exam with Claude Code

Open the repo in Claude Code and ask, for example, "define a target from this exam notice: <url>". The skills in
`.claude/skills` take it from there:

| Skill | What it does |
|---|---|
| `define-target` | notice/syllabus → `target.yaml` |
| `scout-sources` | plan search tasks, run `source-scout` agents in parallel, merge results into the registry |
| `fetch-source` | create the source folder and download its files |
| `write-extractor` | write the source's `extract_<slug>.py` until `source check` is clean |
| `classify-questions` | tag a source's questions against the target tree |
| `build-exam` | coverage → selection → PDF |
| `author-questions` | write original questions for uncovered topics |

## Commands

```
examforge [--data DIR] target check <target>
examforge source new <slug> [--board --organization --year --role --title --url ...]
examforge source fetch <slug> <url> [--name F --role questions|answer_key --any]
examforge source run|check (<slug> | --all)
examforge registry check <url|fingerprint|key>
examforge registry add --url U [--status S --reason R ...]
examforge registry discard <key|url> --reason R [--blocked]
examforge registry set-status <key> <status> | registry list [--status S]
examforge tags check <target>
examforge coverage <target> [-v]
examforge scout plan <target> [--run ID --max-tasks N] | scout merge <target> <run>
examforge build <target> [--exam NAME --seed N --pin ID --format pdf,md --allow-repeats --strict]
```

## Formats

All formats are JSON Schemas in `examforge/schemas/`. A target:

```yaml
id: city-2026-teacher
title: Teacher – City Hall
exam: {date: 2026-12-20, duration_min: 180}
sections:
  - title: Basic knowledge
    parts: [{node: lang, count: 12}, {node: math, count: 8}]
content:
  - id: lang
    title: Portuguese
    children:
      - {id: lang.reading, title: Reading, weight: 2}
      - id: lang.grammar
        title: Grammar
        children:
          - {id: lang.grammar.crase, title: Crase, keywords: [crase]}
search: {role_aliases: [PEB I], boards: [Board A, Board B], region: SP, language: pt-BR}
```

A source's `questions.json` holds `questions`, `stimuli` (shared texts) and `groups`
(`{"id": "G1", "questions": ["Q03", "Q04"], "stimulus": "T1", "atomic": true}`). Questions keep whatever number of
choices their source has.

## License

MIT
