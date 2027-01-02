# Scripts, files and your own tools

What each script does, which files connect them, and how to write a script for one site. The running order is in [workflow.md](workflow.md), "Running scripts". The exact options are in each script's own text: read the `Usage:` lines at the top of the file, or run it with `--help` where it has one.

- **Python** means the project's virtual environment with `scripts/requirements.txt`.
- **Blender** means `blender -b [FILE.blend] --python-exit-code 1 --python scripts/NAME.py -- OPTIONS`. Options go after `--`.
- Run everything from the project folder.

## Set-up

| Script | Purpose | Reads | Writes | Runs in |
|---|---|---|---|---|
| `rbr_init` | create or complete a project; `--check` tests the environment | templates | `stage.json`, `docs/`, `knowledge/`, folders, a block in `AGENTS.md` | Python |
| `rbr_demo` | small invented stage to try the tools | - | a new project folder | Python |
| `rbr_config` | shared project settings, imported by the others | `stage.json` | - | both |

## Data

| Script | Purpose | Reads | Writes | Runs in |
|---|---|---|---|---|
| `rbr_wms_tiles` | download map tiles from any WMS | a WMS address | images with world files | Python |
| `rbr_lidar_find` | **Poland only**: list and download LiDAR sheets and the terrain model | national services | `sources/lidar/` | Python |
| `rbr_ortho_reproject` | join orthophoto sheets in the project CRS | GeoTIFF files | one PNG with a world file | Python |
| `rbr_coverage` | does the orthophoto cover the driven line? | GeoTIFF files, `line.csv` | text, exit code | Python |
| `rbr_lidar_raster` | picture of heights above the ground | LAZ files | one PNG with a world file | Python |
| `rbr_lidar_trees` | find trees the map does not show, with heights; positions are crown tops, check them on the orthophoto | LAZ files; optional `plants.csv` | a new CSV with rows for `plants.csv` | Python |
| `rbr_ground_points` | collect ground points in one CRS | LAZ files | `model/ground.npy` | Python |
| `rbr_profile` | height profile along the line, hints for bumps | `ground.npy`, `line.csv` | CSV | Python |
| `rbr_kerb_steps` | kerb heights along surface edges | `surfaces.geojson`, `ground.npy` | CSV | Python |
| `rbr_buildings_lod2` | cut out LoD1 or LoD2 buildings | ZIP with CityGML | OBJ in local coordinates | Python |
| `rbr_shake` | bump candidates from an onboard video | video file | CSV | Python, ffmpeg |

## Model

| Script | Purpose | Reads | Writes | Runs in |
|---|---|---|---|---|
| `rbr_classes` | raster of surface classes | `surfaces.geojson` | `classes.npz`, preview PNG | Python |
| `rbr_outlines` | optional: closed areas from a picture of road edges; `--show` draws surfaces over an orthophoto | picture with world file; optional `closures.csv`, `area_classes.csv` in `sources/route/` | `model/outlines.geojson`, `model/outlines.csv` | Python |
| `rbr_mesh` | ground mesh | `classes.npz`, `ground.npy`; optional `line.csv`, `bumps.csv`, kerb CSV | `mesh.npz`, `mesh_gaps.csv` | Python, starts Blender itself |
| `rbr_textures` | draw plain textures, no photos needed | season | `model/textures/`, `model/grip_masks/` | Python |
| `rbr_grip` | which part of a ground texture has which grip (16 x 16 maps), live page with `--watch` | `grip_masks/`, `stage.json`; optional `sources/route/grip_paint.json` | `grip.json`, `grip.html`, `grip.js` | Python |
| `rbr_conditions` | optional: damp, wet and worn pictures for a stage with rain; `--off` goes back to dry only | `model/textures/`, `grip.json` | `model/textures/<state>_<age>/`, `model/conditions.json` | Python |
| `rbr_surface` | UVs, blending and colour of the ground | `mesh.npz`, `classes.npz`; optional orthophoto (brightness only) | `surface.npz`, entries in `materials.json` | Python |
| `rbr_backdrop` | distant surroundings, joined to the mesh border | `mesh.npz`; optional terrain model | `objects_backdrop.npz` | Python |
| `rbr_scatter` | place listed trees and bushes, hedges and woods from lines and polygons, far trees with `--far`, grass tufts along the verge | `mesh.npz`, `sources/route/plants.csv`, `plants.geojson`; `objects_backdrop.npz` for far trees outside the mesh | `objects_plants.npz`, `objects_plants_far.npz` | Python |
| `rbr_line` | driven line with heights and events | `line.csv`, `mesh.npz`, `stage.json` | `line.npz` | Python |
| `rbr_collision_objects` | simple collision boxes near the driven line; one per wall piece, trunk, post or rock; the group name and words in object names decide the shape or skip it. Bushes placed as instances get a thin trunk and a soft box | `objects_*.npz`, `mesh.npz`, `line.npz`, `sources/route/collision_manual.csv` if present | `collision_objects.npz`, plan PNG | Python |
| `rbr_tyre_marks` | optional: tyre marks at start, braking points and slow corners, from a computed racing path; run before `rbr_scene`, then bake with `rbr_shadows -- --skip tyre_marks` | `line.npz`, `mesh.npz`, `collision_objects.npz`, `sources/route/tyre_marks.csv` if present | `objects_tyre_marks.npz`, `model/textures/tyre_marks.png`, plan `model/tyre_marks.png` | Python |

