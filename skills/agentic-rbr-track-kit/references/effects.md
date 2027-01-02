# Moving effects: flags and birds

Nothing in this file is confirmed in the game yet, except where it says so. Amplitudes and frequencies are estimates from the add-on preview.

| Effect | How it moves | Made by | In the export |
|---|---|---|---|
| Feather flag on a pole | sway of an Object Block | `rbr_effects.feather_flag` | yes |
| Flag waved by a spectator | sway, the stick moves too | `rbr_effects.hand_flag` | yes |
| Birds that fly off the road | character of the game | `rbr_characters`, kind `bird` | no, added after the export |

## Rules

- Your own mesh and your own texture. Look at other stages to learn what an effect looks like; do not copy their files, and do not break the protection of encrypted ones.
- Stage data (places, which logo) goes to your scene script or a CSV file, never into `rbr_effects.py`.
- Ask the user which logos the feather flags may show. For the places use the table below.

## Where to put them

Default for a stage you generate [user decision]. A place the user names, or one seen in the reference material, comes first.

| Effect | Place |
|---|---|
| Flag waved by a spectator | only where spectators stand, in a raised hand, in some groups, at most one per group. National flag of the country of the stage; in Poland the bundled `poland`. See "People" in [course-objects.md](course-objects.md) |
| Feather flags | at the start, at the finish and at spectator zones; elsewhere only where the reference material shows them |
| Birds | on the road. Ask the user where. No answer: one flock in each of 2 different open spaces that the route crosses, such as a square, a yard or a wide junction, on the driven line |

- Write every place you chose yourself into a change in `knowledge/changes/` as "kit default" and show it on the plan from above.
- On a stage that already exists propose the missing ones; do not add or move them without asking.
- No open space on the route: tell the user and ask, do not put the birds in a narrow road.

## Sway: what you can and cannot do

Offset of a vertex = `sin(frequency * time + phase) * amplitude * 0.075 m` [read from the add-on preview code; the game may differ].

- It works along **world X only** in the preview. A cloth along X would stretch instead of flapping, so it must lie within 45 degrees of world Y. `rbr_effects.py` stops with an error otherwise. Look at the same flag in the game before you rely on other directions.
- Frequency is in radians per second: 5.5 is a little less than one wave per second.
- Amplitude 0 at the pole, full at the free edge. Let the phase fall towards the free edge: then a wave runs along the cloth. With one phase the cloth only swings like a board.
- Give each flag its own mesh with a different phase and a slightly different frequency, or they all move together.
- The pole is part of the same mesh with amplitude 0, so cloth and pole stay joined. For a hand flag the stick turns about the hand: amplitude grows from the lower end to the tip, and the cloth at the stick has exactly the values of the stick.
- Every mesh with such a material needs all three attributes: see "Plants" in [look.md](look.md).

## Flags

```python
import rbr_effects as X
X.feather_flag('motodesk', [(x, y, z, rot)])     # texture model/textures/flag_motodesk.png
X.feather_flag('logo', [(x, y, z, rot)], back='logo_back')     # the back gets its own texture, flag_logo_back.png
X.hand_flag('poland', [(x, y, z, rot)], low=1.8, length=1.1, amplitude=2.5)   # in a raised hand, see below
```

- Run it before `rbr_shadows`. Objects go to the collection `effects`; give that collection a class in `stage.json`, for example `"effects": "props"`.
- `rot` in radians: the cloth goes from the pole towards local +X. A print reads correctly for a viewer who sees the cloth to the **right** of the pole: +90 degrees when they look west, -90 when they look east. From behind it is mirrored, like on a real flag, unless you give `back`.
- **Readable from both sides** (`back`, feather flags only): draw the back picture on the same layout as the front (pole, seams and folds in the same place) and mirror only the print. Do not mirror the UV: the back uses the UV of the front. The back is a second cloth in the same place with reversed triangles, the same colour and the same sway. Each cloth has a material of its own with backface culling on, which the exporter passes on for Object Blocks [read in the add-on code; in one exported `.lb2` bit 0 of the second header word of a mesh was 0 for these cloths and 1 for every two-sided mesh], so only one of the two is drawn from any side [seen in Blender renders, not tested in the game]. A two-sided material here would flicker. The pole, the foot and the collision stay single; the cloth has twice the triangles (420 instead of 210). `tests/test_flag_back.py` in the repository of the kit checks the two cloths.
- Feather flag: about 3.7 m high, cloth 0.75 m wide [eyeballed from photos and loading screens], with a soft collision at the pole. Keep hedges and tree crowns out of the space the cloth sweeps.
- Hand flag: cloth 1.04 x 0.65 m (8:5), no collision. At most one flag per group of spectators, and not in every group, looks more natural than a flag for everyone [user decision, one stage]. Place it on the side where the cloth does not cover the spectator's own face.
- **Put the flag in a hand.** A flag 0.3 m beside a person hung in the air in renders. Use the bundled person `wave`: the top of the raised hand is at local (-0.35, -0.15, 1.94) m, the same in the `far` version and in every season [measured]. Multiply by the scale of the person, turn by their `rot`, add their position: that is `x`, `y` and the height `h` of the hand. Then `z = h - 0.06 - low`, with the values of the example above [looked right in renders of one stage, not tested in the game]. Look at every flag from close up after you move spectators.
- Textures: `rbr_effect_textures.py flag` draws a feather flag with a text or logo, `bands` a flag of horizontal colour bands. The hand flag texture is 2:1 with the pole at the left edge; the mesh stretches it to 8:5. A file that already exists in `model/textures/` is not overwritten, so your own picture wins.
- Every texture needs its damp and wet picture, or the export reports an error.
- `demo(lib, ground)` in `rbr_effects` puts three amplitudes of each flag side by side on the stage of `rbr_demo`; call it from `tools/scene_extra.py`. Test them in the game and keep the best.

### See the movement in Blender

The normal view shows the flags still. For a preview only, and never saved in the scene:

1. set `material.displacement_method = 'DISPLACEMENT'`,
2. connect the output `Displacement` of the RBR shader node to `Displacement` of Material Output,
3. render frames in EEVEE.

## Birds

`rbr_characters` uses the birds of the game by path and copies nothing: `LOAD_BIRD` with `RUN_THREESTATE`. One CSV row is one bird; write 3-5 rows 0.4-0.7 m apart for a flock. The format is in [post-export.md](post-export.md).

- They stand **on the driven line** and leave when the car comes close.
- The trigger is 26 m before the bird. In the built-in stages it is 6-61 m, mostly 18-31 m [measured in the files of one stage].
- `RUN_THREESTATE` is idle, then plays once after the trigger, then stays in the end state [read from the script]. So on a stage with laps the birds fly off **only on the first lap**.
- A built-in stage also has groups of variants with 2, 3, 4 and 5 birds from which the game probably picks one [read from the file, meaning inferred]. `rbr_characters` does not write such groups.

## Smoke

The exporter has no smoke emitter [read from its documentation]. It offers the scene setting Particles, which chooses a particle file of the game, and Water Splash meshes. A scrolling texture on a Water Object moves in the preview; in the game it needs a specular texture. We have not tested smoke in the game.

## Test in the game

1. Do the flags move, and do the cloth and the stick stay joined?
2. Which of the three amplitudes looks right from the car at speed?
3. Is the cloth visible from both sides and free of dark edges? With `back`: does each side show its own print, without flicker, and do both sides move as one cloth?
4. Do the birds sit on the road, and do they leave before the car reaches them? What is there on the second lap?
