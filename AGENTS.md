# For agents

- **The user wants to use this kit in their project:** follow [INSTALL.md](INSTALL.md).
- **You are changing this repository:** the product is `skills/agentic-rbr-track-kit/`. Only that folder is installed, so nothing in it may depend on files outside it.

Rules for changes:

- Plain, short English. `SKILL.md` stays under 500 lines and links to `references/` one level deep.
- No data from a specific stage: no coordinates, place names, track IDs, photos, logos or textures of other authors.
- Label numbers as measured, eyeballed or unverified. Link to the exporter documentation instead of copying it.
- Scripts take site data from `stage.json` or arguments and never write to `sources/`.
- Before you finish: run the demo build from `references/scripts.md` from start to export. After a change in `rbr_mesh.py` also run `python tests/test_bumps.py`.