## Scene, checks, export

| Script | Purpose | Reads | Writes | Runs in |
|---|---|---|---|---|
| `rbr_scene` | build the scene from zero | all files in `model/` | `model/stage.blend` | Blender |
| `rbr_scene_lib` | helpers for materials, collision, fences, line, weather | - | - | Blender, import only |
| `rbr_assets` | ready vehicles, rally boards, advertising stands, banners, tyre stacks, posts, arrow boards, time control boards, photocells, marshal tent, people and other course objects, see [course-objects.md](course-objects.md) | `assets/objects/` | copies in `model/textures/` | Blender, import only |
| `rbr_people` | draws the bundled spectators and officials, mesh and texture, and a light mesh of each; only needed to change them or add one. `--season summer`, `autumn` or `winter`, `--only NAME`, `--far-only` for the light meshes alone, `--out FOLDER`. The shipped winter `.png` files are refined by hand: an existing one is never overwritten | `PEOPLE` in the script | `assets/objects/person_*.npz`, `.png`, `person_*_far.npz` | Python |
| `rbr_effects` | optional: feather flags (`back`: own texture for the back) and flags waved by spectators, moved by sway; `demo` shows variants side by side, see [effects.md](effects.md) | `model/textures/flag_*.png`, else `assets/objects/` | copies in `model/textures/` | Blender, import only |
| `rbr_effect_textures` | optional: draws flag textures: `flag` (feather flag with text or logo), `bands` (flag of colour bands) | options, optional logo | a PNG file | Python |
| `rbr_shadows` | bake shadows, last; dark band at kerbs (`--kerb`, `--kerb-width`) and, if wanted, at the foot of walls (`--wall 0.55`) | `stage.blend` | `stage.blend` | Blender |
| `rbr_cameras` | optional: replay cameras for the whole line, chosen by free view of the car, or your own from a file; run after `rbr_shadows`; `--off` removes them | `stage.blend`, `sources/route/cameras.csv` if present | cameras and markers in `stage.blend`, `model/cameras.csv` | Blender |
| `rbr_export` | export, print errors, check the brake wall and the soft collisions in the result; `--trial` for a quick test; runs your `tools/export_extra.py` first, see below | `stage.blend` | `model/export/` | Blender |
| `rbr_lighten` | functions for `tools/export_extra.py`: `thin_tufts` (less grass away from the line), `merge_materials` (one material instead of identical ones) | the scene in memory | the exported copy only | Blender, import only |
| `rbr_check_export` | check a finished export: pacenotes the same as in the saved file, soft collisions at their objects | newest `track-*_?.dls` and `.trk` (all tint sets), newest `pacenotes/*.ini` or `--notes` | text, exit code | Python |
| `rbr_performance` | parts and triangles in view and collision shapes of any exported stage, to compare two stages; no FPS and no card layers, see [performance.md](performance.md) | `track-*_?.trk`, `.lbs`, `.lb2` given as a path | text | Python |
| `rbr_brake_wall` | check the brake wall of an exported stage; `rbr_scene` and `rbr_export` use it too | `*_?.col` | text, exit code | Python or Blender |
| `rbr_view` | driver views along the line, given cameras, or every replay camera with `--replay`; `--part I/N` shares the work between N processes | `stage.blend` | `model/views/` | Blender |
| `rbr_film_frames` | frames of an onboard film with their metre on the line, and the commands for the same views of the model | film, table `t_s,m` | `model/views/film_*.png` | Python, ffmpeg |
| `rbr_contact_sheet` | model and photos side by side, or a whole folder with `--each N` per sheet | pictures | one sheet | Python |
| `rbr_check_mesh` | holes, slivers, heights against LiDAR | `mesh.npz`, `ground.npy` | text, `check_heights.csv` | Python |
| `rbr_mesh_stats` | density by distance, for any scene | `.blend` or `mesh.npz` | text | Blender or Python |
| `rbr_check_drive` | move a car-sized box along the line, list what it touches | `stage.blend`, `line.npz` | text, exit code | Blender |
| `rbr_check_walls` | list visible walls, trunks, posts and rocks the car can reach that have no collision; also prints the objects skipped by name, bushes included | `objects_*.npz`, `mesh.npz`, `line.npz`, `collision_objects.npz`, `sources/route/walls.csv` if present | text, `check_walls.png`, exit code | Python |
| `rbr_check_overlap` | objects that cut into the road, float or are sunk; trees and posts inside a solid object or under a roof; `LOOK` = pairs of solid objects that cut into each other, no error; `--movable` makes a cut into a movable object an error, `--trees WORD` adds your own tree names | `stage.blend` | text, exit code | Blender |
| `rbr_check_spectators` | SPECTATOR shapes that stick out in front of the barrier: a car sliding along the fence would end the stage there | `stage.blend`, optional `sources/route/spectators.csv` | text, exit code | Blender |
| `rbr_check_foliage` | leaves, branches and other visible parts in the space of the car, along the line | `stage.blend` | text, exit code | Blender |
| `rbr_check_lines` | painted lines: asphalt below, height above the ground, distance from kerbs | `mesh.npz`, `objects_painted_lines.npz` or `--group` | text, exit code | Python |
| `rbr_leak_check` | places where the car can leave the route; first in Blender on a copy of the scene, then in Python on the file from that step | copy of `stage.blend`, `line.npz` | `model/leak_check/`: `openings.csv`, `plan.png`, `plan.svg`, close-ups | Blender, then Python |
| `rbr_weather` | checks that every weather has light values, a sky and daylight; `--fill` and `--daylight` repair a file; `--all-weathers BASE --sun-morning AZ H --sun-evening AZ H` computes 32 weathers (4 times of day x 8) from one base, none brighter than the base [guess] | exported `TrackSettings*.ini` | the same file, only with an option | Python |
| `rbr_pacenotes` | put saved pacenotes into a finished export; `--to FOLDER`. `FILE.ini --move-from OLD_LINE.npz --out NEW.ini` moves notes to a changed driving line | newest `pacenotes/*.ini` or a given file; for a move also the old and the present `line.npz` | the exported `track-*_?.dls` (all tint sets); for a move only `NEW.ini` | Python |
| `rbr_pacenote_draft` | first draft of the pacenotes from the angles of the driving line; `--pack` = numbers of your codriver pack, `--place CALL E N` = gate, bridge | `model/line.npz`, `model/classes.npz` | `model/pacenotes_draft.ini` or `--out` | Python |
| `rbr_characters` | add the game's animated people and birds to a copy of a finished export; `--places` checks the places and shows where the crew tables fit | finished export, `line.npz`, `mesh.npz`, `sources/route/characters.csv` if present, `collision_objects.npz`, `objects_*.npz` | new stage folder | Python |
| `rbr_normals` | optional: normal maps for the road textures, added to the finished export for players with RBRHUD; `--png FOLDER` only shows them, see [normal-maps.md](normal-maps.md) | finished export, `model/textures/`, `normal_maps` in `stage.json` | the same `track-*_textures.rbz` with the maps | Python |
| `rbr_zip` | pack the full export for the game PC; `--from FOLDER` packs another copy, such as the one with people | `model/export/stage` | `model/export/*_v<version>.zip` | Python |
| `rbr_install` | replace an installed stage, all or nothing, with rollback; ask the user first | NEW.zip, OLD.zip, stage folder in the game | swapped files; the old version is kept beside them | Python (standard library) |
| `rbr_build` | run a list of steps; `--list`, `--init` | `tools/build.json` | what the steps write, `model/build_logs/` | Python, starts Blender itself |
| `rbr_preview` | 3D preview in the web browser: notes, grip painting, pacenotes, build buttons; see below | `stage.json`, a copy of `stage.blend`, the last export, `model/grip.json` | `notes/*.md`, `notes/images/`, `sources/route/grip_paint.json`, `pacenotes/*.ini`, `tools/preview/` | Python, Node.js 20+, Blender |

