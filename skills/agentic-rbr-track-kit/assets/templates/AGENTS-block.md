## Richard Burns Rally stage project

This project uses the `agentic-rbr-track-kit` skill in `{{SKILL}}/`. Read its `SKILL.md` before any work on the stage.

- Start of every session: read `docs/STAGE.md`, `docs/GAPS.md` and the last entries of `docs/LOG.md`.
- Do not start modelling while `docs/GAPS.md` has an open blocking row.
- Do not invent. Label facts as measured, eyeballed, unverified or user decision. No evidence means: ask.
- Every decision is a new change in `knowledge/changes/`; its delta updates `knowledge/specs/`. Read the spec of a topic before you work on it. Rules: `knowledge/README.md`.
- Build detailed objects in a scene of their own, show renders, and insert them into the main scene only after the user accepts.
- Work from general to detailed: mesh first, then one layer at a time. After every visible step show the user screenshots and fix corrections before adding detail.
- `sources/` is read-only. Results go to `model/`, site-specific scripts to `tools/`.
- `notes/*.md` holds the user's notes from the 3D preview (`rbr_preview.py`), attached pictures are the `- Image:` lines (files in `notes/images/`): look at them. When the user asks, carry out the `open` ones, change `open` to `done` and add a line `- Done: what and in which file`.
- End of every task: update `docs/LOG.md` and the document the workflow phase names.
