# After the export: animations, pacenotes, cameras

The exporter writes neither character animations nor full pacenotes for every need. Both can be added to a **finished export**.

The formats below were read from finished stages [code]. Animated marshals at the start and STOP were seen in the game [game]. Everything else here is unverified in the game.

Order after every export: `rbr_weather`, `rbr_pacenotes`, `rbr_characters IN OUT`, `rbr_normals OUT` if you use [normal maps](normal-maps.md), `rbr_zip X.Y.Z --from <parent folder of OUT>`. `rbr_pacenotes` without `--to` takes the newest `.dls` under `model/export`, which may be the copy with people, so run it before `rbr_characters` or name the folder.

## Rules

- Work on a copy of the export and write the result beside it. Never edit the only copy.
- A new export removes everything added here. Make it a script that runs after every export.
- Parse, change, write, then parse the result again. First prove that reading and writing **without** a change gives the same bytes.
- Use only scripts and models that come with the game. Refer to them by path; do not copy other people's files into your stage.

## Animated characters

`scripts/rbr_characters.py` writes them; the rest of this section is the format behind it. Start with `--places`, before the export.

Two files change:

| File | Content |
|---|---|
| `.lbs` | which character stands where |
| `.dls` | when the animation starts |

### `.lbs`
- Segments follow each other from byte 0. Each has a header of four `u32`: `8, n, type, size`, then `size` bytes. No alignment.
- The exporter wrote the types 11, 3, 6, 18 in this order. Insert type 15 and then type 14, both with `n = 2`, before 18.
- Type 15, groups: name ending in NUL, `u32` id, randomness, variants.
- Type 14, objects: name ending in NUL, `u32` id, variant, parent; path of the LOAD script; path of the RUN script; 15 `f32`; `u32` colour as ARGB.
- The 15 numbers: position (x, **height**, north), rotation in degrees, scale, centre of the box, half size of the box.
- `.lb2` holds geometry only and does not change.

### Scripts of the game
They are in `MAPS/GENERIC OBJECTS/SCRIPTS/`:

| Character | LOAD | RUN |
|---|---|---|
| Standing marshal | `LOAD_MARSHAL_STAND` | `RUN_SINGLESTATE_NOIDLE` |
| Press | `LOAD_MEDIA_STAND` | `RUN_SINGLESTATE_NOIDLE` |
| Walking marshal | `LOAD_MARSHAL_WALK` | `RUN_CYCLETWOSTATE_NOIDLE` |
| Start marshals | `LOAD_START_RACE01B` | `RUN_THREESTATE` |
| | `LOAD_START_RACE01C` | `RUN_STARTRACE01C` |
| Bird, see [effects.md](effects.md) | `LOAD_BIRD` | `RUN_THREESTATE` |
| Finish marshals | `LOAD_END_RACE01A`, `…01B` | `RUN_END_RACE01A`, `…01B` |

### `.dls`
- The `u32` at byte 16 is the start of the trigger section. There: 12 `u32` counters `c`, then 8 `u32` pointers `p`.
- `c[4]` ids, `c[5]` ranges, `c[6]` single triggers, `c[9]` pacenotes.
- Id: `<2I`, id and kind (0 character, 13 camera), in this order. Range: `<IfI`, the last number 0 = start, 1 = end. Trigger: `<Iff`.
- For a character both tables only tell its RUN script when to go on: a range calls it twice, at the start and at the end. It does **not** show and hide the character [inferred from the scripts of the game and from birds in a built-in stage, not tested].
- The simplest safe way: write the new tables at the end of the file and change the pointers and counters.

### Placement
- "Centre stage" in the exporter moves the whole stage. Get the offset by comparing the first point in the `.trk` file with the same point in Blender. Without it the characters stand somewhere else.
- Place table and chair **from the figure**, not the other way round: the seated pose has a fixed offset.
- Chairs of the finish set differ from those of the start set, and the finish set stands about 1.17 times higher. Check each set alone.
- Start the animation about 114 m before the figure. With several laps make one trigger for each lap. Exception: birds get one trigger 26 m before the bird, because they fly off once. Where to put birds: [effects.md](effects.md), "Where to put them".
- Test the figure's box against the driven line like any other obstacle.

## Pacenotes

- Events in the `.dls`: 21 start, 22 finish, 23 split, 24 end of stage. Entry: `<IIf`, type, flags, distance; table pointer `p[5]`.
- `scripts/rbr_pacenote_draft.py` writes a first draft; have it driven and corrected.
- A first draft can come from the change of heading along the **driven line**, chicanes included:

| Change of heading | Call |
|---|---|
| to 22° | flat |
| to 32° | easy |
| to 42° | fast |
| to 55° | medium |
| to 70° | K |
| to 100° | square |
| to 140° | acute |
| above | hairpin |