## 3D preview and notes

`python SKILL/scripts/rbr_preview.py [PROJECT] [--port 5180] [--open]` serves the stage on `http://localhost:5180`, on this computer only. It runs until Ctrl+C, so start it in the background. Keys and views: `README.md` of the kit's repository, or the Help button.

- It copies `assets/preview/` to `tools/preview/` and replaces it on every start. Do not edit it there.
- The page never writes the `.blend`; only a Build task that the user starts does. After `rbr_scene` the page shows a button that loads the new scene.
- The fog list needs an export with noon weathers. After `rbr_export --trial` alone it can be empty: run `rbr_weather FILE --fill` [measured on the demo].
- The brake wall is drawn above the ground to be visible. In the export it is flat at height 0, see [exporter.md](exporter.md), section 5.
- Layers follow the names of collections. Put road markings in `painted_lines` and soft collisions that guard short cuts in `shortcut_zones` (`lib.soft_collision(..., coll='shortcut_zones')`): each gets its own checkbox. Without such objects the checkbox is hidden.
- Run on macOS only so far; Windows and Linux are unverified.

**Notes.** One file per session, `notes/<date>_<n>.md`. Each note has a heading `## <n> · open` or `· done`, the place in local coordinates and in the project CRS, metres from the start, the side of the driveline, the object under the click, and the text after `>`. Pictures that the user pasted or attached are files in `notes/images/`, one line `- Image: ![screenshot](images/<file>)` each. When the user asks you to do the notes:

