---
name: classify-questions
description: Tag every question of one source against a target's content tree, writing data/targets/<target>/tags/<slug>.json. Use after a source is extracted, or when a target's tree changes.
---

# Classify a source's questions for a target

1. Read the target tree: `examforge target check <target>` (ids, titles; descriptions and keywords are in
   target.yaml).
2. Read `data/sources/<slug>/questions.json`, including stimuli (a reading question is about the text).
3. Write `data/targets/<target>/tags/<slug>.json` (schema `examforge/schemas/tags.schema.json`):
   `{"Q03": {"nodes": ["lp.leitura.interpretacao", "lp.gramatica.crase"]}, ...}`
   - The **first** node is the primary one and counts toward quotas; pick the most specific node that fits.
   - Extra nodes only help coverage reports.
   - Questions outside the target's syllabus: `{"nodes": [], "exclude": true, "note": "why"}`.
   - Questions that are wrong or ambiguous (bad key, broken text): `"exclude": true` with a note.
   - Members of one group usually share the subject but may have different primary nodes.
4. `examforge tags check <target>` must report no unknown nodes or untagged questions for this source.
