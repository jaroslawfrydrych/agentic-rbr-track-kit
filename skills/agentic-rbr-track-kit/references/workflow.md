# Workflow: from raw materials to a playable stage

Read this first. It says what to do, in which order, when to stop, and which project document to update. Rules live elsewhere: [mesh.md](mesh.md) (geometry), [look.md](look.md) (textures and appearance), [environments.md](environments.md) (place types), [pitfalls.md](pitfalls.md) (checks and known traps).

The method comes from one finished urban asphalt stage, called "the reference project" here.

## Every session

1. Read `docs/STAGE.md`, `docs/GAPS.md` and the newest entries of `docs/LOG.md` (at the top of its Sessions), in that order. They say what the stage is, what is open and what happened last.
2. Continue from the phase named there. Do not redo closed phases.
3. Before you stop, add a `docs/LOG.md` entry: done, checked (with results), not checked, next step.

| Document | Holds | Update when |
|---|---|---|
| `docs/STAGE.md` | the stage, target season and weather, CRS, origin, current phase | a phase starts or ends |
| `docs/ROUTE.md` | route table | the route or a surface becomes better known |
| `docs/SOURCES.md` | every source: where from, date, CRS, height system, licence | right after each download or file from the user |
| `docs/GAPS.md` | open questions, each blocking or not | a question appears or is answered |
| `knowledge/changes/`, `knowledge/specs/` | every decision, and how the stage is now; see "Decisions" below | at once, as a decision, never as a measurement |
| `docs/REVIEW.md` | differences found, and their status | every review and every in-game test |
| `docs/LOG.md` | session notes, and a Lessons section | end of session; when a method, trap or number is learned |

## Decisions: change, delta, spec

Every decision is a new **change** in `knowledge/changes/<YYYY-MM-DD>-<slug>/`: `change.md` says why and what, `delta.md` says which rules it adds, modifies or removes. When the user has accepted it and the work is done, apply the delta to the **spec** in `knowledge/specs/<topic>.md`. So the specs always say how the stage is now, and the changes say how it got there.

- Before you work on a topic, read its spec. Do not reopen a decision without new evidence.
- Never edit a spec without a change. Never rewrite an old change: make a new one.
- Formats and steps: `knowledge/README.md` in the project, made by `rbr_init.py`.
- A project that still has `docs/DECISIONS.md`: keep it as history, write new decisions here. Move an old one only when it changes.

## Rules for the whole job

- **Gate: no modelling (phase 3 onwards) of a part while `docs/GAPS.md` has an open "blocking" row for it.** Route, terrain and road rows concern everything.
- **Nothing without evidence.** No evidence means a question to the user, not a guess. Label every fact: measured / eyeballed (± how much) / unverified / user decision.
- **Model the real place, then lay the stage over it.** See "Follow the road" in [mesh.md](mesh.md).
- **One CRS, metres, one fixed origin**, all in `stage.json`.
- `sources/` is read-only once a file is in. Results go to `model/`, site-specific scripts to `tools/`.
- **Online 3D map viewers are not a geometry source.** Do not download tiles, run photogrammetry on screenshots or trace them. Google's [Map Tiles policy](https://developers.google.com/maps/documentation/tile/policies) forbids creating content that way. For other providers read the terms.
- When an earlier step changes, rerun every later step.

## Work in increments, from general to detailed

Do not build everything at once. The reference project started with the mesh and added one layer of detail at a time. That gave the best results, because the user could correct each layer before the next one stood on it.

1. **One layer at a time, over the whole stage:** ground mesh → buildings → fences and greenery → materials and verges → horizon → stage overlay → life → shadows. No facade detail while the road shape is still open. For a long stage, finish one short stretch first as a sample, then do the rest the same way.
2. **Small steps inside a layer.** One step is one thing the user can judge: the kerbs, one building group, one surface.
3. **Each step is a loop:** build → run the checks → look at the pictures yourself and fix what is plainly wrong → show the user → take in corrections → next step.
4. **Corrections come before new detail.** Write each one in `docs/REVIEW.md`, fix it, and show the same view again.

### Pictures for the user

Send them during the work, without being asked, not only at the end of a phase. In the reference project this was what helped the user most.