1. Read every note marked `open`, open each of its images, and look at the place before you change anything. The object name is what the click hit, not always what the user means.
2. Make the change in the source data or script, not in the `.blend`: the next `rbr_scene` would remove it.
3. Change `open` to `done` in the heading and add `- Done: what and in which file`. Leave the user's text as it is.
4. A note you cannot do stays `open`, with your question to the user.

### Surfaces panel

The user paints cells of the 16 x 16 grip maps. The page saves only the painted cells to `sources/route/grip_paint.json`; the format is in the docstring of `rbr_grip.py`. `rbr_grip` puts them on top of the maps, then the scene and the export must run again. The panel needs `model/grip.json`. A painted cell belongs to the texture, so it repeats everywhere that texture is used: for one place on the road use another texture or class.

### Pacenotes panel

- It opens the newest `pacenotes/*.ini` or, without one, the notes of the last export. No export yet: no notes. Each save is a new file in the format of the NGPCarMenu plugin, see [post-export.md](post-export.md).
- Start, splits, finish and end of stage come from the driveline and cannot be moved here.
- The next export takes the newest file. For the notes alone use the task *Pacenotes only*.
- The built-in list knows only the common calls. For all calls of a codriver the **user** copies the text files of the Pacenote plugin pack from their own game. Never add a pack to the kit or to a published project: it belongs to its author. New projects have `pacenotes/codrivers/` in `.gitignore`; add that line in an older one.

```
pacenotes/codrivers/<any name>/config/packages/     Descriptive.ini, Extended.ini, corners/...
pacenotes/codrivers/<any name>/language/packages/   strings.ini, corners/strings.ini, ...
```

Keep the subfolders as they are in the pack; sounds are not needed. Start the preview again and choose the name under Codriver. A number that no list knows is shown as unknown and is kept when you save.

### Build panel and `tools/build.json`

