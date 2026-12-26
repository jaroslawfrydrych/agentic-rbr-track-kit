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
- In the Bisanne sample, End of Stage lies 99.9 m after Finish and the two STOP boards stand about 5 m **after** End of Stage [measured]. So put End of Stage a few metres before the boards. The reference project uses 8 m; this is not confirmed in the game.
- STOP boards stand before the finish table, so that the car stops next to the marshals.

## Boards

- Compute every pair from the driven line: take the point at the wanted distance, its direction, and the line at a right angle to it. Both boards lie on that line. Placing them by eye gives crooked pairs.
- Start, finish-warning, finish, STOP and end boards stand on the asphalt at its edge, with the **whole** stand on the asphalt. Other signs stand on the verge or pavement.
- Test the complete foot, not its centre, against road, kerb, wall and other objects.
- Build: tube frame with a crossbar about .15 m above the ground; the sheet is tied in the corners and leaves a small gap to the frame. A plain floating rectangle looks wrong.
- Front and back are different. Do not mirror text on the back.
- A sheet is one face with backface culling off, or two faces with a real gap. Two faces at the same place flicker.
- Draw boards yourself. Official symbols are simple shapes; logos of sponsors need permission.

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
- Stacks stand on the road. The road mesh runs straight on below them.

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
