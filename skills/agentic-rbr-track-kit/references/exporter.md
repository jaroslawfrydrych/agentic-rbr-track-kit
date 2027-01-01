# Exporter: install, scene settings, objects, limits

For Blender 5.3.x with RBR Track Exporter 1.0.0-rc.8. The official docs are the first source; this file adds what the kit learned on top of them. Read the linked page before using a feature. On another version, check the docs and the changelog first.

Docs base: `https://richardburnsrally.github.io/blender-track-exporter/`. Whole book on one page: [print.html](https://richardburnsrally.github.io/blender-track-exporter/print.html).

Labels used here:
- **[game]** seen working in the game on the reference project (one urban asphalt stage)
- **[exported]** exports without errors, effect in game not confirmed
- **[measured]** read from files or official samples
- **[guess]** a starting value, nobody has confirmed it

Elsewhere: baked shadows in [shadows.md](shadows.md), sizes of meshes and collision shapes in [mesh.md](mesh.md), textures and plants in [look.md](look.md), grip per surface in [environments.md](environments.md).

## 1. Install

Page: [installation](https://richardburnsrally.github.io/blender-track-exporter/installation.html)

1. Install Blender 5.3.x. The repository offers rc.8 for Blender 5.3 and rc.3 for 5.2, on Windows x64, macOS arm64 and Linux x64 (repository index read 2026-12-24).
2. In Blender: Preferences > Get Extensions > Repositories > + > Add Remote Repository. URL: `https://richardburnsrally.github.io/blender-track-exporter/index.json`
3. Search for "RBR Track Exporter" and install it. Installing software is the user's decision: ask first.
4. Register an export directory in the add-on preferences. It must exist. Pick it per stage in Export To.

An error about a missing binary means a wrong Blender version, a wrong platform or a source-only install.

RBR itself is not needed for modelling or exporting. It is needed for the final test. Ask the user which computer has it.

### Headless use

- Run `blender -b --python-exit-code 1 -P script.py -- args`. Without the exit-code flag a failed script still returns 0.
- Never use `--factory-startup`: it disables the add-on.
- Blender's Python has numpy but not OpenCV or SciPy. Compute with those outside Blender and pass files.
- An empty scene that keeps the add-on enabled: `bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)`.
- `bpy.ops.rbr.import_track` is not available in rc.8.
- Never let two processes write the same `.blend`.

| Setting | Where |
|---|---|
| Name, id, tint sets, driveline, Car Location, brake wall, Export To | `scene.rbr_scene_settings` |
| Weather and light | `world.rbr_world_settings` |
| Mesh role (collision, interactive, fence) | `mesh.rbr_mesh_settings` |
| Soft collision on an Empty | `object.rbr_object_settings` |
| Event distances | `curve.rbr_curve_settings` |
| Shadow bake | `scene.rbr_shadow_bake` |
| Export directories | `preferences.addons['bl_ext.rbr.rbr_track_exporter'].preferences.export_directories` |
| Export | `bpy.ops.rbr.export_track()`, then read `export_errors` and `export_warnings` in the scene settings |

## 2. Materials

Page: [materials](https://richardburnsrally.github.io/blender-track-exporter/materials.html)

- A face is exported only if its material has an RBR Shader that reaches the EEVEE material output.
- Colour and value inputs accept only the Attribute, RGB, Value and RBR Tint Set nodes. Use `ShaderNodeAttribute`; `ShaderNodeVertexColor` causes export errors [measured].
- Images go through the RBR Texture node.
- Texture formats: DXT1 for opaque, DXT5 for smooth alpha. Mipmap Levels 0 means the full chain.
- To change a texture, replace the PNG and export again, even at a new size. No scene rebuild and no shadow bake is needed [measured in the export package].
- Texture 1 and Texture 2 blend by the Blend input, for example the vertex alpha.
- Backface culling is exported, except for Geom Block and Clipping Plane.

| Type | Use for |
|---|---|
| Geom Block Near / Any / Far | ground, roads, buildings |
| Object Block Near / Far / Both | trees, bushes, grass, people; can sway |
| Super Bowl | backdrop the car never reaches |
| Interactive Object Visual | the visible part of movable objects |
| Water, Reflection, Clipping Plane | see the docs |

The RBR Shader does not compute sunlight on your geometry. Light and shade must be in the vertex colour or in the baked shadows. Colours above about 1/1.2 look overexposed in game with the reference settings.

**Gloss.** Specular Texture and Specular Strength exist only on Geom Block and Water. Strength comes from an attribute, so it can differ from place to place. The global value is `geom_block_specular_glossiness` [code].

In the preview code of the add-on the shine depends on the sun and on the view, not on the headlights [code]. The world setting `specular_alpha` scales it. If headlights overexpose the road, try less gloss and darker textures first [unverified].

**Normal maps.** RBRHUD 0.5.0.23 and later (RallySimFans plugin v76, 2026-12-13) reads an optional `<texture>_normal.dds`, according to its changelog. Plain RBR ignores it and exporter 1.0.0-rc.8 does not write it, so it has to be added again after every export. The channel layout, DDS format and folder are not known here. Do not guess them; find the author's instructions first. Not tested.

The F4 editor of RBRHUD (Tools / TrackSettingsEditor) lists `normal_strength`, `gloss_strength`, `vcol_strength` and `normal_sun_fraction`. Their ranges are not documented; the changelog names a file `docs/stage-normal-maps-authoring.md` that we did not find online [unverified].

## 3. Physical materials (grip)

Page: [physical-materials](https://richardburnsrally.github.io/blender-track-exporter/physical-materials.html)

- Grip is painted on the texture, in a 16×16 grid. It counts only on Geom Block Near with Generate Collision Mesh.
- A triangle takes the smallest region that wholly contains its UVs. Otherwise it takes the Fallback. Always set the Fallback.
- The Fallback lives in the texture's node tree, shared by all materials that use the image. Two materials cannot have different grip on one image. Use a second texture, or separate regions. A script that sets the Fallback material by material on one shared tree gets the value of the last one, with no warning: choose the grip by texture, for Texture 2 as well.
- To give the same picture another grip, copy the PNG under another name.
- What others do: 336 of 472 installed stage folders have 6 or more maps per collision group, so one map per texture is the usual way [measured]. Three stages of one team use a single 16 × 16 palette of 66 materials, the same for new, normal and worn [measured]. The exporter cannot do that, because it takes the cell from the texture UV.
- A second texture is also a second physical material, mixed by the vertex alpha. A verge of dirt can so bring loose-surface grip onto the driven lane. Under the driveline, list the metres and the alpha for each material.
- At most 256 different maps per collision mesh.
- The docs give no friction numbers. Tune in the game.

### How to fill the 16 x 16 grid
The map follows the picture: a cell that shows grass gets grass, a cell that shows a patch gets the grip of the patch. One grip for a whole mixed texture is wrong: the car then grips on painted grass as on asphalt. `rbr_grip.py` does this from masks, or from the colours of the picture (`"from": "picture"`); the same rules hold when you paint by hand.

1. **Ask of every cell what the wheel stands on there.** Give the cell the surface that covers at least half of it [eyeballed limit]. Do not paint a pattern that the picture does not show.
2. **Verge textures get at least three grips across**: the first surface, a dirty strip of it at the edge, the second surface. Follow the wavy edge cell by cell, not a straight line.
3. **Most of good asphalt stays `TARMAC_FINE_CLEAN`** [user's choice after a game test, one site]. Vary only what the picture shows: patches MEDIUM, ravelled places COARSE, sand SPRINKLED or COVERED.
4. **Row 0 is the bottom of the region** (small V) and column 0 is the left. A PNG starts at the top, so flip it. Check with a verge: the soft surface must be on the side where the picture shows it.
5. **One region per strip of an atlas**, over the full width, with Repeat X, because U runs on along the road. One region over the whole picture for a tile.
6. **A triangle must fit into one region, or it takes the Fallback.** In an atlas every triangle stays in its strip. On a tile, triangles that cross the tile border take the Fallback: on one site maps covered 39% to 95% of the area, depending on the tile [measured]. So the Fallback must be the main surface of the picture. Smaller triangles or a larger tile help.
7. **Fill new, normal and worn, and all three dry Fallbacks, before `auto_wetness.sync()`.** It derives damp and wet from dry only. In worn, good clean asphalt goes one step dirtier. Turn on **Road Surface** on these textures and give every age an image (the same one will do): without it the game gets the New maps for all ages [measured]. When you paint by hand, paint the DRY material names: a cell painted DAMP becomes DAMP on a dry road and WET on a damp one [read from a scene].
8. **Texture 2 has its own maps** and blends by the vertex alpha. Fill both textures.
9. **At most 256 different maps per collision mesh**; damp, wet and wear count too. Four strips per verge texture stay far below it.
10. **A new picture needs a new map.** An old map on a new picture is worse than none.
11. **Small details need small regions.** One cell of a map over the whole tile is far larger than a 0.24 m pothole. Give the tile a map, and give its 4 × 4 parts maps of their own (`"quarters": true` in `grip`) [one site]. For a pothole with a loose bottom use a `GRAVEL_*` name [unverified].

**Grass.** Use one grass grip on the whole stage: `GRASS_HARD_DRY` is the default here, in every weather preset [user's choice after comparing with other stages, unverified in the game]. Let the exporter derive damp and wet. Give grass cells the same name in verge textures and on the grass itself, or the grip jumps at an invisible line. Grass tufts are only a picture and need no physics. Trampled or bare ground is dirt, not softer grass.

**Look at the result.** Open `model/grip.html`: every ground texture beside its grip, with a legend, an age switch and the name under the pointer. With `rbr_grip.py --watch` running, the open page follows every change of a texture, mask or `stage.json`. The page shows maps and Fallbacks, not which triangles take the Fallback. Not tested: how the game treats a triangle on the border of a repeated region.

Starting names per surface are in [environments.md](environments.md).
List all names in Blender: `from bl_ext.rbr.rbr_track_exporter.types import MaterialId; print([m.name for m in MaterialId])`

**Read the grip back from an export** [layout read from files, one export checked against Blender]:
- `track-<ID>_<X>.mat` (X = tint set: M, N, E or O): u32 number of groups. A group is its name and a zero byte, u32 number of maps, then for each map u32 16, u32 16 and 256 bytes of `MaterialId`. A `CMAP` block sometimes follows at the end.
- Mesh block in the `.col`: 2 × u32, u32 `n`, u32 20, u32 20 + 12`n`, then `n` × xyz as float32. After it come tree nodes of 32 bytes and triangles of 18 bytes: 3 × u16 vertices, 2 × u16, u8 map 1, u8 map 2, 6 × u8 cells. The meaning of the cells is a [guess]: three corners for each map.
  - A cell value is the index of a byte in the 16 × 16 map [inferred].
  - The first of the two 16-bit numbers after the vertices looks like the mixing weight of Texture 1 and 2, 3 × 5 bits, one for each vertex; `0x7fff` means map 1 only [inferred from one finished stage]. On that stage the second number is always `0x4210`; on another stage the first is always `0x422f`. The meaning of these constants is unknown.
  - If you find the triangles by such a constant, drop rows whose map number is not below the number of maps.

## 4. Driveline, start and finish

Page: [objects-driveline](https://richardburnsrally.github.io/blender-track-exporter/objects-driveline.html)

- One open Bezier curve, scale 1, no modifiers. No turn over 180° between two points: add points in hairpins.
- Events are distances in metres along the curve. 0 means "not set", so Start must be above 0.
- The curve must continue past End of Stage: 21-71 m on four finished stages [measured]. It may run through a closed gate there: [course-objects.md](course-objects.md), "Finish and STOP".
- Car Location is an Empty and is required.
- Laps: let the curve run over itself. This gives no errors [exported]. Check splits and pacenotes on the second lap in game.

Official Bisanne sample [measured]: a point every 5-6 m, Start about 38 m from the start of the curve, Car Location about 4 m before Start, splits near 1/3 and 2/3, End of Stage about 100 m after Finish, curve ends about 50 m later. Use these as defaults.

- Start clock: append the `START_CLOCK` object from the official file and keep its name. Link: [stage-assets](https://richardburnsrally.github.io/blender-track-exporter/stage-assets.html), download rules: [samples.md](samples.md).
- Marshals: the exporter has none. Animated marshals at the start and at the STOP board can be added after the export with `rbr_characters.py` and show in the game [game]: [post-export.md](post-export.md).
- Stop boards: the Bisanne sample has two, 4.8 m **before** End of Stage, which is 99.9 m after Finish [measured]. Order and side of all boards: [course-objects.md](course-objects.md).
- Measure the gap from the driveline to walls and buildings, not only to the road edge.

## 5. Brake wall

Page: [objects-fences](https://richardburnsrally.github.io/blender-track-exporter/objects-fences.html)

- One closed poly curve per stage, 3 to 8191 points.
- **The wall has two edges.** The points of the curve are the OUTER edge, where the car stops hard. The INNER edge is where the resistance starts. It must lie **inside** the loop, towards the road. The distance between them makes the wall soft.
- **Direction and thickness.** At tilt 0 the inner point lies to the right of the curve, at the distance `radius`. So the curve must run **clockwise** seen from above, with twist mode Z Up. A curve the other way round, with radius 1, had all inner points outside the loop [measured in the `.col`]; the driver met hard hits in empty places all over the stage [game]. After the change to the wall described here the user confirmed that it works right [game, one site].
- **Thickness of finished stages**, min / median / max [measured in six `.col` files]: 2.1 / 6.3 / 11.3 and 5.6 / 9.9 / 12.6 m in the two official samples, 2.6–11.1 / 10.9–19.6 / 17.9–31.7 m in four original stages. From the inner edge to the driveline the two samples have a median of 5–6 m and at least 1.9–2.5 m.
- `rbr_scene` does this for you with `rbr_brake_wall`. It takes the outline in any direction, adds a point at least every 4 m and moves the inner edge 10 m inwards. The inner edge starts 2 m in front of a fixed object that stands in the way, at most 25 m from the outer edge. It stops before the middle of a narrow loop and 6 m before the driven line, and it does not fold in corners [values work on one site].
- `rbr_export` reads the wall back from the `.col` file of every tint set and stops with an error when an inner point is outside the loop or a pair is folded. For any other file: `python scripts/rbr_brake_wall.py STAGE_?.col`. The layout of the file was read from finished stages [eyeballed]; it is described in `read` of that script. The exporter moves the origin, so coordinates in the file differ from `model/` by one constant shift [measured on the demo].
- **Ticket offices, entrances and gates:** no brake wall, no invisible wall and no spectator zone there. Only the fence, gate or building itself is hard, exactly where the driver sees it [user decision, one site].
- **Open ground:** a wall 28 m from the driven line stopped and damaged a car that could still have come back [game, one site]. That stage now has it up to 80 m away over fields and about 42 m in dense forest, never in water [not driven]. Everything inside then needs ground with collision, and trees, houses and fences need their own. Two parts of the route must be more than twice that distance apart.
- All of it must lie above ground that has collision. Otherwise the car can fall off the world.
- The height of the curve does not matter. The `.col` file stores only x and y of each point [measured], so points at height 0 far below the scene are right. Do not raise them.
- Keep it a few metres inside the edge of the collision mesh.
- There is only one, and it surrounds the whole driven area. Block short cuts inside it with objects; find them with the "Leak check" in [pitfalls.md](pitfalls.md).
- To close an area to the car, or to follow a line the user drew, change the outline only there. Then compare the old and new outline: the rest of it and the driveline must be the same.
- An area **outside** the route: cut a wedge into the outline. An area **inside** a loop of the route cannot be reached that way: use a spectator zone or an invisible hard wall there [not tested in the game].
- The wall cannot go beyond the collision mesh. If the wanted line runs further out, extend collision first: give the ground triangles under a small polygon around that line the Near material with collision. The mesh itself does not change; in the reference project this took 166 triangles [measured].
- After any change to the wall or to the surface blocks, test the whole wall, also **between** its points: take a point every 0.25 m and find the ground triangle under it. `rbr_scene` tests a point at least every 4 m.
- Do not trust a raster of the collision area for this test. A narrow wedge of ground without collision disappears in 0.5 m cells: the raster showed no gap, the exact test found one [measured]. Repair such a wedge by giving its triangle collision, not by moving the wall.

## 6. Collision: choose by effect

Page: [objects-mesh](https://richardburnsrally.github.io/blender-track-exporter/objects-mesh.html)

| Wanted effect | Build | State |
|---|---|---|
| Stops the car: wall, tree, post | separate simple mesh, type `STATIC_SHAPE_COLLISION`, plus `collision_physics.physics` such as `METAL_BARRIER`, `TREE`, `METAL_POLE`, `TREE_STUMP` | exported |
| Moves when hit: cone, sign, block | visible mesh `INTERACTIVE_OBJECT`, a separate shape in `interactive_object_colmesh`, a preset in `interactive_object_physics` | exported |
| Slows the car but lets it through: hedge, bush | thin fixed `BENDABLE_TREE` trunks plus soft `BENDABLE_TREE` boxes | exported; strength not confirmed, see "Hedges and bushes" below |
| Ends the stage: spectator, blocked short cut | **only** a soft Empty `SPECTATOR`, child of a plain Empty; no static shape | see "Spectators" below |
| Smooth ride over low steps | invisible ramp: Geom Block Near with `is_geom_block_collision` and `is_geom_block_invisible` | exported |

Movable objects:
- Presets: `TRAFFIC_CONE`, `TRAFFIC_PIG` (shown as "Heavy Concrete Block"), `STREET_SIGN`, `BANNER_FENCE`, `LOG`, `LOG_POLE`, `WOODEN_FENCE_BAR`, `WOODEN_FENCE_POLE`. Mass cannot be edited.
- There is no tyre preset. `TRAFFIC_PIG` is heavy but can be pushed [game]; it suits concrete blocks and heavy fences, but a light touch with a rear wheel on a **low** tyre stack overturned the car [game]. Which preset fits a stack is still open. `STREET_SIGN` and `BANNER_FENCE` collide, but no mass is felt [game]. More: [course-objects.md](course-objects.md).
- Scale 1 applies to parents too. Only faces with an Interactive Object Visual material are visible.
- Many objects can share one mesh.
- Heavy furniture such as a concrete bench: one visible mesh, one convex shape of full height, `TRAFFIC_PIG`. Remove the old static shape at that place [not tested in the game].

Soft collision Empties ([object-settings](https://richardburnsrally.github.io/blender-track-exporter/object-settings.html)):
- Set `soft_collision=True` and a physics type. Display type CUBE or SPHERE, display size 1. The scale is then **half** the size of the box. For anything tall use CUBE: a SPHERE with scale 0.25, 0.25, 0.9 was exported as a ball of radius 0.25 m, the height was lost [measured in the `.trk`].

Hedges and bushes:
- **Every bush or hedge that the car can reach needs collision.** Driving through a bush without any effect is a defect [user decision, one site]. `rbr_collision_objects` adds it to every bush within `--reach` of the line that is an instance with `bush` or `shrub` in its name: all bushes of `rbr_scatter`, so also a hedge made as a row of them. `rbr_scene` builds the shapes.
- **By hand:** a hedge or bush that is one mesh, and every name with `hedge` but without `bush` or `shrub`. The script prints them as "no collision"; `rbr_check_walls` lists them as "not checked by name" and still passes. Add their shapes in `tools/scene_extra.py` with `lib.static_box` and `lib.soft_collision`, sizes as below.
- Use two parts together, both `BENDABLE_TREE`: a thin fixed trunk and a soft box around it. Do not use a solid `METAL_BARRIER` or `TREE` box: the car would stop as at a wall. Do not use a soft `BUSH` shape alone: it had no effect in the game on one site [game], though its place in the file was probably wrong.
- **Single bush:** one trunk in the middle, about 0.2 × 0.2 m, from 0.2 m below the ground to the top of the bush, at most 1.2 m. One soft box of the same height.
- **Size of the soft box:** smaller than the picture, because the leaves are thin at the edge. Half the side = half the radius of the picture; for the bushes of `rbr_scatter` that is height / 4. On their pictures 80% of the leaves at bumper height are within 0.50–0.72 of the half width [measured]; the corners of this box reach 0.71.
- **Hedge as one mesh:** a trunk every 0.5 m along its centre line and a soft box about 1.1 m wide at every second trunk, with heights as for a single bush [spacing and width from one site; not run on the demo, not confirmed in the game]. The boxes overlap, so there is no gap.
- **Group of bushes:** the largest comes first. A bush whose trunk would be closer than 0.5 m to a kept one gets no shape: trunks too close together may act like a wall [guess].
- **Many bushes:** every soft box counts towards the exporter limit of 8192 collision meshes, trunks do not. When there are too many, `rbr_scene` gives a soft box only to the bushes nearest to the driven line and prints how many; the others keep the trunk alone [effect of a trunk alone not confirmed in the game].
- The shapes must stay out of the driven lane. If `rbr_collision_objects` or `rbr_check_drive` reports one, move the bush, not only its shape. Bushes behind a solid wall or outside the brake wall need no shape.
- **Trees near the road:** make the fixed shape as wide as the visible trunk and put it where the trunk is seen, not in the middle of the crown cards. On one stage shapes were typically 0.42 m wide for trunks of about 0.15 m, and on some conifers the drawn trunk stood 0.26-0.59 m beside the shape [measured; the corrected shapes were not driven].

After a change, run `rbr_collision_objects`, `rbr_check_walls`, `rbr_scene`, `rbr_check_drive`, `rbr_shadows` and the export. In `rbr_check_drive` the static `BENDABLE_TREE` count must include the number of bushes that `rbr_collision_objects` printed, and the soft count the number of soft boxes that `rbr_scene` printed. On the demo with 26 test bushes, 24 got collision (one stood 0.3 m from a larger one, one was out of reach), the checks were clean, and all 24 soft boxes were in the `.trk` with physics 121, type 1 and centre 0, 0, 0 [measured]. **How strongly the car slows is not confirmed in the game**: ask the user to drive through one bush and one hedge before you use this on the whole stage.

Spectators:
- The game reacts when the car enters the Empty, even without touching the figure [game]. The Empty must not reach past the fence or tape onto the road. At a slanted fence, use more, smaller Empties.
- Use only the soft Empty. A static shape with physics `SPECTATOR` stopped the car like a tree [game]. The official samples and the original stages that were checked have soft shapes only [measured].
- Make the soft Empty a **child** of a plain Empty. The parent carries the position and the Z rotation; the child sits at its origin and has only a scale. Without a parent the exporter wrote the centre of the shape in world coordinates, up to 462 m from the start of its instance; original stages have about 0, 0, 0.7 [measured in the `.trk`]. In that version the car drove straight through the spectators [game]. That the missing parent was the cause is not proven, and the version with parents is not yet confirmed in the game. `rbr_scene_lib.soft_collision` builds the pair.
- The parent may also be an empty mesh or a collection instance [trial export, not driven]. With a collection instance all copies share one shape, as in the Bisanne sample.
- After the export, read the `.trk`: count the soft shapes and check that each centre is within 1 m of the start of its instance. `rbr_export` does this and compares the counts with the scene; `rbr_check_export` does it for a finished export. After the name of the shape come zero bytes, then u16 physics (200 `SPECTATOR`, 121 `BENDABLE_TREE`), u32 type (1 box, 2 sphere), three floats of the centre, and three half sizes or one radius [measured, exporter 1.0.0-rc.8].
- Start each shape about 0.2 m **behind** the rear face of the fence, wall or tape and let it grow backwards, away from the road. In the reference project 94 of 264 shapes stuck out in front, by up to 1.12 m, and the game counted hits without contact [game]. The corrected version is not yet confirmed in game.
- Along a barrier, turn the boxes with the barrier. One site used a half thickness of 0.6 m, with the nearest box 5.25 m from the driven line [computed, not confirmed in game]. A soft box that closes a short cut follows the same rule. `rbr_scene_lib.soft_collision` has one radius and no rotation, so a turned box needs your own code in `tools/scene_extra.py`.
- Put people within about 1.6 m of each other into one shape [guess]. Real half sizes in the two official samples, 204 shapes: median 0.4 to 1.7 m sideways, at most 4.8 m, and 1.55 m in height [measured]. Read the size in world space: the scale of the Empty alone is misleading, because its parent is scaled too.
- Least distance from the driven line on one site: 6 m for spectators, 5 m for marshals [guess]. Ask for more on the outside of fast bends.
- The exporter does not write animated people. Build standing figures as an Object Block with amplitude 0, or add characters of the game after the export: [post-export.md](post-export.md).

All collision shapes:
- Limits, lengths and thickness: [mesh.md](mesh.md).
- Shapes are invisible, so the visible model is a separate object.
- Do not put `CONE` or `BANNER_STAND` in object names, except for the matching preset.
- Shapes disabled for render still export [measured].

**Many movable objects.** On one stage 1,372 movable objects drove without problems [game]. Garden fences, signs and thin trees were movable `TRAFFIC_PIG` bodies [user decision, one site]:
- Scale must be 1. Make one model per height, for example one per metre, instead of scaling instances.
- Bodies must not overlap at the start, or they throw each other away. Test all pairs within about 6 m with rotated boxes, and drop or move one of each pair.
- Trees: over 6 m a fixed trunk; under 6 m and within 8 m of the line a movable or soft one [user decision, one site].

## 7. Fences and tape

Page: [objects-fences](https://richardburnsrally.github.io/blender-track-exporter/objects-fences.html)

- Mesh with edges only: open chains with at least 2 posts. Closed loops are skipped.
- Kinds: Tape, Net, Barbed Wire. The game draws them, so they do not show in a Blender render.
- Tape on the add-on preview [measured there, not in game]: post 1.0 m high, one band 0.86-0.91 m above the point, 14 texture repeats per span whatever its length. The texture is opaque. Its full height is squeezed into the 5 cm band, so draw it for that shape.
- Check an exported `.fnc` file: its second 32-bit unsigned integer is the number of fences [measured on one file with 32 fences]. It must match the scene.
- With your own tape texture the exporter writes `FencePath=CustomData` in `Tracks<ID>.ini` and the DDS files in `CustomData/Textures/` [measured]. Ship that folder too.
- Two bands need two fences. Sink a fence into the ground to lower its band.
- **Nets and fences you model yourself need alpha.** On a Geom Block the transparent parts were drawn solid in the game, although Blender showed them clear. As the visual mesh of an interactive object (`INTERACTIVE_OBJECT_VISUAL`) they were transparent [game, one stage].

## 8. Swaying plants and flags

How to use them is in "Plants" in [look.md](look.md), for flags in [effects.md](effects.md). What the exporter side adds:

- The Object Block inputs are Amplitude, Frequency and Phase Offset, fed by Attribute nodes. `rbr_scene_lib` wires them and `rbr_scatter --sway` sets the values.
- The preview offset is `sin(frequency * time + phase) * amplitude * 0.075 m`, along X only [read from the add-on code]. An amplitude of 0.09 is then about 7 mm. Frequency is in radians per second.
- UV Velocity (a scrolling texture) is exported only for Geom Block and Water Object, not for Object Block [exporter documentation].
- Amplitude at the top of the plants, median: 0.09 in the asphalt sample, 0.016 in the gravel sample [measured].

## 9. Weather and light

Page: [world-settings](https://richardburnsrally.github.io/blender-track-exporter/world-settings.html)

After each export, open the generated `TrackSettings.ini` and check the numbers. It shows what the game gets.

- `light_direction` points **to** the sun. In the INI, SunDir is (-x, -z, -y) of it [measured].
- Overcast start: `cloud_name='OVERCAST'`, `use_fog=True` with a light grey fog colour, `skybox_saturation=0`, `auto_balance=False`.
- Use the same range for the normal fog and the Super Bowl fog, or the backdrop changes brightness at the border.
- **A whole stage that looks blue** is often fog, not textures. A weather copied from an installed stage had its fog start at -3000 m, which mixed 23 % of blue in right in front of the car [measured on one game screenshot]. Take that share of the fog colour out of the screenshot: if road and bark get their real colours, only `TrackSettings` needs a change, not the scene.
- The add-on silently raises a negative `fog_start` or `superbowl_fog_start` to 0. If you need a negative value, write it with `world.rbr_world_settings.bl_system_properties_get()['fog_start'] = value` and check the INI [measured].
- Car headlights can come on in daylight. On the reference project they did with the sun about 15° high. They went out after two changes made together: sun raised to about 40° **and** a stronger sun with a clearer atmosphere (`sun_intensity`, `extinction`, `inscattering`, scattering, `turbidity`, `terrain_reflectance_*`) [game]. Either change alone was not enough. No effect: ambient, car and character light, specular, fog colour, sky saturation, `Cloud_Scale`, the weather name. The threshold and the keys that matter are unknown; the low sun as the cause is a [guess]. The values that worked are `WEATHER` in `rbr_scene_lib.py`.
- Shadows baked for an overcast sky do not follow the sun of a clear weather. One site raised a low winter sun (2 to 6°) to 15° for its clear weathers [assumed, not driven]. Keep the headlight warning above in mind.
- **Night in the middle of the day.** `Sun_Intensity` 50 with `Extinction` .07 and car ambient .8 gave a dark stage with headlights on, although every Blender render looked sunny [game, one site]. Do not lower these to calm bright colours; darken the textures and vertex colours instead ([look.md](look.md)).
- Compare your INI with noon weathers of working stages. In 465 of them the sun was 95-125, extinction .4-.45 and car ambient about 1.7; at night the median sun was 15 [measured]. Raw INI values and the panel use different names, so read the exported file. The overcast `WEATHER` of `rbr_scene_lib.py` (sun 85, extinction .15, ambient 1.2, sun about 40° high) also gave daylight [game, one site]: a value outside the noon range is not wrong by itself.
- `scripts/rbr_weather.py` checks an exported `TrackSettings` file against the range of both, and can write a tested **sunny** daylight set (`--daylight`); do not use that one on an overcast stage. The set was confirmed in one weather on one stage [game]; the copies under other weather names were not driven [guess].
- **Every tint set has its own weather list.** An empty list gives an empty `TrackSettings` and a glaring default light. A weather name that is missing falls back to a default too, so the player who picks another weather sees another stage. Fill all day names: `rbr_weather.py --fill`.
- **Times of day without extra files.** Finished stages hold 32 sections (four times of day, eight weathers) and only `_O` files [read from two stages]. So write the sections from one base with multipliers for time and weather: `rbr_weather.py FILE --all-weathers BASE` does it; the factors are a [guess]. BASE must be an overcast noon. No weather comes out brighter than it: the user of one overcast stage wanted no overexposed, sunny versions [user decision, one site]. For a stage with a sunny base, do not use it. Separate files are needed only for other textures or shadows [not tested in the game].
- Section names: the exporter wrote `N_...` where the working stages we compared use `n_...` [measured]. `rbr_weather.py` renames them.
- Raising the sun departs from the real time of day: this is the user's decision.

## 10. Scene settings and export

Pages: [scene-settings](https://richardburnsrally.github.io/blender-track-exporter/scene-settings.html), [exporting](https://richardburnsrally.github.io/blender-track-exporter/exporting.html)

- Track Name must fit Windows-1252. Plain ASCII is safest.
- Track ID: the user picks a free one. The community list is `https://www.rallysimfans.hu/rbr/stages.php`. It refused an automated request (403 on 2026-12-24), so ask the user to look.
- Start with one tint set. Each extra one needs its own shadow bake.
- In a script set `tint_set_overcast = True` before `active_tint_set = 'OVERCAST'`. `rbr_scene_lib.py` does it in this order.
- Turn Compress textures off for a faster trial export, and on for the release.
- Installing the result, NGP and pacenotes: [workflow.md](workflow.md), phases 9 and 11. When to export: phase 7. More traps: [pitfalls.md](pitfalls.md).
- A new export overwrites the exported files, so anything written into them afterwards, such as characters, is lost. Run the post-export steps again each time.
- A changed PNG reaches the game only after a new export.
- Draw distance and what to put in Near, Any and Far: [lod.md](lod.md).
- Size [measured, one site]: the texture set of a trial export 57 files, 47 MB; a full export with spectators, grass and shadows 15 files, 106 MB. Dry, damp and wet for 92 textures, 26 of them road textures with three ages, raised the texture file from 91 to 500 MB [measured, one site]. The exporter stores equal images once and points to them in `TextureFilenameMap<ID>.ini`.
- To check exported textures, open `track-<ID>_O_textures.rbz`: it is an ordinary zip with `track-<ID>_O_textures/dry/<name>.dds` [measured].
- Folders in a package with several states: `track-<ID>_O_textures/{dry,damp,wet}/<name>.dds`, and for Road Surface materials `.../{dry,damp,wet}/{new,normal,worn}/<name>.dds` [read from one export].

## 11. Problems and causes

Page: [troubleshooting](https://richardburnsrally.github.io/blender-track-exporter/troubleshooting.html). Each message in the export panel has a button that jumps to the object.

| Symptom | Likely cause |
|---|---|
| Object missing in game | no RBR Shader on the EEVEE output, or its collection is excluded |
| Many errors, one per object | missing sway attribute, or a Vertex Color node |
| "degenerate (near-zero scale) transform" | a NaN position from your own script [measured] |
| Car falls through or off the world | gap in the collision mesh, or brake wall outside it |
| Car drives through a wall | visual mesh without a collision shape, or a very long shape |
| Car stops on nothing | shape sticks out past the visible wall, or a second collision surface |
| Hard hits in empty places, all over the stage | brake wall turned inside out or too thin: section 5, `rbr_brake_wall` |
| Wrong grip | Fallback not set, or UVs cross a region border |
| Distant buildings disappear | they are Near only |
| Horizontal streaks above far trees | the texture wraps: use V Clamp, see [lod.md](lod.md) |
| Grass tufts too bright | they get no shadow map: `rbr_shadows` darkens those named `tufts_`, others need a site script ([shadows.md](shadows.md)) |
| Dark, headlights on at noon | sun intensity or extinction too low, see section 9 |
| Glaring light in some weathers only | that weather or tint set is missing in `TrackSettings` |
| Colours glow, look too saturated | vertex colour above 1/1.2, or plant textures brightened for the render |
| Fence, net or tape is opaque | alpha on a Geom Block; use the visual mesh of an interactive object |
| Everything overexposed | vertex colours too bright, or light colours too high |