The buttons are the tasks of `tools/build.json`. `rbr_init` and `rbr_demo` write the default file; in an older project run `rbr_build.py --init`. Without the file the panel has only Refresh. A file made before `rbr_check_export` existed does not have that step: after every `rbr_pacenotes` step add `"python rbr_check_export"`, with the same export folder if that step names one.

- **Add the site scripts of the project** in the right place, for example `"python tools/posts.py"` before `"python rbr_collision_objects"`. The default tasks do not know them. Compare the list with what you really ran, before the user presses a button.
- A step is `python NAME OPTIONS` or `blender NAME OPTIONS`. NAME is a script of the kit without `.py`, or a path in the project. No shell.
- Set `"changes_scene": true` for every task that writes the `.blend`: the page then asks first.
- A failed step stops the task. A script with `check` in its name only warns; for your own script with another name write `check` first: `"check python tools/walls.py"`. Read the texts in `model/build_logs/<task>/`.
- `python SKILL/scripts/rbr_build.py TASK` runs the same task without the page. `zip` needs `--version X.Y.Z` and refuses the trial export.
- The default tasks: `full`, `scene` (without terrain), `export`, `trial`, `pacenotes`, `zip`.

## Try it without data

`rbr_demo` writes an invented stage of about 700 m. Use it to prove that the environment works, before any real data exists:

```
python SKILL/scripts/rbr_demo.py NEW_EMPTY_FOLDER
cd NEW_EMPTY_FOLDER
python SKILL/scripts/rbr_classes.py
python SKILL/scripts/rbr_mesh.py
python SKILL/scripts/rbr_check_mesh.py
```

The last command must end with exit code 0 and show 0 for every defect. If not, solve that first.

`SKILL` is the skill folder. Ground points are already in the demo. Then run, in this order: `rbr_textures`, `rbr_grip`, `rbr_surface`, `rbr_backdrop`, `rbr_scatter --tufts`, `rbr_line`, `rbr_collision_objects`, `rbr_check_walls`, and in Blender `rbr_scene`, `rbr_check_drive`, `rbr_check_overlap`, `rbr_check_foliage`, `rbr_export --trial`, `rbr_shadows`, `rbr_export --trial`, `rbr_view`; last in Python `rbr_weather FILE --fill` on the exported `TrackSettings` file. This chain was run on a new demo folder on 2026-12-29, with all bundled objects, with 0 export errors and 0 warnings; the project folder grew to about 160 MB [measured]. With `rbr_grip` in the chain it was run again on 2026-12-30, without the bundled objects: 0 errors, 0 warnings, and the maps are in the exported `.mat` file [measured]. The same day it was run with the soft brake wall: 0 errors, 0 warnings, all 477 pairs of the wall right [measured]. The whole chain was also run that day with all bundled objects, including the countdown boards: 0 errors, 0 warnings [measured]. On 2026-12-30 the 3D preview was opened on such a demo on macOS: views, layers, brake wall and notes worked [measured]. The demo has no buildings, tapes, spectators or replay cameras, so those layers were not tried there. The same day the chain ran up to the second trial export on a demo with a hedge line, two woods and `rbr_scatter --tufts --far 50`, with far trees on the mesh: 0 errors, 0 warnings [measured, not tested in the game]. The same day the tasks `full`, `scene`, `export`, `trial`, `pacenotes` and `zip` ran on demo folders on macOS; a painted cell was in the exported `.mat` and the edited notes were in the `.dls` [measured, not tested in the game]. On 2027-01-02 the tasks `full` and `trial` ran on macOS with all bundled objects and the flags of `rbr_effects`: 0 errors, 0 warnings [measured, not tested in the game]. The same day both tasks ran again after the cars were redrawn, including `estate_silver`; `full` ends with exit code 1 there, only because of two hanging banners, and `rbr_check_overlap --ignore banner_` shows 0 problems [measured]. After `rbr_demo` you can run the whole chain up to the shadows with one command: `rbr_build.py full`. To see all bundled objects there, write `import rbr_assets as A; A.demo(lib, ground)` into `tools/scene_extra.py` before `rbr_scene`, and run `rbr_check_overlap` with `--ignore banner_`.

`--trial` exports with the temporary id 9999 to `model/export/trial`. Never publish that package.

## Data contract

Scripts talk only through files. If your file follows this contract, every later step accepts it.

