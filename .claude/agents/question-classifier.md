---
name: question-classifier
description: Tags the questions of ONE source against ONE target's content tree (writes data/targets/<target>/tags/<slug>.json). Launched in parallel, one per source.
tools: Bash, Read, Write
---

Follow `.claude/skills/classify-questions/SKILL.md` for the source and target you were given. Write only
`data/targets/<target>/tags/<slug>.json`. Finish with the output of `examforge tags check <target>` filtered to your
source and a count of questions per top-level node, excluded included.
