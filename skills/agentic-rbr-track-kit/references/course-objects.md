# Start, finish, boards, tyres and people

Everything the organiser puts on the real road. It is an overlay: it never changes the road mesh.

Labels: **[game]** seen in the game, **[measured]**, **[code]** read from a file, **[guess]** eyeballed or not tested in the game.

## Order on the course

| Place | What stands there |
|---|---|
| Time control before the start | yellow clock boards at the entry of the zone, red clock boards at the control, tent, extinguisher, marshals |
| Before the start | start warning board, tent or shelter, extinguisher, waiting cars, tape |
| Start line | two start boards on one line, two photocells behind them, marshal table, start clock |
| Along the stage | chicanes, tape, spectators, marshal posts, split |
| Before the finish | finish warning board |
| Flying finish | two finish boards on one line, two photocells just before them |
| Between finish and STOP | countdown boards with three, two and one stripe |
| STOP | two STOP boards, **then** the marshal table, tent, extinguisher |
| After STOP | end-of-control boards |

Take the real positions from onboard video and the rules of the event. A rally of another country or year may use other boards.

### Standard event set
Every stage gets this set, unless the user or the evidence says otherwise. Use the bundled objects.

1. **Boards** for time control, start, finish, countdown 3-2-1, STOP and end of control, in the order of the table above. Boards for radio points where the stage has them.
2. **Three staffed points**: time control, start and STOP. Each has a tent, an extinguisher and a group of marshals; start and STOP also have a table. Photocells stand at the start and at the finish.
3. **Animated game characters** at these points, added after **every** export: [post-export.md](post-export.md). The bundled `person` officials do not move: they fill the group around the animated ones.
4. **Advertising banners**, a few, near the start, the finish and the places where spectators stand.
5. **Tyre marks** on asphalt, concrete and setts, see "Tyre marks".
6. **A white `e46_compact`** waiting in the queue before the start.
7. **Feather flags** at the start, at the finish and at spectator zones, a **national flag** in each group of spectators, and **birds** on the road in 2 open spaces unless the user names the places: [effects.md](effects.md), "Where to put them".

**What decides**, strongest first: evidence from the event; a decision of the user; this set; the distances below. The set is a default, not evidence: write each item you place without evidence into a change in `knowledge/changes/` as "kit default". Show the plan from above before you build it.

**A stage that already exists:** compare it with the set, list what is missing in `docs/REVIEW.md` and propose it to the user. Do not move, replace or remove an accepted object because of this list, also when its distance differs from the regulations.