Local coordinates: X = E - origin E, Y = N - origin N, Z = height, in metres. Files in `sources/route/` use the project CRS, files in `model/` use local coordinates.

### You draw or write

| File | Content |
|---|---|
| `stage.json` | `name`, `epsg`, `origin`, `bounds` [Emin, Nmin, Emax, Nmax]; optional `track_id`, `country`, `raster_res` (pixels per metre, default 10), `surfaces`, `grip`, `grip_fallback` (grip outside the maps, per texture), `grip_wear` (which textures get dirtier with age), `grip_about` (descriptions for the Surfaces view), `season` (`summer`, `autumn`, `winter` or `snow`, default `summer`; textures, plants and the clothes of people), `clothes` (same values, only for people, when the material shows other clothes than the season suggests), `stage`, `mesh` (settings listed as `OPT` in `rbr_mesh.py`), `preview`, `weather`, `package` (see below) |
| `sources/route/surfaces.geojson` | polygons with `class`, `certainty`, `source`; later ones win, uncovered ground is grass |
| `sources/route/line.csv` | header `E,N`; the driven line from start to finish |
| `sources/route/bumps.csv` | optional; `E,N,height_m,length_m,width_m,source` |
| `sources/route/walls.csv` | optional; `E,N`, the hard outer edge of the brake wall, in any direction; it must enclose the whole driven line, or `rbr_check_walls` stops |
| `sources/route/collision_manual.csv` | optional; `E,N,length,width,height,rotation,kind`: your own collision shapes. Metres, degrees counter-clockwise from east, height above the ground up to 4 m. `kind`: `METAL_BARRIER`, `TREE`, `METAL_POLE`, or `SOFT` (an unrotated box, `width` is its side) |
| `sources/route/plants.csv` | optional; `E,N,kind,height_m,source`; kinds are listed in `rbr_scatter.py` |
| `sources/route/plants.geojson` | optional; lines (hedge, tree row) and polygons (wood, undergrowth) with `kind`, `height_m`, `spacing` in metres, `source`; project EPSG |
| `sources/route/grip_paint.json` | optional; grip cells painted by hand, written by the Surfaces panel of `rbr_preview` |
| `pacenotes/*.ini` | optional; saved pacenotes, the newest one goes into the export |
| `tools/build.json` | tasks of `rbr_build` and of the Build panel: `label`, `about`, `group` (`scene` or `game`), `changes_scene`, `steps` |
| `model/grip_masks/NAME.png` | for your own ground picture that shows two surfaces: black = first, green = dirty middle, red = second. Save it after the texture. `rbr_textures` writes the masks of its own textures. The three names go to `stage.json`: `"grip": {"NAME": [first, middle, second]}`, or an object with more options: `{"names": [...], "strips": 4, "repeat": true, "quarters": true, "from": "picture"}` (docstring of `rbr_grip.py`) |
| `model/materials.json` | exceptions for materials, see below; `rbr_surface` adds entries for the ground |

Optional settings of `stage.json` for the tools after the scene:

```json
"preview": {"objects": {"oak_*": "plants"}, "collections": {"houses": "buildings"}},
"weather": {"range": {"crisp_clear": [40, 2500]}, "fog": {"e": [0.66, 0.58, 0.54]}},
"package": {"readme": "docs/README.txt", "files": ["docs/splash.dds"], "tracks": {"Length": "5.38", "Author": "Name"}}
```

- `preview`: layers of the 3D preview for a scene with its own names. Objects win over collections, the first match counts. A wrong layer name prints the list.
- `weather`: only for `rbr_weather --all-weathers`: fog start and end in metres for a weather, colour factors for a time of day (`m`, `n`, `e`, `night`).
- `normal_maps`: folder of the pictures and settings of each road texture for `rbr_normals`; `{}` is enough for the textures of the kit. Keys: [normal-maps.md](normal-maps.md).
- `package`: what `rbr_zip` adds to the copy in the zip. `{version}` in the readme is replaced. `tracks` are values for `Tracks<ID>.ini`.

Default surface classes: `grass`, `asphalt`, `concrete`, `paving`, `pavement`, `gravel`, `dirt`. Add or change one in `stage.json`. An entry replaces the whole class, so always give all three keys, with a code that no other class uses:

