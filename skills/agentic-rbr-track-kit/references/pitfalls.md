# Pitfalls and checks

## Review and checks
Method: make the **whole list of differences** first, in `docs/REVIEW.md`; then fix; then run everything again. Percentages below are results of one site, not pass marks.

| Check | Tool | What to look for |
|---|---|---|
| Onboard and photos | `rbr_view`, `rbr_contact_sheet` | same place and direction side by side, every few seconds of the route |
| Map edges | own overlay | model edges against map edges near the route, both ways |
| Heights | `rbr_check_mesh` | mesh against LiDAR ground points; places without points separately |
| Mesh | `rbr_check_mesh`, `rbr_mesh_stats` | holes, edges with more than 2 faces, densities ([mesh.md](mesh.md)) |
| Overlap | `rbr_check_overlap` | fence on the road, tree in a wall or under a roof; pairs of solid objects that cut into each other are `LOOK` lines, judge them by eye |
| Drive-through | `rbr_check_drive` | the car body along the whole line against all collision |
| Plants in the way | `rbr_check_foliage` | visible leaves in the space of the car; transparent parts are ignored |
| Missing collision | `rbr_check_walls` | visible walls, trunks, posts and rocks the car can reach that have no collision |
| Ways off the route | `rbr_leak_check`, see "Leak check" below | openings to the brake wall or to another part of the route |
| Brake wall | `rbr_export`, or `rbr_brake_wall STAGE_?.col` | inner edge inside the loop, no folded pairs, thickness ([exporter.md](exporter.md), section 5) |
| Export | `rbr_export --trial` | 0 errors, warnings understood |
| Game | the user | the list in [workflow.md](workflow.md), phase 11 |

**Onboard comparison.** Before you say something is missing, check the camera. A video moment matched to the wrong metre shows a view without an object that the model does have. Anchor time at clear points: a wall corner, a post.

**People behind a fence look too low?** Compare fence height from LiDAR and their distance from the fence. Do not lift them.

**Map edges.** Do not "fix" all differences in bulk. A map line may be a building or a wall. In the reference project 79% of map lines had a model edge within 1 m, and 76% the other way round.

**Heights.** The reference project ended with 3.8% of 1 m cells differing by more than 2 cm, 0.5% by more than 4 cm and 0.06% by more than 8 cm.

**Overlap.** Look at every hit; some are correct.

**Drive-through.** Move a car-sized box (about 4.2 × 1.8 m) along the line in small steps and test all collision: fixed, movable and soft. Then run a **wider** box that must hit the gates. If it hits nothing, the test is broken. A post close to the road may be real and is not automatically an error. Also check the reverse with `rbr_check_walls`: visible walls, trunks and posts within the car's reach that have no collision. Test it once too: remove one box and it must name that object. Read its list of objects skipped by name: a wall called `grass_edge` is skipped, `grass_bank_wall` is not.

**Leak check.** `rbr_check_drive` and `rbr_check_walls` do not tell whether the car can leave the route. `scripts/rbr_leak_check.py` does it; the method worked on one site and is not tested in the game.
- Work on a copy of the `.blend` and read the collision from the scene, not from the scripts that made it. Keep the parts that reach the height of the car body, about 0.15–1.4 m above the ground.
- Treat the car as a circle of radius 0.9 m, half its width. An opening is wider than 1.8 m. A single tree, post or tyre stack is not a barrier; one site counted only chains longer than 5 m.
- From points along the driven line, look to both sides for the first thing hit: barrier, brake wall, or another part of the route. List two kinds: long stretches **without any barrier**, and **gaps** between two barriers. For each give metre, side, width, where it leads and how many metres it skips.
- A closed brake wall does not mean a closed route. On one site the drive and wall checks passed, and the leak check still found 21 open stretches and 17 gaps of 3.2–17.5 m; the longest short cut went through a hedge and skipped about 2.1 km of a 5.3 km stage [computed from the model, one site].
- Hedges, tapes, light boards and ground steps do not count as barriers. Heavy movable objects do, but mark them: the car may push them away.
- Count twice: with walls only, and with spectators and short-cut zones. Those are meant to end the stage, not to stop the car.
- Draw it from above at high resolution: road edges, driven line per lap, collision by effect, tapes, spectators, brake wall, numbered openings, scale, and the time of the scene. Add close-ups, a vector file and a table. A PNG over 8000 px on a side may not open on a phone.
- An opening is a finding, not an error: a real place has them. The user decides which to close. Run the check again after each change of collision or line.

