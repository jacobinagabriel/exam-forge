---
name: fetch-source
description: Create data/sources/<slug>/ for a registry candidate, download its files into raw/ and record them in source.yaml. Use after scout-sources, or when the user gives a URL of a past exam.
---

# Fetch a source

1. Check the registry first: `examforge registry check <url>`. If it is `discarded` or `blocked`, stop and report
   the reason. If it already has a `slug`, the source exists.
2. Choose a slug: `<board>-<year>-<organization>-<role>`, lowercase ASCII with dashes.
3. `examforge source new <slug> --board ... --organization ... --year ... --role ... --title ... --url <page url>`
   This creates `source.yaml`, `raw/`, the extractor skeleton `extract_<slug>.py`, and links the registry entry.
4. Find the direct file URLs (questions booklet, answer key — the right version/role) on the page, then for each:
   `examforge source fetch <slug> <file url> --name questions.pdf --role questions`
   `examforge source fetch <slug> <file url> --name answer_key.pdf --role answer_key`
   Use `--any` for non-PDF files (HTML question banks, images). Raw files are never edited afterwards.
5. If a download fails because of a captcha, login or 403:
   `examforge registry discard <key> --blocked --reason "captcha on download"`.
   If the file is useless (image-only scan, wrong role, no answer key anywhere):
   `examforge registry discard <key> --reason "..."` and remove nothing else.
6. Continue with `write-extractor`.