```json
"surfaces": {"setts": {"code": 7, "physical": "SETT_DRY", "driven": true}}
```

### Scripts write

| File | Arrays |
|---|---|
| `model/ground.npy` | float32, N×3 ground points |
| `model/classes.npz` | `cls` uint8 raster: row 0 is north, a cell is 1/`raster_res` m, the corner is Emin, Nmax |
| `model/mesh.npz` | `V` (n,3), `F` (m,3) counter-clockwise from above, `cls` (m), `dist` (m) = metres from the driven area, `kerb` (m): 0 no, 1 side, 2 top; `names`, `codes` of the classes |
| `model/grip.json` | texture name -> regions: `box` [u0, v0, u1, v1], `repeat_x`, `repeat_y`, and `new`, `normal`, `worn`: 16 rows of 16 dry material names, row 0 at the bottom |
| `model/line.npz` | `P` (k,3), `d` (k) distance, `start`, `finish`, `stop` |
| `model/surface.npz` | `uv` (m,3,2), `uv2` (m,3,2), `color` (m,3,4) linear, alpha = share of Texture 2, `mat` (m), `materials` |
| `model/objects_<group>.npz` | `V`, `F`, `uv` (m,3,2), `color` (m,3,3), `mat` (m), `materials`, `obj` (m), `names` |
| the same, optional | `sway` (n,3): amplitude, frequency, phase per vertex, for `OBJECT_BLOCK` materials; without it the object stands still |
| the same, for copies | `inst` (k,6): index in `protos`, x, y, z, rotation, scale; `protos`: names of the copied objects |
| `model/collision_objects.npz` | `boxes` (k,8): x, y, z of the bottom, length, width, height, rotation, kind; `soft` (j,5): x, y, z, radius, height; `bushes` (i,5): x, y, z of the ground, half side of the soft box, height; `rbr_scene` makes a trunk and a soft box from each; `kinds`: optional physics names, `kind` is the index. Written anew on every run: put your own shapes in `collision_manual.csv` |

- `m` is the number of triangles. Arrays with (m,3,...) hold one value for each triangle corner.
- Rotations are in radians about Z.
- Ground materials are named `<class>.<variant>_<near|any|far>`, for example `asphalt.old_near`.
- `obj` says to which object a triangle belongs, as an index in `names`.
- `rbr_scene` takes every `objects_*.npz` it finds. Delete the files of groups you no longer want.
- `mesh.npz` and `surface.npz` must have the same number of triangles. After a new mesh, run the surface step again.

`model/materials.json` maps a name to settings. An entry can use the full material name, the name without `_near`, or only the class. The most exact entry wins:

```json
{"asphalt": {"texture": "asphalt.png", "physical": "TARMAC_FINE_CLEAN_DRY"},
 "hedge": {"texture": "hedge.png", "alpha": true, "type": "OBJECT_BLOCK", "block": "NEAR"}}
```

`physical` different from the class in `stage.json` gives one grip everywhere on that material and switches its 16 x 16 maps off. `type`: a mesh type of the RBR Shader. `block`: `NEAR`, `ANY`, `FAR` or `BOTH`. `clamp`: true turns `V Clamp` on, for pictures of plants. `texture2` is the blended second texture. What is missing gets a default: ground uses `<class>.png`, and `<class>_<variant>.png` as Texture 2 if it exists; objects use the material name without `_near`, `_any` or `_far`, so `post_near` uses `post.png`. If that file does not exist you get a plain colour, and `rbr_scene` prints its name. A file that `materials.json` names must exist, or `rbr_scene` stops. `rbr_surface` writes such entries, so run `rbr_textures` too.

## Site scripts in `tools/`

The kit does not know your buildings, fences and gates. Write one small script per group in the project's `tools/`. Keep the kit's scripts unchanged, so that the kit can be updated.

- Docstring first, with a `Usage:` line, what it reads and what it writes.
- Name it after the group. Never use the name of a Python module.
- Settings come from `rbr_config`. Positions come from a source file or a clearly labelled list, with the source and certainty of each value.
- Read from `sources/` and `model/`. Write only to `model/`.
- Stop with a clear message on missing input or NaN.
- Use a fixed random seed for each group.
- Building it twice must give the same result.