**False hits on plants.** `rbr_check_drive` tests whole planes, so transparent corners of tree pictures count: 291 hits on one site, none of them visible. Run it with `--ignore` for these names **and** run `rbr_check_foliage`, never only the first.

**Test the test.** Any check that has never failed may be checking nothing. Give it one known error.

## Data
- Exit code 0 does not prove a download. Compare the size with the server's value and open the file.
- Geodetic systems can be **rotated** against each other: a shift is not enough. Reproject, then compare road edges.
- Some services swap axis order. Where E and N have similar values this gives no error, only a tile from another place. Compare one tile with a known object.
- Reproject images from target pixel to source, or holes appear.
- Do not mix heights from two LiDAR flights without a measured correction, even in the same height system. Measure it on hard, flat ground.
- LiDAR classes can be wrong (ground marked as building). Orthophotos have shadows, cars and crowns over the edges.
- A sharp wedge or sudden narrowing in a bend is usually an artefact where two map areas meet. Compare the width before and after it, and the orthophoto.
- A building footprint near the route: overlay it on orthophoto and a LiDAR section before adding steps or terraces. A platform that is too big enters the road; a "plinth" may be a ramp.
- A route sketched from video is several metres off. It is not a driveline and may pass through a building.
- Leave sites with bot protection alone; ask the user for the material.
- Do not put user data or the project name into requests to services.
- Treat downloaded archives as untrusted: unpack each into its own folder, and do not run code from there.
- Too many parallel requests lose answers without an error. On one LiDAR index 6 workers with 576 queries dropped some; 4 workers with 172 worked [measured]. Count the answers.

## Scripts and files
- Never name a script like a Python module. Keep scripts apart from downloaded data.
- NumPy cuts strings silently: a `U12` array shortens longer class names, so later comparisons are never true. Leave room.
- When changing code automatically, check that the replaced text occurs exactly once.
- After the mesh changes, face indices change. Rerun all later steps; old `surface.npz` or object files no longer fit.
- UV and texture must come from the same version. After a change of an atlas, rerun the script that writes the UVs.
- A work copy without one of the texture folders can build without an error and give other plants. Compare the list of textures with the original.
- Several agents in one folder: agree who owns which file, hand over small patches with exact anchors, and never copy an older version of a file over a newer one. One session applies the patches and builds.
- Some steps skip files that are newer than their source. If a texture changes but its layout does not, a mask made from it is now older and can be left out without an error: make it again or `touch` it.
- Files ignored by git (`.npz`, textures, renders, the package) do not travel with a merge. After a build in a clone, copy them separately and compare checksums.
- Release from a clone in this order: merge, compare the trees, compare the scene, then tag and push. Run it under `set -e`: after a failed `--ff-only` merge the next commands still ran and the tag went to the wrong commit.
- Adding a random texture or object in the middle of a list changes all later ones. Use a separate seed and add at the end.
- To remove one random person, still draw the random numbers and only skip placing them. A shorter input row changes all later groups [code].
- A checker that reuses the detection code of the generator repeats its mistakes and reports nothing. Measure the visible mesh again in the checker.
- Test the ground along a wall, not only at its middle. A roof edge or terrace can be out of reach at one end and at bumper height at the other [measured].
- Weld vertices that are a few centimetres apart before building a mesh, or Blender's `mesh.validate()` removes faces.
- Shared code for heights must stop on NaN. Where objects may stand partly outside the ground mesh, drop the points without ground first. A NaN position can later appear as an export warning about a "near-zero scale" collision instance.