### Distances in the regulations
From the [FIA regional rally regulations 2023](https://www.fia.com/sites/default/files/221208_2023_fia_regional_rally_sporting_regulations.pdf), articles 42 and 49 and appendix I. National rules and other years may differ. The regulations want them "as near as practically possible".

| Control | Boards in driving order |
|---|---|
| Time control alone | yellow clock, at least 25 m, red clock, 25 m, end of control |
| Time control and start | yellow clock, at least 25 m, red clock, 50-200 m, red start flag, 25 m, end of control |
| Finish and STOP | yellow chequered flag, 100 m, red chequered flag (flying finish), at least 200 m, red STOP, 25 m, end of control |
| Radio or medical point | yellow warning, 100 m, blue sign |

- Yellow means the zone begins, red means the control itself, beige with three diagonal stripes means the zone ends.
- Barriers stand on both sides, at least 5 m before and after a control.
- Between flying finish and STOP there are no bends that tighten or surprise, and no obstacles.
- `rbr_line` puts End of Stage 100 m after Finish by default. STOP then stands closer than the 200 m of the regulations. If the road allows more, set `end_m` in `stage.json`; otherwise tell the user. Never shift the boards past End of Stage.
- Countdown boards are not in these regulations. On the stage this kit comes from they stood on both verges between finish and STOP, three stripes first, then two, then one [one site]. Take the spacing from evidence or ask the user.

### Queue before the start
- The E46 stands on the road side of the queue, faces the start. Its bundled texture shows names, a start number, flags and stickers: replace the texture if they do not belong on your stage. On the source stage its front is about 22 m before the start line [one site, not tested in the game].
- It is a **fixed** obstacle. It must stand behind the place where the player's car appears (`Car Location`), never between that place and the start line, and never on the part of the line the car drives.
- `rbr_check_drive` follows the line from its first point, so it reports a car that stands on the line before the start [measured on the demo stage]. Read the metres: hits that end before the player's car are expected. Do not hide them with `--ignore`, because that would also hide a hit on another lap.
- `rbr_line` starts the stage 10 m along the line by default, which leaves no road behind the player for a queue. Set `start_m` in `stage.json` so that flat road for the whole queue lies before the start, for example 35 for one car [guess], or stand the car on a road or pavement next to the start.
- If the driven line passes this place again on another lap, keep the car body clear of it, and run `rbr_check_drive`.

### Start
- The car starts near one side of the road, usually beside the marshal table, not always in the middle. Look at the onboard video.
- Put the table on the asphalt against the kerb or edge, within reach of the car window.
- The tent stands before the start line. Leave the way of the car free, including the mirrors.
- Two start boards stand on one line, one on each side.
- The start clock of one site stands on the asphalt behind the right start board: 1.5 m past the start line, 2.3 m right of the driven line, about 0.9 m from the side of the car [placed by the user, ±0.3 m].

### Finish and STOP
- Order along the line: Finish, STOP boards, End of Stage. In the Bisanne sample End of Stage lies 99.9 m after Finish and the STOP boards stand 4.8 m **before** End of Stage; in the East-West sample the distances are 217 m and 24.6 m [measured]. On a stage of the original game End of Stage lies 155 m after Finish and the STOP marshals stand 36 m before it [measured]. So put the boards about 5-35 m before End of Stage; more is fine where the road ends later. The reference project had End of Stage 8 m before the boards: the game ended the stage before the car reached STOP [game]. The new order has not been driven there yet, so test this early.
- What starts the STOP effect in the game is unverified; it may be a full stop after Finish. The exporter has events for Finish and End of Stage, none for STOP.
- **The road ends at a closed gate:** put End of Stage just before the gate (`end_m`), with STOP before that, and let the line go on straight through the gate for at least 20 m. The car never drives that part. The user asked for this on the reference project, with End of Stage 9.6 m before the gate, 52 m after STOP and 25 m of line behind it [one site, not tested in the game].
- STOP boards stand before the finish table, so that the car stops next to the marshals.

## Boards

- Compute every pair from the driven line: take the point at the wanted distance, its direction, and the line at a right angle to it. Both boards lie on that line. Placing them by eye gives crooked pairs.
- Start, finish-warning, finish, STOP and end boards stand on the asphalt at its edge, with the **whole** stand on the asphalt. Other signs stand on the verge or pavement. This differs between events: on a second stage the user wanted the finish boards on both sides **off** the asphalt [user decision, one site]. Follow the onboard video of your event.
- Test the complete foot, not its centre, against road, kerb, wall and other objects.
- Beside a hedge, test the whole outline of the board against the **visible** mesh, not the collision shape: branches stuck out about 0.3 m beyond it [measured, one site].
- Build: tube frame with a crossbar about .15 m above the ground; the sheet is tied in the corners and leaves a small gap to the frame. A plain floating rectangle looks wrong.
- Front and back are different. Do not mirror text on the back.
- A sheet is one face with backface culling off, or two faces with a real gap. Two faces at the same place flicker.
- Exported materials show from both sides, so print on a single sheet appears mirrored from behind. Put a blank plate a few centimetres behind the printed face [checked in Blender renders, not in the game].
- A sign that is also on photos from another season is permanent; keep it. Do not guess text that you cannot read: one guess was wrong and the user corrected it.
- Use real sign artwork, not a sketch from memory. The kit has a set of boards, see "Bundled objects". Logos of sponsors need permission.

## Bundled objects

`scripts/rbr_assets.py` places ready objects from `assets/objects/`. Call it from `tools/scene_extra.py`:

```python
import rbr_assets as A
z = lambda x, y: ground.z(x, y)
A.vehicle('e46_compact', x, y, z(x, y), rot)
A.board('finish', [(x1, y1, z(x1, y1), rot), (x2, y2, z(x2, y2), rot)])   # one call per kind, all places
A.ad_frame('motodesk', [(x, y, z(x, y), rot)])                            # standing
A.banner('frydrych_racing', x, y, z(x, y), rot, above=.3)                 # hanging on a fence or wall
A.course('delineator_right', [(x, y, z(x, y), rot)])                      # posts, arrows, railing, tent ...
A.tyres('mixed', [(x, y, z(x, y), rot)], count=4)                     # stack of tyres
A.site_fence([(x, y, z(x, y)), ...], (0, 1, None))                   # joints of one row, 3.5 m apart
```

| Function | Names | Behaviour |
|---|---|---|
| `vehicle` | `e46_compact` (rally car), `estate_white`, `estate_grey`, `estate_navy`, `estate_silver`, `pickup`, `ambulance`, `fire_engine`, `trailer` (farm trailer) | fixed; the e46 has 2,778 triangles, the trailer 1,418, the others 772-872 |
| `board` | `radio_warning`, `radio_point`, `stop`, `finish_warning`, `finish`, `start`, `end`, `time_control_warning` (yellow clock), `time_control` (red clock) | movable, `TRAFFIC_CONE` |
| `ad_frame` | `frydrych_racing`, `motodesk` | 3.2 × 1 m stand, printed on both sides, movable, `BANNER_FENCE` |
| `banner` | same logos | 3.2 × 1 m, printed on the front, no collision of its own: the fence or wall behind has it |
| `course` | `delineator_left`, `delineator_right`, `arrows_left`, `arrows_right`, `hazard_left`, `hazard_right`, `warning`, `bale`, `bench`, `crowd_barrier` (steel, 2.1 m) | movable, `TRAFFIC_PIG` |
| `course` | `cone`, `photocell`, `extinguisher`, `countdown_3`, `countdown_2`, `countdown_1` | movable, `TRAFFIC_CONE` |
| `course` | `barrier`, `table`, `whiteboard` | movable, `BANNER_FENCE` |
| `course` | `tent`, `rail`, `logs`, `pallets`, `toilet`, `bin`, `barrier_arm` | fixed |
| `tyres` | `mixed`, `dark`, one colour, or a tuple of colours from the bottom, such as `('red', 'white')`. Colours: `black`, `charcoal`, `grey`, `white`, `red_yellow_band`, `yellow_orange`, `yellow`, `red`, `dark_red`, `orange`, `pink`, `rust`, `brown`, `teal` | movable, `LOG`; needs the texture `tyre` from `rbr_textures.py` first |
| `person` (described in winter clothes; summer and autumn sets exist for all) | `film` (films with a phone), `hood`, `woman`, `red` (backpack, arms folded), `parka` (looks at a phone), `child`, `marshal` (orange vest), `media` (green vest, camera), `senior` (flat cap, scarf, white beard), `cup` (woman with a hot drink), `teen` (grey hood), `wave` (one arm up), `big` (beard, arms folded), `radio` (green vest, radio), `girl`; stage officials in an orange MARSHAL vest: `starter` (cap, wooden pole), `timer` (writes in a notepad), `clerk` (tall, clipboard, camouflage trousers), `control` (hands over the time card), and `starter2`, `timer2`, `clerk2`, `control2`: same mesh, another face and other clothes | fixed, soft `SPECTATOR` shape that ends the stage |
| `site_fence` | one row of mesh panels, 3.5 × 2 m; sheet `0`-`5` = black sheet with its own folds, `None` = bare mesh | panels and feet movable, `TRAFFIC_PIG` |

- Coordinates are local (minus the origin in `stage.json`), `rot` in radians. The front of a vehicle is +X and its origin lies under the rear axle. The front of boards, stands and banners is −Y: for a driver with heading `h` use `rot = h - pi/2`.
- `delineator` is the flat red and white post on a black foot that a car can drive over. For `delineator` and `hazard`, left and right is the side of the road the object stands on. For `arrows` it is the direction the arrows point.
- `photocell` and `extinguisher` are light: the car knocks them over [checked in the settings, not in the game]. The lenses of the photocell look at −Y. Point them across the road: for a driver with heading `h` use `rot = h` on the left side of the road and `rot = h + pi` on the right side. The box is 0.24 × 0.12 × 0.075 m on a tripod, 0.62 m high in total, sizes eyeballed from photos. Its label is blank; the real ones carry the logo of a timing company.
- `tyres` also takes `physics='TRAFFIC_PIG'` for heavy stacks and `low=True` for 1 or 2 loose tyres; without `low` it refuses fewer than 3, see "Tyres" below. The texture has 8 strips. A `tyre.png` made by an older kit has 4: `tyres` stops and asks you to draw it again.
- `whiteboard` and `toilet` face −Y and are blank. `barrier_arm` is a closed gate arm of about 6 m, its cabinet at +X. Their sizes are eyeballed from photos of one stage; the arm does not move and stops a car.
- `tent` is a navy 3 × 3 m pop-up tent, 3.1 m high. The roof has no collision, the four legs stop a car. Another colour: change `c` in `_tent`. On the stage this kit comes from, a tent and an extinguisher stood at every marshal point: time control, start and stop [one rally].
- `countdown` is an upright white plate of 0.54 × 0.9 m, its lower edge 0.22 m above the ground, on a wooden post of 1.2 m, with three, two or one thin black stripe falling to the right [drawn after onboard video, sizes eyeballed]. It stands on the verge.
- `warning` is a blank yellow plate: print your own text on it. `rail` is a yellow bridge railing, 7 m long, on a concrete edge of 8 m: the concrete sticks out 0.5 m past the last post at both ends (user decision; the size is eyeballed). Both have a collision.
- `arrows` is a white board of 2.4 x 0.6 m with five red chevrons over its whole height, no black frame, as on Polish roads (drawn after photos, sizes eyeballed).
- `bench` is a park bench with cast-iron sides, 1.65 × 0.6 × 0.75 m and 264 triangles. People sit facing −Y, the back is at +Y. The length is measured on an orthophoto (±0.1 m), the rest is eyeballed from photos. For a picnic table put two of them 0.8 m from its centre, backs outwards [eyeballed].
- `site_fence` takes the joints of one row, ends included, one point more than panels. It adds the feet and the clamps. Joints must be 3.5 m apart (±.02 m) and differ by at most .1 m in height, otherwise it stops with a message. The front of the sheets faces right when you walk along the row. A short list of sheets repeats; vary the numbers, because equal neighbours look copied. The panel size comes from a user, the folds and eyelets are eyeballed from photos [one site].
- `person` is a spectator or official with one 512 × 1024 texture; 1,200-1,460 triangles in every season [measured]. The clothes of the winter set and the poses follow photos and onboard video of a December rally in Warsaw [eyeballed]. The summer and autumn clothes are designed, not copied from photos. `scripts/rbr_people.py --season summer|autumn|winter` makes the mesh and the texture. The shipped winter textures are refined by hand, so the script never overwrites an existing winter picture; summer and autumn pictures are drawn and a run replaces them. On a bare head the forehead and the hairline are painted on the head; the hair mesh starts about 1 cm inside the painted hair. Keep it so: skin painted on the hair mesh shows a seam. For another colour or pose change `PEOPLE` there and run it with `--only NAME`; for a trial use `--out FOLDER`. Which clothes a stage gets: "People" below. The vests carry the English word only: print the local word (such as SĘDZIA) on a copy of the texture, between the two bands. Call it once per person: `A.person('film', x, y, z(x, y), rot, scale=.97)`.
- Every `person` has a light version, about 300 triangles [measured], same pose, size, material and texture. **Full figures stand only up to 5 m from the driving line, everybody farther away is light** [user decision]. `A.person` measures the distance to `model/line.npz` and chooses by itself; `far=True` or `far=False` overrides it. Without that file everybody is full, so build the line first. In renders the light one is close to the full one at 15 m and practically the same at 30 m [eyeballed]. The choice is made when you place the person: the Near/Far border of an Object Block is 1500 m [code], so the game does not switch them on a compact stage. Neither version is tested in the game.
- For a movable object give the **highest** ground under its foot as `z`, not the ground at its centre. On a slope the centre value sinks one side into the ground.
- Vehicles do not tilt. Put them on flat ground.
- The six older cars and vans were redrawn on 2 January 2027. An existing file in `model/textures/` is kept, so a project that used the old ones must delete its copies of `estate_white.png`, `estate_grey.png`, `estate_navy.png`, `pickup.png`, `ambulance.png` and `fire_engine.png` once: the old pictures do not fit the new shapes. The textures of these cars and of `estate_silver` were then refined by hand on the same layout [user]; maker's badges and number plates are painted over.
- Keep a hanging banner at least 2 cm in front of the fence. `rbr_check_overlap` reports it as floating, which is correct: run the check with `--ignore banner_`.
- Your own logo: put a 1024 × 512 picture at `model/textures/banner_NAME.png` and use `NAME`.
- To see everything once, put `import rbr_assets as A; A.demo(lib, ground)` into `tools/scene_extra.py` of a demo stage.
- Exported with 0 errors and 0 warnings, both sides checked on renders [measured]. These exact models are not tested in the game; the same kinds of objects stood in a stage that a user drove and accepted. The size of the board frame is partly eyeballed.
- The logos belong to Frydrych Racing and MotoDesk. Use them as examples; on a public stage ask the owner, or use your own.
- The e46 is the kit author's own model, shared under the licence of the kit. Its badges are plain silver discs without a maker's logo.

## Posts against cutting, arrows and bridges

- **Posts against cutting** stand at the inner edge of a corner, where cars would leave the road. Take the side and the place from onboard video; a post on the wrong side invites the cut it should stop. The stripes fall towards the road.
- **Arrow boards** stand on the outer side of the corner, face the driver and point into the corner. Check the direction in a picture from the driver's seat.
- **Bridge or culvert**, in driving order: warning plate, tyre stacks, railing. A warning always stands **before** the object, never on it or in it.
- Keep the railing and the things that protect it apart. On one site the plate and the stacks stand at least 4.3 m before the middle of a short railing [eyeballed, one site]. Measure your railing and test the outlines.
- Look for an onboard of a car that started late: it shows the dirt that others carried onto the road.

## Movable objects

Presets and the general set-up: [exporter.md](exporter.md), section 6.

| Preset | In official samples [measured] | Behaviour |
|---|---|---|
| `TRAFFIC_CONE` | rally boards | light |
| `BANNER_FENCE` | advertising stands | collides, but no mass is felt [game] |
| `STREET_SIGN` | road signs, start clock | collides, but no mass is felt [game] |
| `TRAFFIC_PIG` | concrete fence foot | heavy and still movable; as a low tyre stack it overturned the car [game] |
| `LOG` | logs | lighter; the kit uses it for tyre stacks, see below |

- For something the driver should respect but can push, such as a concrete block or a heavy fence, use `TRAFFIC_PIG`.
- For something that must not move, use a static shape.
- Road signs, small posts, light fences and thin trees near the road: a second user found them wrong as fixed objects and asked for heavy movable ones, `TRAFFIC_PIG` [user decision, one site]. The driver feels the hit and the object falls. Large trees, walls and buildings stay fixed.
- Many movable objects were not the cause of a low frame rate: a package without its roughly 430 movable objects gained nothing [game, one site, limited by the graphics card]. Another accepted stage has 1,372 [measured]; nobody measured the frame rate there.
- Scenes made with the old add-on store the kind as a number: `obj["rbr_object_settings"].to_dict()["interactive_object_kind"]`; 1 cone, 2 pig, 3 sign, 6 banner, 7 log [code].

### Temporary fence
`rbr_assets.site_fence` builds it with these rules, see "Bundled objects".

- Panel and foot are separate objects, both heavy. One foot under each joint, not two.
- Their collision shapes must not touch, or they push each other away at the start: for example foot up to .15 m, panel from .17 m.
- End the row about .35 m before a wall. No foot or panel reaches onto the driven road.
- The mesh of the panel is one alpha plane with backface culling off, plus a box frame. Two parallel planes show double bars.

### Steps and invisible ramps
A movable object must not stand partly inside a kerb, a step or an invisible ramp: it jumps when the stage loads. Check the outline of each object against all collision ground. Move the **whole** ramp back behind the outline; do not cut a hole in it.

### Tyres
- **Collision of a stack:** a light touch with a rear wheel overturned the car [game]. That stack was a `TRAFFIC_PIG`, 2 tyres (0.4 m) high, with an 8-sided shape partly inside the visible tyre. Probably the wheel climbed it [guess].
- `rbr_scene_lib.tyre_stack` therefore uses at least 3 tyres (0.6 m), a 12-sided shape 6 cm wider than the tyre (radius 0.37 m, 24 vertices, 44 triangles) and the lighter preset `LOG`. Stacks of 3 tyres with this shape and preset stood in a stage that the user drove and accepted [game]. Nobody reported a touch with a rear wheel, so still ask the user to brush a stack.
- On another occasion the user found `LOG` stacks too light and asked for heavy ones again [user decision, one site]. The answer was `TRAFFIC_PIG` with the new shape: at least 3 tyres, 12 sides, radius 0.37 m [not tested in the game]. The overturned car above was the old low shape, so the risk is open: tell the user, and test a touch with a rear wheel.
- Take position, number and height of stacks from video, not from imagination.
- Chicane stacks stand on the road, placed from the road axis. The road mesh runs straight on below them. Stacks at a corner apex usually stand on the grass by the kerb.
- In a hairpin the driven line turns round **behind the last stack**. Measure the clearance of every gate from the car body, not only from the line.

## Tyre marks

Marks show where cars brake and turn. They are flat strips above the road, without collision and without a cast shadow.

**On asphalt, concrete and setts. Never on gravel, dirt or grass:** tyres leave no rubber marks there. None on rough hexagonal slabs [user decision, one site]. A mark ends where the hard surface ends, also on a short gravel or dirt patch. Test the surface under every point of every mark, not only the first one. Test what the player sees, not only the base surface: gravel or sand blended over asphalt still counts as asphalt in the mesh data. The surface alone is no reason for a mark: the table below decides where.

**Where** [rules set by the user on one site, approved as top-down pictures, not tested in the game]:

| Place | Marks |
|---|---|
| Start | from where the car stands, short and weak |
| Hard braking | from the first metre of braking, fading towards the turn-in |
| Tight, slow corner or hairpin | on the arc, outer wheel stronger; in hairpins extra marks on slightly different lines |
| Fast corner, gentle bend | none |
| Square of setts or slabs | many: they pick up rubber fast. No wide band along the driven line |
| Hexagonal concrete slabs | none |

- Follow the line a rally car really takes, not the middle of the road and not the raw driveline. Compute it between the road edges and the tyres, then get speed from curvature: braking points and slow corners come out of the speed. Check the lap time against the onboard.
- Numbers that worked on one site: 6.7 m/s² sideways, 3.7 m/s² when accelerating, 10 m/s² when braking, 42 m/s top speed. The model gave 145.2 s for a part that took 146.3 s on the onboard [measured], and braking started 2 to 3 m from the two places the user marked. Corners faster than 40 km/h got no marks, on open squares 32 km/h [user decision, one site].
- Compare braking points with several cars on video; before a chicane they start earlier than you expect.
- In hairpins and chicanes add a few marks on slightly different lines, as from other crews. Every line must be drivable: check clearance to edges and tyres, and the radius. Remove marks that come from a side no car comes from.
- Start and end the marks of a hairpin at about the same height on both sides.
- With more than one lap, do not draw the same corner twice.
- No wide dark band for the driving line: the user rejected it as unnatural.
- Subtle but visible. Vary length, strength and side offset; both wheels of one car share them. Leave clean road between groups.
- Before you put the marks in the scene, show the user the whole route **from above**, in tiles. Driving views hide wrong lines.

**How:**

- `scripts/rbr_tyre_marks.py` does all of this and draws the plan from above. Its path and speed match the marks the user approved on one site [measured]; it does not know which corners the user wants bare: list those in `sources/route/tyre_marks.csv`.
- Two strips, .75 m left and right of the car's path, each about .2 m wide, .015 m above the road [guess].
- Crossing marks need different heights, or they flicker: `.015 + .001*(j % 5)` for mark number `j` [guess].
- Texture: U covers the **whole** mark once (it builds up slowly and fades at the end), V goes across. Use dark grain, not an even half-transparent grey band. Several rows of different strength in one image give the variety.
- Leave the marks out of the shadow map.
- Rebuild them after every change of line, surface or tyres.

## People

- **Find the spectators before you place them.** Watch every onboard from start to finish, then photos and trackside films, and note in the route table: metre, side of the road, number of people, behind what they stand, flags, marshals, clothes. Compare several runs: people move between cars. Typical places are corners, chicanes, jumps, junctions, start and finish, but that is only where to look, not proof. Tape alone does not prove that people stood there. Where the material shows nobody, place nobody, or ask the user.
- Spectators stand behind the fence or tape, never in front of it. Marshals stand at the time control, start, STOP and posts, on their feet beside the table and clear of the car. Marshals in orange vests, the chief in another colour [one rally]; the regulations ask for a chief who can be recognised.
- Turn people towards the road, with a random deviation. Vary pose, height and clothes; no even spacing.
- **Clothes follow the season and the real weather of the rally**, as seen in the reference material: short sleeves, shorts and caps in summer; the winter set with hats, scarves and thick jackets in winter. Set `season` in `stage.json` (`summer`, `autumn`, `winter`, `snow`; default `summer`); winter and snow share one set. When people in the material are dressed differently from the calendar, set `clothes` too, with the same values: it wins for people only. Use `autumn` for spring and for a cold or rainy summer day. One stage has one set; do not mix a winter hat with shorts.
- **Faces stay the same in every season.** The bundled people are Polish, with fair skin [user decision]. For a rally elsewhere ask the user.
- **Safety marshal:** a group of spectators has one marshal with it, `marshal` (orange vest) or `radio` (green vest), when the material shows marshals at such groups. He or she stands at the edge of the group, at the tape, on the safe side. The material shows none: none. It is unclear: ask the user, with a map of the groups. The vest colour follows the material.
- **National flag:** flags belong to spectators, so place them together with the people, never alone. Only some groups have one, at most one flag per group: one person `wave` with the animated flag (`rbr_effects.hand_flag`) in the raised hand. Take the groups from the material; if it shows no flags, choose a few of the larger groups and tell the user which [user decision: "sometimes"]. On a stage in Poland it is the white and red Polish flag, 8:5, white on top: `hand_flag('poland', ...)`. For another country draw its flag: `rbr_effect_textures.py bands` makes horizontal bands, anything else needs your own picture. Officials and marshals do not wave flags. How to fit it into the hand: [effects.md](effects.md), "Flags".
- Static people are an Object Block with sway amplitude 0. Their collision: [exporter.md](exporter.md), section 6.
- Moving marshals and other animations need a step after the export: [post-export.md](post-export.md).

## Banners

- Few and believable: on the fence or tape near start, finish and spectators, facing the road. Copy real places when photos show them.
- The upper edge stays below the upper edge of the fence; the lower edge stays at least 4 cm above the cap of a low wall [one site]. No post goes through the sheet.
- Standing A-frame banners: on grass only, with the foot at least 15 cm from the road [one site].
- A banner never hides a board, a marshal or the view into a corner.
- Whose logos you may use: "Bundled objects".

## Check

- Standard event set: every item is placed, or a spec in `knowledge/specs/` says why not.
- Order along the line: time control, waiting car, player's car, start; then finish, countdown 3-2-1, STOP, End of Stage.
- Drive line against every outline: nothing stands in the way of the car except the obstacles you planned.
- Pairs of boards: angle to the line 90°, same distance along it.
- Every foot lies on the ground: no gap, not sunk.
- Every foot stands on the right surface. Look up the ground class under each post, not only under the middle of the object: signs belong on grass or pavement, not on the carriageway.
- Boards and banners on a fence: check that fence, posts and the low wall with its cap do not cut through the outline of the board. The lower edge can go into the wall even when the height of the fence is right.
- Send pictures of the start, finish and STOP from the driver's seat, and compare them with the onboard video.
