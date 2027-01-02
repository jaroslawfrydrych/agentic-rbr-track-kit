---
name: agentic-rbr-track-kit
description: Build a drivable, realistic Richard Burns Rally (RBR, RallySimFans/RSF) stage in Blender with the RBR Track Exporter, from raw data (maps, orthophoto, LiDAR, onboard video, photos) to an in-game test. Use for any work on an RBR stage or track - planning, finding data, terrain and road mesh, textures, materials and physics, driveline, collisions, fences, shadows, export, review - on tarmac, gravel, snow or mixed, in a city or the countryside. Also use when the user asks to install, add or set up agentic-rbr-track-kit in a project.
license: GPL-3.0-or-later
compatibility: Needs Python 3.10+, Blender 5.3.x and the RBR Track Exporter 1.0.0-rc.8 add-on. Richard Burns Rally (Windows) is needed only for the in-game test. Node.js 20+ with npm is optional, for the 3D preview.
metadata:
  based-on: https://richardburnsrally.github.io/blender-track-exporter/introduction.html
---

# Agentic RBR track kit

Rules, workflow and scripts for building the user's own RBR stage. It builds on the official [RBR Track Exporter documentation](https://richardburnsrally.github.io/blender-track-exporter/introduction.html). That documentation is the authority on the exporter; this kit adds the way from real-world data to a finished scene.

Paths such as `scripts/` and `references/` are relative to this folder. Project paths (`docs/`, `sources/`, `model/`, `tools/`) are relative to the user's project.

## First use in a project

If the project has no `stage.json`:

1. Run `python3 <this folder>/scripts/rbr_init.py <project> --name Stage_Name`. It creates folders, `docs/*.md`, `knowledge/`, `stage.json` and a block in `AGENTS.md`. It never overwrites the user's files.
2. Create the environment: `uv venv .venv && uv pip install -p .venv -r <this folder>/scripts/requirements.txt`. Without `uv`: `python3 -m venv .venv`, then `.venv/bin/pip install -r …` (Windows: `.venv\Scripts\pip`).
3. Run `rbr_init.py --check` with the Python from `.venv`. Fix what is missing. Ask the user before you install Blender or the add-on; steps are in [exporter.md](references/exporter.md).
4. Prove the tools work before real data exists: [scripts.md](references/scripts.md) shows how to build the synthetic demo stage.
5. Start phase 0 of [workflow.md](references/workflow.md): ask the user about place, route, season, surfaces and what matters most.

If `stage.json` exists: read `docs/STAGE.md`, `docs/GAPS.md` and the latest entries in `docs/LOG.md`, then continue from there. If `notes/*.md` has notes marked `open`, tell the user how many: they come from the 3D preview. If the stage already has its route objects, compare them once with "Standard event set" in [course-objects.md](references/course-objects.md), and propose what is missing.

## Which file to read

| Task | Read |
|---|---|
| Order of work, gates, which document to update | [workflow.md](references/workflow.md) |
| A decision was made or is needed: change, delta, spec | [workflow.md](references/workflow.md), "Decisions" |
| A building, fence, tree, obstacle or other detailed object | [workflow.md](references/workflow.md), "Detail objects" |
| Finding and downloading maps, ortho, LiDAR, buildings | [data-sources.md](references/data-sources.md) |
| Terrain, road, kerbs, small bridges, density, near/any/far split | [mesh.md](references/mesh.md) |
| Textures, colour, wear, plants, realism | [look.md](references/look.md) |
| Near, mid and far objects, low poly models, texture problems at a distance | [lod.md](references/lod.md) |
| Low frame rate, how fast stages are built, how to test for the cause | [performance.md](references/performance.md) |
| Grass, bushes, hedges, trees, woods, far tree lines: before planting | [vegetation.md](references/vegetation.md) |
| Invisible walls that hide a part of the stage | [clipping-planes.md](references/clipping-planes.md) |
| Standard event set, start, finish, boards, movable objects, banners, tyres, tyre marks, people | [course-objects.md](references/course-objects.md) |
| Animated characters, pacenotes, replay cameras: added after the export | [post-export.md](references/post-export.md) |
| City, countryside, tarmac, gravel, snow | [environments.md](references/environments.md) |
| Materials, physics, driveline, collisions, export, in-game test | [exporter.md](references/exporter.md) |
| Relief on the road in headlights and low sun (RBRHUD normal maps) | [normal-maps.md](references/normal-maps.md) |
| Waving flags, feather flags, birds on the road: how and where to put them; what is known about smoke | [effects.md](references/effects.md) |
| Baking shadows (last step) | [shadows.md](references/shadows.md) |
| Official sample stages and how to learn from them | [samples.md](references/samples.md) |
| What each script does, inputs, outputs, order | [scripts.md](references/scripts.md) |
| The user wants to see the stage in a browser, or left notes in `notes/` | [scripts.md](references/scripts.md), "3D preview and notes" |
| Something looks wrong or fails | [pitfalls.md](references/pitfalls.md) |