## Blender and exporter
- Never have two processes writing one `.blend`, also across sessions.
- Two or more Blender processes with a large stage can fill memory and swap. Check both before starting another.
- With tens of thousands of objects a script can be slow because add-on handlers run after each change. In a script that only builds or renders, clear `bpy.app.handlers.depsgraph_update_post` first [measured].
- A picture from yesterday is not evidence. Compare the time of a render with the time of the `.blend`.
- `BadZipFile` while reading an `.npz` usually means that another process is writing it. Look for a second session before you look for a bug.
- Two faces in the same place, back to back, flicker. Use one face with backface culling off.
- Blender draws both sides, so back-to-back faces flicker in a render even where the game should draw one [unverified]. For a video turn backface culling on in a copy, and move faces that look the same way 1 cm apart. To find them compare planes, not vertices.
- A render script that runs another script with `exec` can lose its camera and give pictures of the sky only. Read `scene.camera` after it.
- To try another texture in a preview render, change the image **inside** the `ShaderNodeRBRTexture` node (type `CUSTOM GROUP`, image in its `node_tree`). EEVEE reads it there. Do not save the `.blend`.
- A marker bound to a camera overrides the camera you set for a render. Remove the markers or set the frame.
- Saving a `.blend` through a symbolic link can replace the link with a file. The original then stays old.
- Run `rbr_check_overlap` on the finished scene, after all objects are placed.
- `--factory-startup` disables the add-on. Start without it.
- Blender's Python has numpy but not cv2 or scipy. Compute outside and pass files.
- A script changed while a build runs does not reach the scene if its step has already started. Compare the time of the file with the start of the step in the log, and run that step again [code].
- A `.blend` moved to another folder renders pink: texture paths are relative. Render it from `model/`.
- Export a `.blend` only from the full project folder or a full copy of it. A `.blend` copied alone gave 87 export errors [measured, one site].
- Two exports of the same scene are not equal byte for byte: `.mat` and `.dls` can differ in order, while `.col`, `.fnc`, `.lb2`, `.lbs` and `.trk` were the same [measured]. After the end of the driveline moves, the centre of the export moves too and all binary files differ. Compare contents, not checksums.
- Hiding an object does not exclude it from export. Use a collection excluded from the view layer ([exporting](https://richardburnsrally.github.io/blender-track-exporter/exporting.html)).
- Give the exporter the **parent** folder. A path that already ends in `<id>-<name>` creates a second, nested set and leaves the old files.
- Hide collision shapes from renders, or they cover the model with dark patches.
- Track name: plain ASCII is safest.
- "Centre stage" should stay on: physics loses precision far from the origin.
- The add-on turned a negative fog start into 0 without a message in the reference project. Always read the exported INI, not only the panel.

## Low frame rate
- Do not guess the cause and do not start by removing collision, movable objects or triangles. Stacked transparent plant cards 40-200 m away were the cause on the reference project [game]. Test packages that each lack one group: [performance.md](performance.md).
- Do not expect a Clipping Plane behind bare trees to help: the costly cards stand in front of it, and the loss is visible between the trunks: [clipping-planes.md](clipping-planes.md).
- Do not call a difference below about 10 FPS a gain without the unchanged package in the same session.
- Do not rely on Object Block Far for plants on a compact stage: it starts at 1500 m.

## Ground, walls and fences
- A warning plate, sign or tyre stack stands **before** the object it protects or announces, never on it or inside it. Assert this in the script that places them: distance along the line, sign < start of the object.
- Lead the top of a wall or fence along **smoothed** ground; on a bridge, along the road.
- An old painted metal fence: **pale faded paint with rust patches**, not rust all over (user decision, one site). End posts in a cleaner, white tone were rejected too: posts, bars and props share one worn paint.
- Props behind such a fence start **at the upright posts**, not between them. Do not add a leaning post along the fence line at its end unless a photo shows one. Take length and height from LiDAR, the side and the order of parts from video and the orthophoto.
- Props are visual detail: the collision boxes of the fence itself are enough, if the car cannot reach the props from behind.
- Gaps at the joints of walls, fences and gates let light into the baked shadow: "Walls, fences and gates" in [shadows.md](shadows.md).
- A fence on a low wall: let the mesh of the fence run about 0.4 m down into the wall, so no gap shows where the heights differ [one site].
- Test movable objects against the **invisible** collision too, not only against each other. For a tree count only the trunk, about 1 m around its axis; the planes of the crown give false hits.
- Objects placed by the index of a driveline point move when the line changes. Store a position on the map and project it onto the line.
- Holes at bridges and banks: "Terrain from LiDAR" in [mesh.md](mesh.md).
- Tyre stacks at a corner apex usually stand on the grass by the kerb, not on the asphalt. Check the video. A tape runs from the road edge to the last stack.
- Railings, walls and drops at bridges: "Small bridges and culverts" in [mesh.md](mesh.md).

## Vehicles and packages

- Normal maps are lost at every export and every `rbr_characters` run. Add them last, just before the zip ([normal-maps.md](normal-maps.md)).
- A normal map with inverted green looks right in daylight and along one direction of the road. Test at night with headlights in two directions at right angles [game].
- Build parked and background cars as simple models. A photo stretched over a box looks wrong from every other side. Ready ones: "Bundled objects" in [course-objects.md](course-objects.md).
- A parked car is static: one or two `METAL_BARRIER` boxes. The whole car stands on one surface, clear of the driven line, not half on a kerb.
- On a rally car's door sticker the number sits at the end nearer the front of the car: left on the left side, right on the right side. Never mirror the text.
- Number packages in one scheme, such as 1.4.0, and raise it with each one you hand over. Then the user can say which one they drove.
- To release while others still work, copy the project at a moment when the scene and all `*.npz` files fit together (on macOS `cp -c -R` costs almost no space), and export from the copy.
- Zip with the folder layout of the game. After a copy over the network compare checksums.
- A running game locks `.trk`, `.col`, `.mat` and `_textures.rbz`. Copying over them gave a mix of two versions [measured]. Close the game, copy the new files beside the old ones, then swap the names.
- An update replaces only the files of the stage. Leave `lbsloading.log`, `Tracks.ini`, `TrackSettings.ini` and `Plugins/` as the user has them.
- Before you replace files on the game computer, compare the installed files with the zip of the installed version by checksum: the user may have changed them. Keep the old zip until the new version works. `scripts/rbr_install.py` does this [worked once].

## Camera from one video frame
Use this when a view has to match a frame closely.
- Fit position, height, angles and focal length together (`scipy.optimize.least_squares`, `loss='soft_l1'`) to kerbs and lines from the mesh and to trunks and lamps from LiDAR.
- Straight kerbs fix only the sideways position. Trunks and lamps fix the position along the road.
- It is easy to match a trunk to the wrong one. Try start positions every 1 m along the road and match the trunks again for each.
- No fixed points? Objects of known size give the scale: a wheelbase, a door, the spacing of fence posts.
- Find out how the frame was cropped (3:2 photo, 16:9 video) before you fit the focal length.
- Repeat without one point at a time (0.3 m difference on one site) and compare with a render.

## Reporting
- A clean export is not a tested stage. Without a drive, write "not tested in the game".
- When a fix follows a game test, it is untested again until the next drive.
- A good render is not a tested look either: light, saturation, transparent fences and smooth gravel all looked right in Blender on one site and were wrong in the game.
- Say what was not checked. Do not turn a value from one site into a general rule.
