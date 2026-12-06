---
name: author-questions
description: Write original multiple-choice questions for target nodes the bank does not cover, into an authored-<target> source with explanations. Use when gaps remain after scouting, and only when the user agrees.
---

# Author questions for gaps

1. Pick the gap nodes from `data/targets/<target>/gaps.json` with the user.
2. Create the source once: `examforge source new authored-<target> --kind authored --title "Original questions"`
   (authored sources have no extractor; their `questions.json` is written by hand).
3. For each node write questions in the exam's language and style (look at real questions from the bank on
   neighbouring nodes): a clear stem, plausible distractors, exactly one correct answer, and an `explanation` citing
   the law article or book passage. Base them on the node's `references`; don't invent facts.
4. Add them to `data/sources/authored-<target>/questions.json` (ids `A01`, `A02`, …, `status: ok`), tag them in
   `tags/authored-<target>.json`, and run `examforge source check authored-<target>` and `examforge tags check`.