Read only what the task needs.

## Rules that always apply

1. **Collect first, model later.** No modelling of a part while `docs/GAPS.md` has an open blocking row for it.
2. **Do not invent.** Bumps, repairs, kerbs, widths and objects come from evidence. Label each fact: measured, eyeballed, unverified or user decision. No evidence means a question to the user, asked in a batch.
3. **The mesh follows the real road, not the driving line.** Tyres, barriers and tape are an overlay on real asphalt, gravel or grass.
4. **Dense where the car drives, sparse far away.** One continuous welded surface: no gaps, no overlaps, no T-junctions.
5. **One coordinate system in metres**, with a local origin near the stage. Reproject every source before you overlay it. Check alignment with a known point.
6. **Respect licences.** Use open data and the user's own material, and record the origin in `docs/SOURCES.md`. Do not extract geometry from Google 3D Tiles or other services that forbid it. Do not copy meshes or textures from other people's stages. The bundled objects in `assets/objects/` have their own notes, see [course-objects.md](references/course-objects.md).
7. **One season, one light, one weather** across ground, plants, sky, shadows and the clothes of people.
8. **Avoid the generated look.** No visible tiling, no rows of identical trees, no uniform clean surfaces, no perfect straight edges where reality has none.
9. **Physics is separate from looks.** Grip follows the picture in a 16 x 16 map per texture; rules in [exporter.md](references/exporter.md), section 3. A correct picture with a wrong physical material or missing collision is not finished.
10. **`sources/` is read-only. Results in `model/` must be reproducible** by running scripts again. Site-specific code goes to the project's `tools/`, not into this folder.
11. **Shadows last.** Any later change of geometry means baking again.
12. **Report honestly.** "Exported" is not "tested in game". Say which checks ran, with numbers.
13. **Write it down.** At the end of every task update `docs/LOG.md` and the document the phase names. A lesson that will matter again goes to `Lessons` in `docs/LOG.md`. Every decision is a new change in `knowledge/changes/`, and its delta updates `knowledge/specs/`.

14. **From general to detailed, in small steps.** Mesh first, then one layer of detail at a time. Never build everything at once. Fix the user's corrections before you add more.
15. **Show pictures all the time.** After every visible step send the user a few screenshots, unasked, and say what to look at. See "Work in increments" in [workflow.md](references/workflow.md). Once `model/stage.blend` exists, also offer the 3D preview: `rbr_preview.py`.

16. **Every stage gets the standard event set:** rally boards, staffed time control, start and STOP, animated marshals, banners, tyre marks and a white E46 in the queue. Evidence and the user's decisions come first. Spectators stand where onboards and photos show them; rules for their clothes, flags, safety marshals and detail are under "People" there. See [course-objects.md](references/course-objects.md).
17. **Detailed objects get their own scene first.** Show renders, wait for the user's acceptance, then insert into the main scene.

## Done means

- Exported without errors, all automatic checks pass, and the results are in `docs/REVIEW.md`.
- The review of differences from reality has no open row that the user cares about.
- The user drove the whole stage in RBR: start, splits, finish, call for help, wall contact, no holes, no invisible walls.
- Licence credits from `docs/SOURCES.md` ship with the stage.

Without the last in-game test the stage is "exported, unverified in game".