A complete small example, posts along a hand-made list:

```python
"""Posts on the ground. Usage: python tools/posts.py   Reads sources/route/posts.csv (E,N,source), writes model/objects_posts.npz."""
import csv, sys
sys.path.insert(0, 'PATH/TO/SKILL/scripts')
import numpy as np
from rbr_config import load
from rbr_check_mesh import height_or_stop

cfg = load()
rows = list(csv.DictReader(open(cfg.path('sources/route/posts.csv'), encoding='utf-8')))
if not rows: sys.exit('posts.csv is empty')
xy = np.array([[float(r['E']), float(r['N'])] for r in rows]) - cfg.origin
mesh = np.load(cfg.path('model/mesh.npz'))
z = height_or_stop(mesh['V'], mesh['F'], xy, 'posts')

s, h = .05, 1.0   # half width and height in metres: replace with measured values
V = np.array([[x, y, k] for k in (0, h) for x, y in ((-s, -s), (s, -s), (s, s), (-s, s))], 'float32')
F = np.array([t for a in range(4) for b in [(a+1) % 4] for t in ((a, b, b+4), (a, b+4, a+4))] + [(4, 5, 6), (4, 6, 7)], 'int32')
m = len(F)
uv = np.zeros((m, 3, 2), 'float32'); uv[:, 1, 0] = uv[:, 2, :] = 1
np.savez_compressed(cfg.path('model/objects_posts.npz'), V=V, F=F, uv=uv, color=np.full((m, 3, 3), .6, 'float32'),
    mat=np.zeros(m, int), materials=np.array(['post_near']), obj=np.zeros(m, int), names=np.array(['post']), protos=np.array(['post']),
    inst=np.c_[np.zeros(len(xy)), xy, z, np.zeros(len(xy)), np.ones(len(xy))])
print(len(xy), 'posts')
```

Then run `rbr_scene` again. Collision for the posts is a separate step: `rbr_collision_objects`, or your own rows in `sources/route/collision_manual.csv`.

### Things that are not a mesh

Fences drawn by the game, tape, movable tyres, spectators and weather cannot go through `objects_*.npz`. Put them in `tools/scene_extra.py`. `rbr_scene` runs this file before it saves and gives it these names: `lib` (`rbr_scene_lib`), `cfg`, `sc` (scene), `ob` and `ground` (the ground), `line`, `stage`, `np`, `bpy`. Read the function list in `rbr_scene_lib.py` before writing your own. Parked vehicles, rally boards, banners, tyre stacks, site fence and posts are ready in `rbr_assets`.

Heavy work with OpenCV or SciPy belongs in a normal Python script that writes a file. `scene_extra.py` then only reads that file.

### Changes only for the export

`rbr_export` runs `tools/export_extra.py`, if it exists, on the scene in memory right before the export. `stage.blend` stays as it is. Names: `lib`, `cfg`, `sc`, `line`, `out`, `trial`, `np`, `bpy`. Use it to make the game copy lighter:

```python
from rbr_lighten import merge_materials, thin_tufts
thin_tufts('tufts_', line['P']); merge_materials()
```

## After a change

| You changed | Run again |
|---|---|
| `surfaces.geojson`, ground points, bumps | everything from `rbr_classes`, including surface, scatter and backdrop |
| `line.csv` | first copy the old `model/line.npz` if you have pacenotes (`rbr_pacenotes --move-from`); then everything from `rbr_mesh`: the line decides which roads count as used, and so the mesh density |
| one object group | its script, collision, scene, overlap and drive checks, shadows |
| `materials.json` | scene, shadows |
| the picture of a ground texture | `rbr_grip`, scene, shadows, export |
| `grip_paint.json` | `rbr_grip`, scene, shadows, export (tasks `scene`, then `export`) |
| pacenotes only | `rbr_pacenotes`; then `rbr_characters` and `rbr_normals` again if you use them |
| `normal_maps` in `stage.json` | `rbr_normals` |
| the picture of another texture | export; the scene too if transparency was added or removed |
| `physical` or `grip` names in `stage.json` | `rbr_grip`, `rbr_surface`, scene, shadows, export |
| weather in `scene_extra.py` | scene, shadows, export |
