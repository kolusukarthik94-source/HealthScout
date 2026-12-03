---
description: Maintain a GitHub repo's structure - clear headings, short explanations, consistent emojis, valid links, and removal of proven-unused files. Use when the user wants a repo more structured or documented.
agent: build
---

Audit and tidy the repository structure and documentation.

- Read README.md, CONTRIBUTING.md, SETUP.md, CHANGELOG.md and docs/ before changing anything.
- Give every major section a clear heading and a one-line explanation of why that section matters. Use one consistent emoji per major heading (overview, contents, screenshots, setup, workflow, access, limits, configuration, tests, docs, contributing, license). Keep emojis in headings and simple lists only, never in code, tables or technical prose.
- Check every relative link with a script and fix or replace broken targets with the closest real document. Do not invent files to satisfy a link.
- Preserve all technical facts, caveats, licences and source attributions. Shorten repetition instead of restating it.
- Remove a file only when no code, test, config, workflow, script or document references it, and when byte-identical duplicates exist elsewhere. Never remove secrets, licences, data fixtures, referenced screenshots or audit records.
- Run the repository's test suite and syntax check before committing.
- Commit in small logical groups. Push each commit separately to origin/main. Never force-push.
- End with a short summary of what changed, what was skipped and any remaining risk.

Target: $ARGUMENTS
