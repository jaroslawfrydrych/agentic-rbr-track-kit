# Start, finish, boards, tyres and people

Everything the organiser puts on the real road. It is an overlay: it never changes the road mesh.

Labels: **[game]** seen in the game, **[measured]**, **[code]** read from a file, **[guess]** eyeballed or not tested in the game.

## Order on the course

| Place | What stands there |
|---|---|
| Before the start | start warning board, tent or shelter, waiting cars, tape |
| Start line | two start boards on one line, marshal table, start clock |
| Along the stage | chicanes, tape, spectators, marshal posts, split |
| Before the finish | finish warning board |
| Flying finish | two finish boards on one line, photocells |
| STOP | two STOP boards, **then** the marshal table |
| After STOP | end-of-control boards |

Take the real positions from onboard video and the rules of the event. A rally of another country or year may use other boards.

### Start
- The car starts near one side of the road, usually beside the marshal table, not always in the middle. Look at the onboard video.
- Put the table on the asphalt against the kerb or edge, within reach of the car window.
- The tent stands before the start line. Leave the way of the car free, including the mirrors.
- Two start boards stand on one line, one on each side.

### Finish and STOP
- In the Bisanne sample, End of Stage lies 99.9 m after Finish and the two STOP boards stand about 5 m **after** End of Stage [measured]. So put End of Stage a few metres before the boards. The reference project uses 8 m. In its game test on 2026-12-24 the stop zone did not work [game]; the fix has not been driven yet, so test this early.
- STOP boards stand before the finish table, so that the car stops next to the marshals.

## Boards

- Compute every pair from the driven line: take the point at the wanted distance, its direction, and the line at a right angle to it. Both boards lie on that line. Placing them by eye gives crooked pairs.
- Start, finish-warning, finish, STOP and end boards stand on the asphalt at its edge, with the **whole** stand on the asphalt. Other signs stand on the verge or pavement.
- Test the complete foot, not its centre, against road, kerb, wall and other objects.
- Build: tube frame with a crossbar about .15 m above the ground; the sheet is tied in the corners and leaves a small gap to the frame. A plain floating rectangle looks wrong.
- Front and back are different. Do not mirror text on the back.
- A sheet is one face with backface culling off, or two faces with a real gap. Two faces at the same place flicker.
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
```

| Function | Names | Behaviour |
|---|---|---|
| `vehicle` | `e46_compact` (rally car), `estate_white`, `estate_grey`, `estate_navy`, `pickup`, `ambulance`, `fire_engine` | fixed; the e46 has 2,778 triangles, the others 702-796 |
| `board` | `radio_warning`, `radio_point`, `stop`, `finish_warning`, `finish`, `start`, `end` | movable, `TRAFFIC_CONE` |
| `ad_frame` | `frydrych_racing`, `motodesk` | 3.2 × 1 m stand, printed on both sides, movable, `BANNER_FENCE` |
| `banner` | same logos | 3.2 × 1 m, printed on the front, no collision of its own: the fence or wall behind has it |

- Coordinates are local (minus the origin in `stage.json`), `rot` in radians. The front of a vehicle is +X and its origin lies under the rear axle. The front of boards, stands and banners is −Y: for a driver with heading `h` use `rot = h - pi/2`.
- Vehicles do not tilt. Put them on flat ground.
- Keep a hanging banner at least 2 cm in front of the fence. `rbr_check_overlap` reports it as floating, which is correct: run the check with `--ignore banner_`.
- Your own logo: put a 1024 × 512 picture at `model/textures/banner_NAME.png` and use `NAME`.
- To see everything once, put `import rbr_assets as A; A.demo(lib, ground)` into `tools/scene_extra.py` of a demo stage.
- Exported with 0 errors and 0 warnings, both sides checked on renders [measured]. Not tested in the game. The size of the board frame is partly eyeballed.
- The logos belong to Frydrych Racing and MotoDesk. Use them as examples; on a public stage ask the owner, or use your own.
- The e46 is the kit author's own model, shared under the licence of the kit. Its badges are plain silver discs without a maker's logo.

## Movable objects

Presets and the general set-up: [exporter.md](exporter.md), section 6.

| Preset | In official samples [measured] | Behaviour |
|---|---|---|
| `TRAFFIC_CONE` | rally boards | light |
| `BANNER_FENCE` | advertising stands | collides, but no mass is felt [game] |
| `STREET_SIGN` | road signs, start clock | collides, but no mass is felt [game] |
| `TRAFFIC_PIG` | concrete fence foot | heavy and still movable [game] |
| `LOG` | logs | not tested |

- For something the driver should respect but can push, such as a tyre stack or a heavy fence, use `TRAFFIC_PIG`.
- For something that must not move, use a static shape.
- Scenes made with the old add-on store the kind as a number: `obj["rbr_object_settings"].to_dict()["interactive_object_kind"]`; 1 cone, 2 pig, 3 sign, 6 banner, 7 log [code].

### Temporary fence
- Panel and foot are separate objects, both heavy. One foot under each joint, not two.
- Their collision shapes must not touch, or they push each other away at the start: for example foot up to .15 m, panel from .17 m.
- End the row about .35 m before a wall. No foot or panel reaches onto the driven road.
- The mesh of the panel is one alpha plane with backface culling off, plus a box frame. Two parallel planes show double bars.

### Steps and invisible ramps
A movable object must not stand partly inside a kerb, a step or an invisible ramp: it jumps when the stage loads. Check the outline of each object against all collision ground. Move the **whole** ramp back behind the outline; do not cut a hole in it.

### Tyres
- Take position, number and height of stacks from video, not from imagination.
- Chicane stacks stand on the road, placed from the road axis. The road mesh runs straight on below them. Stacks at a corner apex usually stand on the grass by the kerb.
- In a hairpin the driven line turns round **behind the last stack**. Measure the clearance of every gate from the car body, not only from the line.

## Tyre marks

Marks show where cars brake and turn. They are flat strips above the road, without collision and without a cast shadow.

- Two strips, .75 m left and right of the car's path, each about .2 m wide, .015 m above the road.
- Crossing marks need different heights, or they flicker: `.015 + .001*(j % 5)` for mark number `j`.
- Follow the driven line. Start before the braking point and end where the car turns in; in a hairpin the marks lie on the arc itself.
- Before a chicane they start earlier than you expect. Watch several cars.
- Smooth concrete slabs and setts take rubber quickly, so they get more marks than old asphalt.
- Texture: U covers the **whole** mark once (it builds up slowly and fades at the end), V goes across. Use dark grain, about 44,44,46, not an even half-transparent grey band.
- Vary length, strength and side offset. Leave clean road between groups.

All numbers are from one site [guess]; compare with your video.

## People

- Spectators stand behind the fence or tape, never in front of it. Marshals stand at posts, table, start and STOP.
- Turn people towards the road, with a random deviation. Vary pose, height and clothes; no even spacing.
- Clothes match the season.
- Static people are an Object Block with sway amplitude 0. Their collision: [exporter.md](exporter.md), section 6.
- Moving marshals and other animations need a step after the export: [post-export.md](post-export.md).

## Check

- Drive line against every outline: nothing stands in the way of the car except the obstacles you planned.
- Pairs of boards: angle to the line 90°, same distance along it.
- Every foot lies on the ground: no gap, not sunk.
- Send pictures of the start, finish and STOP from the driver's seat, and compare them with the onboard video.
