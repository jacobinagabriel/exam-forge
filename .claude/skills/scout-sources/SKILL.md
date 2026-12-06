---
name: scout-sources
description: Search the web in parallel for past exams and question banks that match a target, skipping every source already in the registry, and register what was found (candidates) and what was dismissed (discarded/blocked, with reasons). Use when the bank is thin or gaps.json lists uncovered topics.
---

# Scout for new sources

1. Refresh coverage so the plan targets the gaps: `examforge coverage <target>`.
2. Plan: `examforge scout plan <target> [--max-tasks N]`. It prints the run id and writes
   `data/targets/<target>/scout/<run>/tasks.json` plus `known.json` (normalized URLs and fingerprints of every
   source in the registry, whatever its status).
3. Launch one `source-scout` agent per task **in parallel** (a single message with several Agent calls).
   Give each agent the full task object (copy it from tasks.json) and tell it to write its report to the task's
   `report` path. Do not let two agents share a task.
4. When all agents are done: `examforge scout merge <target> <run>`. It validates every report, adds new candidates,
   logs re-sightings of known sources (`seen_by`), and registers every rejected source as `discarded` or `blocked`
   with its reason. Invalid reports are listed; ask the agent that wrote one to fix it, then merge again (merging is
   idempotent).
5. Review `scout/<run>/candidates.json`. For each candidate you decide not to pursue, record why:
   `examforge registry discard <key> --reason "..."` (use `--blocked` when it is unreachable: captcha, login, 403).
   Never delete entries.
6. Hand the remaining candidates to `fetch-source` (one `source-processor` agent per candidate, in parallel).

Rules: never bypass captchas, logins or paywalls (register as blocked instead); don't download in this step.