- After every visible step, show 2–4 pictures in the chat. If your tool cannot show images, give the full file paths.
- From the first mesh on: `rbr_scene --no-stage`, then `rbr_view`. Textures and objects are not needed; `--every` and `--at` need the draft line (`rbr_line`), `--cam` does not.
- Keep the same few cameras for the whole project, so that changes are easy to see. Add a close view of what you just changed.
- Send separate files of 1600 × 900, not a collage [user decision, one site].
- After a correction show before and after. `rbr_view` overwrites pictures of the same name, so copy the old ones first. Where a photo or video frame exists, put it beside the model with `rbr_contact_sheet`.
- With each set write one or two lines: what is new, what is still a placeholder, what you want the user to judge.
- Go on with work that does not depend on the answer. Wait at the exit checks that need the user, and when a wrong guess would mean redoing the layer.

## Running scripts

Scripts are in `scripts/`. Each starts with a "Usage:" text: read it before the first run. They find the project through `stage.json` in the current folder or a parent, or through `RBR_STAGE`. Most run in the Python virtual environment; those that build, export or render the scene run in Blender. Never let two processes write the same `.blend`.

Core order, once the data is ready:

```
rbr_ground_points -> rbr_classes -> rbr_kerb_steps -> rbr_mesh
  -> your tools/ scripts (write model/objects_*.npz)
  -> rbr_textures -> rbr_grip -> rbr_surface -> rbr_backdrop -> rbr_scatter
  -> rbr_line -> rbr_collision_objects -> rbr_check_walls -> rbr_scene
  -> checks -> rbr_export --trial -> rbr_shadows (last) -> rbr_export
```

To see the pipeline run without any data, use `scripts/rbr_demo.py` with a new folder. That stage is invented: it proves the tools run, not that a stage looks right.

---