- These limits are a [guess]. Radius, width and speed matter too, so a person must drive and correct the notes.
- Two corners in the same direction melt into one. Split them where the curvature falls below about 40% of the weaker corner.
- Community packs add calls with higher numbers. Players without the pack hear nothing for them, so say in the readme which pack is needed. See [the V3 co-driver pack](https://github.com/Smo-RBR/RBR-Janne-V3-Beifahrer) and [how to install pacenotes](https://luppisrbr.blogspot.com/p/how-to-install-pacenotes.html).
- Call numbers of the Janne V3 pack, left/right: flat 26/25, easy 5/6, fast 4/7, medium 3/8, K 2/9, square 1/10, hairpin 0/11, acute 2040/2041; flat minus 2056/2050, quick 2057/2051, easy-medium (EM) 2058/2052, plus 2059/2053, square plus 2263/2262, minus 2060/2054, two 102/112, round hairpin 2061/2055. Distances: 10-90 m = 149-157, 100 = 158, 120 = 159, 140 = 160, 150 = 161, 160 = 162, 180 = 163, 200 = 164, then every 50 m up to 500 = 170, 1000 = 175. Long-long 263, narrow gate 2214, bridge 27, "onto" 540-543, "to finish" 2105. Flags 0. Taken from existing stages and the linked pages, not tested in the game.
- 4082 ONTO, 4083 INTO and 4084 AND are built into `PaceNote.dll` [read from the file]. The text files of a pack do not list them, so a tool may call them unknown. They are not an error.
- On the second lap the same corner needs its own call.
- Notes that the user edits in the game with the NGPCarMenu plugin are not in `Maps` but in `Plugins/NGPCarMenu/MyPacenotes/<track name>/`: sections `[Pn]` with `type`, `distance` and `flag`. Never write there. They also hold the events 21-24, so after you move Start, Finish or End of Stage the file of the user still has the old distances. Whether the game reads events from it is unverified: tell the user which `distance` changed, above all type 24.
- That file is UTF-8 with CRLF: a header, `[PACENOTES]` with `count = N`, then the blocks `[P0]`, `[P1]`… with one blank line between them and `distance` with two decimals [measured].
- Before each export look for such a file that is newer than your notes, and compare the content, not the name. Take its calls over, but keep types 21-24 from the exporter. The game can also overwrite a file under the same name.
- If the driveline has changed since, convert the distances with `rbr_pacenotes.py FILE.ini --move-from OLD_LINE.npz --out NEW.ini`: keep a copy of the old line; the script will find the place of each note on it, and take the metre of the nearest point on the new line. The note stays at the same place on the road. Stop the export when start or finish in the notes differ from the driveline by more than 3 m [limit from one site].
- **Only the notes changed?** Blender is not needed: `rbr_pacenotes.py` puts the newest `pacenotes/*.ini` into the finished export, and the Pacenotes panel of `rbr_preview` edits that file ([scripts.md](scripts.md#pacenotes-panel)). By hand: append a new pacenote table to the end of the finished `.dls` and change only its counter `c[9]` and its pointer `p[5]`. Do it in every copy of the export, also in the one with characters. Then compare the notes in the `.dls` with the notes file: `rbr_check_export.py` does it, by type and distance. It leaves out type 24, which may differ on purpose. Counts agreed on one site, 118 = 118 [measured, not tested in the game].

## Replay cameras

These are made in Blender **before** the export.

- Settings: `cam.data.rbr_camera_settings` with `look_at_car`, `helicam`, `shake`, `follow_path`.
- One frame of the timeline is one metre of the driveline. Markers bound to cameras switch between them.
- An animated camera position is not exported. Use a fixed position with `look_at_car`; for a drone shot use `helicam` or `follow_path`.
- The first camera must cover the driveline from 0 m, not from the start line. Replays failed with the first camera at 150 m and the start at 44 m, and worked after the change [game]. `clip_start` changed in the same version, so the cause is not certain.
- Checked stages: the first camera starts at 0 m in three, at 0.6 m in one, and at 131 m in one official sample [measured]. So a late start does not always break replays, or nobody checked that one. It is still a more likely cause than `clip_start`: a working sample has 10 cameras with a clip of about 0.01 [inferred].
- Field of view: the exporter takes `camera.angle` as vertical and writes 4/3 of it into the `.dls` [measured]. A normal sensor gave 112°, which the user found too wide. Set `sensor_fit='VERTICAL'` and `sensor_height=20.25`; then a 24 mm lens gives 61°. The official samples mostly use 60°, range 10-90° [measured].
- Set `clip_start` to 0.1 [not confirmed in the game].
- A camera 0.45 m above the ground looked under the ground with a `clip_start` of 1.0, and not with 0.1 [renders]. Make preview renders with the same `clip_start` as the export, or you will not see this.
- Cameras stand on the verge, at least about 1 m off the carriageway [user wish, one site]. Test it by the ground class under the camera.
- Bound markers also override the camera of your preview renders: remove them in render scripts.
- `scripts/rbr_cameras.py` makes and checks such cameras; its choice has not been watched in the game.
- Test each camera every 2 m of its shot: rays to the centre and sides of the car at .9 m and to the wheels at .35 m. Count alpha textures correctly, or every bush blocks the view.
- Penalise anything large close to the lens. A score that worked: the share of the field around the car (±2.5-6.5 m, at .7 and 2.8 m height) hidden by objects nearer than 0.6 of the distance; its weight of 8 is a [guess]. Choose the sequence by dynamic programming, so that shots are not too short and do not jump across the road too often.
- Review a contact sheet: beginning, middle and end of every shot.
- If the user gives a fixed frame, use a static camera **without** `look_at_car`. Report the metres where the car is hidden and shorten the shot next to it.
- The choice of cameras depends on the scene. After you move or add objects, run it again.