## Phase 0. Setup
**Goal:** a project folder that any agent can pick up.
**Inputs:** name and location of the stage; Blender 5.3.x with RBR Track Exporter 1.0.0-rc.8 ([installation](https://richardburnsrally.github.io/blender-track-exporter/installation.html)).

1. Check free disk space, the Python environment, Blender and the add-on.
2. Run `rbr_init.py` to create `stage.json`, `docs/`, `sources/`, `model/` and `tools/`.
3. Fill in `stage.json`: `name`, `epsg` (a metric projected CRS for the place), `origin` (a round point near the middle, in that CRS), `bounds` as `[Emin, Nmin, Emax, Nmax]`, and `surfaces` if the default classes are not enough. Track id and country can wait until phase 7.
4. Ask which computer has RBR. It is not needed for modelling, but it is for the final test.

**Exit check:** `rbr_config.py` prints the configuration without an error.
**Update:** `STAGE.md`, `LOG.md`.

## Phase 1. Materials and one batch of questions
**Goal:** know enough that modelling will not start on guesses.
**Inputs:** the user's knowledge, onboard video, photos, public map data.

1. Ask early, in **one batch**, only what you cannot find yourself:
   - real stage or free design; if real, which year and version, how many laps, start, finish, direction, a route plan. Keep driven length and unique road length apart;
   - onboard video, best from several separate runs with a camera fixed to the car;
   - close photos of surfaces, edges, gates, buildings, stage furniture;
   - where bumps, holes and repairs are, and what has changed since;
   - season and weather, and how the people in the material are dressed;
   - spectators, flags and safety marshals: where the onboards and photos show them ("People" in [course-objects.md](course-objects.md)).
2. Collect public data yourself: orthophoto and LiDAR closest to the target date, road edges, building models. Helpers: `rbr_wms_tiles`, `rbr_lidar_find`, `rbr_ortho_reproject`.
3. Read CRS and height system from **each** file; never assume them.
4. Check year and route version of every video and photo. One venue is often used in several layouts.
5. Draw the driven line on the orthophoto and ask the user to confirm it. Save it as `sources/route/line.csv` (header `E,N`, start to finish).
6. Check that the orthophoto covers the line with `rbr_coverage`, and check the LiDAR area separately. `rbr_lidar_raster` gives a quick height picture; purple means no points.
7. Mark each open question blocking or not. **Normally blocking:** confirmed route, orthophoto and height data for the whole area, road edges, surfaces, known bumps. **Can wait:** tyres, tapes, exact start and finish furniture, facade detail.

**Exit check:** no open row in `GAPS.md` that blocks roads or terrain; the route is confirmed by the user.
**Update:** `SOURCES.md` (one row per file), `GAPS.md`, `knowledge/`.

## Phase 2. Route table
**Goal:** one common key for work and comparison.
**Inputs:** confirmed line, onboard, orthophoto, height data.

1. Every few seconds of driving, or wherever something changes, note: distance, onboard time, place, surface, width, objects, certainty.
2. Run `rbr_ground_points`, then `rbr_profile` for the height profile.
3. Run `rbr_shake` on suitable onboards to find **candidates** for bumps. Whether a candidate becomes geometry is decided by "Bumps" in [mesh.md](mesh.md).

**Exit check:** no stretch without a surface and a width; unknowns are in `GAPS.md`.
**Update:** `ROUTE.md`, `GAPS.md`.

## Phase 3. Roads and terrain
**Goal:** one continuous ground mesh with correct edges, kerbs and heights.
**Inputs:** road edges, LiDAR, orthophoto. **Rules:** [mesh.md](mesh.md).

1. Draw surfaces as polygons in `sources/route/surfaces.geojson` (project EPSG; `class`, `certainty`, `source`). Later polygons win; uncovered ground is grass.
2. `rbr_ground_points` (if not done in phase 2) → `rbr_classes` → `rbr_kerb_steps` (write to `model/kerb_steps.csv`, `rbr_mesh` reads it) → `rbr_mesh`.
3. Put only proven bumps in `sources/route/bumps.csv`.
4. Show the bare mesh now, before any texture or object: road shape, kerbs and slopes are easiest to judge and cheapest to change here.
5. Compare the class raster with the orthophoto, then `rbr_check_mesh` and `rbr_mesh_stats`. "mesh OK" covers topology only: read the listed groups with a height error over 4 cm and look at each one.

**Exit check:** no holes; heights match the ground points; every large difference looked at; the user has seen pictures. Do not go on before this holds: everything later stands on this mesh.
**Update:** `ROUTE.md` (measured widths), `REVIEW.md`, `STAGE.md`.

## Phase 4. Buildings, then fences and greenery
**Goal:** everything near the road, in the right place and size.
**Inputs:** building models or LiDAR, photos, onboard.

1. Buildings: `rbr_buildings_lod2` where a CityGML model exists, otherwise simple shapes from LiDAR. Shapes come from measurement, facades from photos.
2. Set each building on the LiDAR ground. Check footprints near the route against orthophoto and LiDAR before adding steps, ramps or terraces.
3. Then fences, walls, poles, trees and hedges. Write one small script per group in `tools/`, saving `model/objects_<group>.npz`. Reuse one mesh for repeated things.

### Detail objects: own scene first, main scene after approval
For every building, fence type, tree, obstacle or other detailed object [user decision, one stage]:

1. Build it alone in a **new scene**, `model/<object>.blend`, from its own script in `tools/`. Real size, with a piece of ground and something of known size beside it. The main scene stays untouched.
2. Render it from several fixed cameras, for example [guess]: the driver's eye height at the distance of the route, close up, and the sides the route passes. Compare with photos yourself first.
3. Show the user the renders and **wait for acceptance**. Correct here, with the same cameras, as many times as needed. The user can also replace a texture file and reload this small scene.
4. Only then insert it into the main scene, from the same script, so that both versions are the same. Check position, height on the ground, overlaps and collision there, and show one picture from the road.

Keep the `.blend` inside `model/`: a copy elsewhere loses its relative texture paths and renders pink.

To compare the model with an onboard film, `rbr_film_frames.py` cuts out frames and prints the commands for the same places in the model.

**Exit check:** `rbr_check_overlap` errors fixed or explained, `LOOK` lines all looked at; pictures compared with photos.
**Update:** `REVIEW.md`, `GAPS.md`.

## Phase 5. Materials and verges
**Goal:** correct surfaces that look natural.
**Inputs:** mesh, photos, own or clearly licensed textures. **Rules:** [look.md](look.md).

1. `rbr_textures` → `rbr_grip` → `rbr_surface` → `rbr_scatter`.
2. Set exceptions in `model/materials.json`, including `physical`. Look at `model/grip.html`: each part of a texture must have the grip of what it shows ([rules](exporter.md)). Every texture needs a fallback physical material ([exporter docs](https://richardburnsrally.github.io/blender-track-exporter/physical-materials.html)).

**Exit check:** no hard line between road and grass, no visible repetition, no stretched sides; the user has seen it.
**Update:** `SOURCES.md` (texture licences), `knowledge/` (looks chosen by the user).

## Phase 6. Far surroundings
**Goal:** a complete horizon.
**Inputs:** coarse terrain, building or forest masses.

1. Run `rbr_backdrop`. Anything the car can never reach belongs to the Super Bowl; see "Super Bowl" in [mesh.md](mesh.md). Then run `rbr_scatter` again with the same options plus `--far` for loose trees past about 100 m (a dense wood goes in as strips, see [vegetation.md](vegetation.md)): each run writes all plants and tufts anew, so an option you leave out removes its result. Add `--far` to the `rbr_scatter` step in `tools/build.json` too, or the next full rebuild deletes the far trees.
2. A closed venue needs its whole boundary, including what is seen past the finish.

**Exit check:** views in all directions from several points on the route show no void and no hard end of the world.
**Update:** `REVIEW.md`.

## Phase 7. Trial export, early and often
**Goal:** find exporter problems while they are small.
**Inputs:** the scene and a working driveline.

Start as soon as the first materials exist, not after phase 6. Repeat after every **new kind** of object or material.

1. `rbr_line` → `rbr_collision_objects` → `rbr_check_walls` → `rbr_scene` → `rbr_export --trial`. The line may still be the draft from phase 1.
2. Read errors and warnings. Files may be written even when there are errors, so their presence proves nothing.
3. If the user can, load this version in the game now. One early drive shows more than many renders. Do it at least twice: after mesh and surface (light, road width, bumps, grip), and after the first plants, fences and signs (saturation, transparency, collision, and FPS with GPU % and CPU % at one fixed place).
   - On one stage the first drive came at the very end. It showed night light, glaring colours, hedges like flat fences, opaque nets and gravel without bumps. All had looked right in Blender, and each fix cost a new build, bake and export.

**Exit check:** 0 errors; each warning understood.
**Update:** `LOG.md` (result), `STAGE.md` (track id, country).

## Phase 8. Review
**Goal:** a complete list of differences **before** any fix.

Run the methods in [pitfalls.md](pitfalls.md), "Review and checks". List first, then fix, then run all checks again.

**Exit check:** every finding is fixed, accepted by the user, or moved to `GAPS.md`.
**Update:** `REVIEW.md`, `knowledge/`.

## Phase 9. Stage overlay, only with the user's consent
**Goal:** the drivable stage on top of the finished place.
**Inputs:** onboard, route table, the user's go-ahead.

1. Refine `sources/route/line.csv` into the real driven line, then `rbr_line`. Events must be in order, with the start above 0 m; the curve continues past the end of the stage ([driveline docs](https://richardburnsrally.github.io/blender-track-exporter/objects-driveline.html)).
2. Place tyres, tapes, blocks, start and finish. Position chicanes from the **road axis**. Compare every gate with a video frame, and check clearance for the car body, not only for the line.
3. Brake wall: one closed curve, entirely above ground that has collision ([fence docs](https://richardburnsrally.github.io/blender-track-exporter/objects-fences.html)). Optional input: `sources/route/walls.csv`; it must enclose the whole driven line. Its points are the hard outer edge; `rbr_scene` adds the soft zone on the inside, and the inner edge must stay inside the loop ([exporter.md](exporter.md), section 5). There is only one, so block inner short cuts with objects, but not at ticket offices, entrances and gates: there only the visible fence or gate is hard.
4. Choose each object's collision by its effect: a wall stops the car, a tyre stack moves, a hedge or bush slows ([exporter.md](exporter.md), section 6). Bushes from `rbr_scatter` get it from `rbr_collision_objects`; a hedge that is one mesh does not. Ask the user when the effect is not obvious.
5. Pacenotes: edit them in the Pacenotes panel of `rbr_preview` ([scripts.md](scripts.md#pacenotes-panel)) or in the game; the exporter docs recommend an external tool. Notes edited outside Blender survive a new export only with "Keep existing pacenotes" ([exporting](https://richardburnsrally.github.io/blender-track-exporter/exporting.html)).

**Exit check:** `rbr_check_drive` passes along the whole line; `rbr_check_walls` finds nothing, or every item left is a known decision; `rbr_export` reports the brake wall as OK; the leak check (`rbr_leak_check`, [pitfalls.md](pitfalls.md)) is done and the user decided about each opening; the user approved a top-view plan.
**Update:** `knowledge/` (consent, collision choices), `ROUTE.md`, `REVIEW.md`.

## Phase 10. Life and finish
**Goal:** a place that looks used.

1. Moving grass and bushes near the road; see "Plants" in [look.md](look.md).
2. Spectators, if wanted: the bundled people or other clearly licensed models. Take positions from the onboard; a tape alone does not prove that people stood there. Clothes, flags, safety marshals and the 5 m rule for full figures: "People" in [course-objects.md](course-objects.md). Set a minimum distance from the line and show the user the plan from above.
3. Dirt and gravel pulled onto the road where cars cut corners, only with evidence from photos or the user.
4. The standard event set, on every stage: boards, tent and marshals at time control, start and STOP, banners, tyre marks, a white E46 in the queue, feather flags, a national flag in some groups of spectators, birds ([course-objects.md](course-objects.md), "Standard event set"). On a stage that already exists, list what is missing and ask before you add or move anything.
5. Finishing checklist. These are proposals from one project's review, not proven recipes. Go through them with the user, one small step at a time:
   - **Short cuts:** find where leaving the road saves time ("Leak check" in [pitfalls.md](pitfalls.md)). Block it with something that really stood there, or agree the change on a plan first. Pavements and grass need a physics material with the right grip.
   - **Kerbs and corners:** sand and dirt along the kerbs through blending.
   - **Event furniture:** movable temporary fences, crowd barriers, road signs with collision, lamps facing the right way.
   - **People:** photographers, and marshals at chicanes.
   - **Past the finish and far away:** nothing empty after the finish; distant objects the car cannot reach belong to the always visible backdrop.
   - **Pacenotes:** `rbr_pacenote_draft` gives a first draft; grade corners by measured angle and radius, with distances between them.
   - **Replay cameras:** `rbr_cameras` makes a first set; mix trackside and high views, and check with a ray that nothing stands between camera and car.

**Exit check:** another trial export with 0 errors; drive check repeated.
**Update:** `knowledge/`, `SOURCES.md`, `REVIEW.md`.

## Phase 11. Shadows, all checks, export, game
**Goal:** a stage that has been driven.

1. `rbr_shadows`, always last: any later change to ground or objects means baking again ([shadow docs](https://richardburnsrally.github.io/blender-track-exporter/shadows.html)). Try low quality first.
2. Run all checks from phase 8 again.
3. Choose a track id not used in the target installation. Same id means conflict or overwritten files.
4. `rbr_export`, then read errors, warnings and the written INI files.
5. Install. The export makes one folder `<id>-<name>`; it belongs in the game's `Maps` folder. Ask the user before changing files of their game, and back up any INI you append to. Copy only while the game is closed: with the game open some files were locked, and the folder held a mix of two versions [game, one site].
   - **RSF installation:** the stage should appear in the "Test stages" category with no other edits.
   - **Other plugins:** append `Tracks<id>.ini` to `Tracks.ini`, and `TrackSettings<id>.ini` to `TrackSettings.ini`.
   - Source: exporter documentation, legacy "Hello World" section ([print.html](https://richardburnsrally.github.io/blender-track-exporter/print.html)).
   - "Split LBS for NGP" is on by default, and a split stage cannot load without NGP. Turn it off for an installation without NGP.
6. Ask the user to drive and report: grip, every collision type, gates, holes, shadows, fog and sky, car lights, flickering markings, objects popping in, start and finish, and the frame rate: usual and lowest, with the place. If it is low, follow [performance.md](performance.md) before you remove anything.
7. Fix, bake, export, drive again. Until then write **"not tested in the game"**.
8. Before publishing, check every licence in `SOURCES.md` and write the credits. Publishing is the user's decision.

**Exit check:** the user drove from start to finish and each finding is closed or accepted.
**Update:** `REVIEW.md` (test results), `STAGE.md` (version), `LOG.md` (Lessons).
