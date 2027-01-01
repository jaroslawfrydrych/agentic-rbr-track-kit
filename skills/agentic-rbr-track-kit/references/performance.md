# Performance: what costs frame rate, and how to find it

Read this before you plant woods, before the first in-game test, and when the user reports a low frame rate.

Contents: main lesson · all packages tested · where the layers come from · how a fast stage is built · what helped · what to watch, by topic · how to find the cause · what each test package tells you · one slow place · more ideas · measuring a stage · plan for it from the start · open questions.

See also: [vegetation.md](vegetation.md) (how to build plants cheaply), [clipping-planes.md](clipping-planes.md) (invisible walls), [lod.md](lod.md) (Near, Any, Far, Super Bowl).

Labels: **[game]** frame rate read by the user in the game, **[measured]** counted from exported files, **[renders]** simulated or judged on renders, **[code]** read from the add-on, **[guess]** an estimate, a conclusion or not tested.

**How far the numbers reach.** One urban asphalt stage with many bare trees ("the reference project"), one computer: 5120×1440, a mid-range graphics card (RTX 2060 SUPER), DXVK. Same straight after the start, same weather. The level moved by about 10 FPS between sessions, so a smaller difference proves nothing. On other hardware, or on a stage without woods, the order of causes can differ. A popular short stage by another author ran at 120-130 FPS on the same computer; it is "the comparison stage" below.

## The main lesson

**Stacked transparent plant cards cost the most, not triangles.** Every card is drawn over its whole area, also where its picture is empty. Where many cards stand behind each other, the graphics card draws the same screen pixel many times. The stage went from 60-80 to 102 FPS by drawing fewer stacked cards, with **more** triangles than before.

The aim is always: fewer objects and cards, the same feeling of depth.

## All packages tested [game]

Each package lacks or changes one thing. Rows are from several sessions.

| Package | FPS | GPU % | CPU % |
|---|---|---|---|
| Everything in | 60-80 | | |
| An older version, remembered as smoother | not better | | |
| **No plants, no plant collision** | **110-120** | | |
| **No trees** | **109** | 83 | 38 |
| No bushes and hedges | 78 | 98 | 37 |
| No grass tufts | 86 | 99 | 36 |
| No plants in the Super Bowl | 70-80 | 100 | 30 |
| 995 farther trees on one side removed | 75 | 94 | 40 |
| Plants with one-bit transparency (DXT1) | 46 | 54 | 39 |
| No plant collision | 60-80 | 100 | 35 |
| No bush collision | 60-80 | | |
| One material for everything (fewer parts) | 60-80 | | |
| One material and no bush collision | 70-86 | | |
| Benches as fixed simple objects, no overlapping fence parts | 60-80 | | |
| No movable objects | 60-80 | | |
| No buildings, fences and other fixed objects | 60-80 | | |
| Processor load cut hard: half the parts, almost no collision, no movables | 87 | 100 | 30 |
| Clipping Plane in front of the farther trees | 76 | 99 | 45 |
| Clipping Plane directly behind the wood | 80 | 99 | 37 |
| No backdrop objects | 86 | 99 | 28 |
| Step 1: dense woods as flat strips | 82 | 92 | 40 |
| Step 2: also a light backdrop | 91 | 99 | 32 |
| Step 2 and collision only near the line | 91 | 99 | 35 |
| **Step 3: also trimmed cards, two instead of three** | **102** | 99 | 40 |
| Released version | 102; whole stage 89-105, lowest 80 | 99 | 36 |
| Comparison stage | 120-130 | 100 | 18-20 |

The 75-91 rows cannot be ranked: the unchanged package was not measured in the same sessions. Only the large steps are solid: no trees, and the final result.

**A package that changes several things proves only their sum.** "One material" also removed most textures and the baked shadows on the ground, "benches" also changed fence parts, "processor load" changed four things. "No gain" from such a package is still useful, a gain would have needed a second test.

**In milliseconds** the size of a cause is easier to see. 70 FPS is 14.3 ms per frame, 115 FPS without plants is 8.7 ms, so plants took about 5.6 ms [rough, both values are middles of a range]. Milliseconds can be compared and added roughly, FPS cannot. The estimate also has limits: removing 39% of the layers on the test straight should have given about 83 FPS, and the game showed 75. Either the cost does not follow the layers exactly, or a second limit was near [guess].

## Where the layers come from [measured]

A "layer" is one plant card over one screen pixel. The counts are upper bounds, because draw order and the alpha test are ignored. **Never compare numbers from two counting methods**; each block below is one method.

| Mean over the stage, backdrop not counted | Layers |
|---|---|
| Before | 8.7 |
| Flat strips | 6.1 |
| Accepted version | 3.7 |
| Without trees | .6 |

By distance from the camera, first 400 m, before:

| Distance | to 10 m | 10-20 | 20-40 | 40-80 | 80-200 | farther |
|---|---|---|---|---|---|---|
| Layers of trees and bushes | .40 | 1.09 | 1.71 | **3.83** | **5.34** | 1.21 |

- 97% of all layers were trees and bushes. Tufts gave .23, hedges .08.
- About 59% of these pixels were empty: paid for and not seen.
- Most came from **40-200 m**, not from the trees beside the road. Save there and keep the near trees rich.
- In a third count the comparison stage had 1.1 and the reference project 6.0 (median).
- From step 2 to 3: 11.0 → 9.8 ms per frame for 2.4 layers less, so about .5 ms per layer on that computer [guess, one comparison].

## How a fast stage is built [measured]

| | Comparison stage | Reference project before | Original stages |
|---|---|---|---|
| FPS | 120-130 | 60-80 | |
| Area of tree cards, whole stage | 509,000 m² (trees 343,000, strips 166,000) | 1,626,000 m² | |
| Triangles of tree cards | 33,176 | 23,136 | |
| Card area closer than 60 m to the line | trees 6% | 81% | |
| Far wood | 174 triangles, strips about 31×59 m | single crossed cards behind each other | |
| Highest number of triangles in view | 405,000 | 349,000 | 200,000-600,000 |
| Fixed parts in view, ground and buildings / objects, median | 47 / 55 | 659 / 248 | 74-355 / 52-332 |
| Radius of a part | 104 / 102 m | 17 / 18 m | 40-60 / 44-66 m |
| Triangles per part | 554 / 408 | 33 / 42 | 17-78 / 25-600 |
| Texture pairs | 25 | 87 | |
| Textures for one weather set | about 608 MB | 82 MB | |
| Collision shapes / placed objects | 21 / 441 | 4386 / 8628 | |
| Movable objects: models / placed / data | 43 / about 145 / .20 MB | 97 / 427 / 1.84 MB | |
| Tyre stacks: models / stacks / size of a model | 7 / about 52 / 4-6 KB | 46 / 65 / 11-49 KB | |
| Clipping Planes | 62 rectangles, hide 2% on average | none | 38-198 triangles in most |
| Plant textures | DXT5, no one-bit alpha | DXT5, no one-bit alpha | DXT3 |

What to learn from it:
- **Few cards behind each other.** Trees stand loosely, and the wood behind is one drawn strip.
- **Few, large parts** with one shared texture each. It costs more triangles in view and far fewer calls.
- **Shapes are used many times.** 230 spectators share one collision shape; a tyre stack is one of 7 models.
- **Small objects are simple.** Its timing beams, boards and table are 7, 15 and 9 times smaller in the file.
- **It saves nothing on textures**, and does not need to.

The table shows differences, not causes. Only the plants were confirmed by a test.

## What helped, in this order

Results add up, each row includes the ones above.

| Step | Layers | FPS [game] |
|---|---|---|
| 1. Dense woods become flat strips, 884 trees → 46 strips | 8.7 → 6.1 | 82 |
| 2. Light backdrop, 906 → 93 objects | same, backdrop not counted | 91 |
| 3. Cards trimmed to the crown, two instead of three beyond 15 m from the line | 6.1 → 3.7 | 102 |

A later version of the same stage has more detailed trees, fences, kerbs and small objects, with 12-24% more triangles. It ran at 95 FPS in the same place and generally above 80 [game, another session]. Sessions differ by about 10 FPS, so this does not prove a loss. It fits the main lesson: triangles are not the main cost.

82 to 91 can be session spread. The recipes with all sizes: [vegetation.md](vegetation.md).

Rules for doing it:
- Change a **copy at export**, not the scene. The scene, the renders and the 3D preview stay complete, and one switch turns it off.
- Choose by distance from the **driven line**, not from one camera. On a compact stage a plant far away here stands beside the road elsewhere.
- Data computed from the scene (strips, visibility) is wrong after the scene changes. Stop the export when it is older than its source.
- When you remove walls and roofs that nobody sees, include the replay cameras and never remove ground or horizon.
- Bake shadows with the plants that are exported, or check that the shadow of a removed tree still makes sense.
- Judge renders that look **sideways** at the wood and across the widest lawn. The view ahead hides the difference.
- Leave the look the user accepted alone. Trimming alone would have been too little; removing half the trees was visible at once.

## What to watch, by topic

"No gain" is true for this case, where the graphics card was the limit. It does not mean that a thing is free.

### Parts to draw
- A part is one mesh with one pair of textures inside one block of the exporter. Joining objects in Blender does not make fewer; shared textures and atlases do.
- Median / highest in view, 90°, every 25 m: comparison stage 106 / 195, original stages 252-462 / 912-2437, reference project 913 / 2361.
- One material cut 1346 parts to 608 on the test straight without a gain in FPS. It is processor load, and may matter on a slow processor.
- Plan atlases early. A texture that repeats (UV outside 0-1) cannot go into one later without cutting the mesh.
- One texture for each house, sign and box is the usual reason for thousands of parts.

### Triangles
- Not the limit here: the comparison stage has more in view. Up to 200,000-600,000 is usual on original stages.
- Benches, lamps and tables farther than 25 m from the line were 5% of the triangles in view. Simplify them for order, not for FPS. One bench went from 264 to 88 triangles without a visible change. Benches farther than about 15 m from the road can be fixed objects instead of movable ones; next to the road keep them movable (25-45 of about 600), because a fixed object without collision lets the car drive through it.
- Trees behind the fence had 12-16 triangles each. Look at their **area**.

### Collision
- Count **shapes** and **placed objects** separately. The same shape can be placed many times; a separate mesh for each fence or bush makes a separate shape.
- 10,292 collision objects → 4,546, shapes 4386 → 2415, `.trk` 1162 → 701 kB: 91 FPS before and after.
- Most were bushes and hedges (4557 placed) and trunks (1313). Shared shapes for soft bush spheres are an idea, not tried.
- Limits of one shape: 30 vertices, 84 edges, 56 triangles ([mesh.md](mesh.md)).
- Leave collision out where a car can never get. Close to the line never: the car would drive through the object.

### Movable objects
- They are stored apart from the fixed parts, so a count of parts does not include them.
- Removing all of them gave nothing. 3 fire extinguishers and 4 timing beams were below 1% of the view: small detailed objects at the start are not the problem.
- Tyre stacks were 48% of all movable triangles (37,800). Use a few shared models, with fewer sides farther away.
- Do not let them stand **inside** each other. 50 of 427 overlapped, mostly fence panels in their feet, by 2.3 cm (median). Such an object may never come to rest in the physics [guess]. Lifting the collision of the panel solved the overlap; no gain in FPS.
- Objects that are never hit can be fixed. Those beside the line must stay movable, or the stage drives differently.

### Buildings and backdrop
- Without buildings and fences: no gain. Walls seen from one side, removed backs and hidden faces make files smaller and give little FPS.
- The far **trees** in the backdrop are the costly part: 1.54 of its 1.8 layers.

### Textures and weather
- 82 MB for one weather set against 608 MB on the faster stage: size was not the cause. More weather sets (1 → 33) and more textures (78 → 500 MB in total) did not explain the drop either.
- Transparency format: keep DXT5 for plants. One-bit alpha was much slower here [game, reason unknown].

### LOD and draw distance
- The game does support LOD, but only with levels that you build: [lod.md](lod.md).
- Geom Block Near is drawn to about 600 m, Far from about 550 m. For **Object Block the limit is 1500 m** [code]. On a compact stage every plant within `render-distance` is therefore at full detail, and a Far version changes nothing. On a stage with views beyond 1500 m a Far version can help.
- `render-distance` is 300 m by default, about 200 and 298 in the samples, 1000 in the reference project. A shorter value would have saved 2-6% there [renders]. It can have different values along the route, so shorten it where the view is closed.

### Processor
- CPU % ÷ FPS shows the work per frame: comparison stage .16, reference project .33-.49, about 3 times as much [rough].
- Two limits can exist at once. With strips only (GPU 92%) and without trees (GPU 83%) the graphics card was not full, so something else, probably the processor, was the limit [guess].
- GPU 100% is not a fault. The comparison stage has it too, at 120 FPS.

### Several screens
- With three screens drawn in one pass (multiview in the DXVK log) the graphics card does three times the work, but the number of draw calls stays the same. Wide setups suffer from plant layers first.

## How to find the cause

Do not optimise from a feeling. In the reference project level of detail, collision, benches, small start objects, movable objects and "a newer version made it slow" were all suspected first. None was the cause.

1. **Ask for numbers at one place.** Same straight, same weather, same car, standing still or at the same metre. Note FPS, GPU % and CPU %, vsync off. With DXVK the overlay is `DXVK_HUD=fps,frametimes,gpuload,drawcalls`.
2. **Test once in a low resolution or on one screen.** FPS rise a lot: the graphics card is the limit, look at plants. FPS stay: the processor, look at parts, physics and collision [method; not done on the reference project].
3. **Compare with a stage that runs well on the same computer.** It shows what is possible there. Then measure its files.
4. **Make packages that each lack one group:** plants, movable objects, buildings and fences, backdrop, collision of plants. Remove whole groups first: a clear yes or no is worth more than ten small savings.
5. **Always include the unchanged package in the same session.** Without it a result of ±10 FPS says nothing. Write for the user what to look at in each package, and give them different names in the game.
6. **Split the group that matters** in the same way: trees, tufts, bushes, far plants.
7. **Test an old version instead of trusting memory.** The one remembered as smooth was just as slow. Between the two versions collision shapes had grown from 2842 to 4386, and textures, weathers and animated marshals were new, but what is drawn was almost the same. That fits the result: these additions were not the cause.
8. **Then find a version that looks the same.** Count before you build it: layers per pixel, or at least the total card area.
9. Change one thing at a time and keep the last accepted package.
10. Drive the whole stage at the end and note the lowest FPS and where it was.

If a combination is better but its two halves are not, repeat it before you believe it.

## What each test package tells you

Tell the user for each package what is missing on purpose, what must look the same, and what to watch.

| Package | Faster means | Watch, and what it does not show |
|---|---|---|
| Unchanged, low resolution or one screen | the graphics card is the limit: layers, pixels | if FPS stay, look at the processor |
| No plants at all | plants: cards or their collision | ground texture and baked tree shadows stay, that is correct |
| No trees / no bushes / no tufts / no far plants | that group | leave the collision in, so that only drawing changes |
| No plant collision | physics of plants | looks the same; the car drives through trees |
| No movable objects | physics or drawing of them | no chicanes, so drive from memory. The start clock must stay, the game looks for it by name. Animated marshals are not tested |
| No buildings, fences, fixed objects | parts or collision | holes can appear in the ground under stairs and terraces; drive slowly in the middle |
| One material for everything | parts, textures **or** shadows | ugly on purpose, do not judge the look. Note loading time and short stutters too |
| Overlapping movable objects separated | objects that never come to rest | do fences stand still, do they fall as before when hit, do FPS come back 10 s after a hit |
| Clipping Plane in front of the plants | the most a plane could give | do the plants vanish, does the skyline stay, does anything flicker when the camera turns. Plants vanish and FPS stay: planes do not help |
| Other transparency format | the way of drawing | hard edges, shimmering, thin branches at a distance |
| Old version | a change in the stage since then | compare only in a weather that both versions have. Not faster: the cause is older, or outside the stage |
| Everything for the processor removed | the processor | compare CPU % ÷ FPS, not CPU % alone: more frames are also more work |

How to run it:
- Only one package with the same stage ID can be installed. Delete the old stage folder first, and put the letter of the test in the stage name, so that the menu shows which one is loaded.
- Same car, camera, weather, time of day and settings. Vsync and any FPS limit off. Ignore the first run after a change: the game may still be loading.
- Stand at one point, wait 10 s, write down **one** number, not a range. Then drive the same place and note the lowest.
- Measure while driving, not in a replay.
- Unchanged package first **and** last. The difference between the two is the error; smaller gains do not count.
- Test a combination first. If it gives nothing, its parts can be skipped.
- None of them faster: the cause is something they all share, such as ground, weather, resolution, game settings or plugins.

## When one place is slow

After the fix one corner stayed at 80 FPS. The still view did not explain it: 2.0 layers against 3.5-4.9 at the start, a normal 350,000 triangles. The number of parts doubled within 10 m (1158 → 2360), but the start had as many.

- Compare the slow place with a **fast** place of the same stage, not with the mean.
- Count also with the camera turned 60° to both sides: the driver looks into the corner.
- Let the user drive there **very slowly and stop**. FPS come back: dust, skid effects or loading while you move. FPS stay low: the view, and your count misses something.
- Dust comes from the physics material under the wheels. That place had loose material on 91-96% of a strip 4 m around the line [guess: this is the cause; other loose places were not slow].

## More ideas

Gains are simulated counts, **not** FPS. Do not add them up: they touch the same objects.

| Idea | Helps | Simulated | Watch |
|---|---|---|---|
| Atlases for walls and details, parts with the same textures joined | processor | parts 897 → 536, highest 2351 → 1435 | cutting UVs, look of plaster |
| Remove what is never seen, and parts below 20 px | processor | 744 / 2013 | replay cameras |
| Larger blocks for plants and tufts | processor | 897 → 782-803 | |
| Everything beyond 50 m as Super Bowl, one part per texture, with the atlases | processor | 434 / 1173 | fog and order of transparent objects not checked |
| Shared or no collision for bushes | processor | shapes 4386 → 2748 | bushes no longer slow the car |
| One card per tree beyond 15 m | graphics | layers 5.9 → 4.9 | trees look flat from the side |
| Shared, lighter tyre stacks | both | | keep the near ones |
| Clipping Planes behind solid objects | both | 0-1% inside buildings | [clipping-planes.md](clipping-planes.md) |

**Settings of the player** are worth a test without a new package: RallySimFans reads `rallysimfans_personal.ini`, where a section `[stage<ID>]` can change `usecubicenvironmentmaps`, `rendercarshadow` and `maxlodout_obj` for one stage. Reflections on the car may draw the scene several times [guess, not tried].

## Measuring a stage

`scripts/rbr_performance.py` reads an exported stage and prints parts and triangles in view and the collision shapes. It works on any stage you have installed. **It does not predict FPS** and does not count card layers: use it to see that nothing is far out of range.

Compare your numbers (90° ahead, every 25 m, nothing hidden) [measured]:

| | Parts in view, median / highest | Thousand triangles in view, median / highest |
|---|---|---|
| Comparison stage, 120-130 FPS | 106 / 195 | 230 / 405 |
| Reference project before, 60-80 FPS | 913 / 2361 | 121 / 349 |
| Original stages | 252-462 / 912-2437 | highest 200-600; median 86 in one |

The reference project had **fewer** triangles in the usual view and about half the frame rate.

What the files hold: `.lbs` segment 0 ground and buildings, 1 objects, 4 Clipping Planes, 6 movable objects; `.trk` segment 20 driveline, 22 collision shapes with the list of places for each.

To count layers write a small script for the project: cameras on the driven line every 20-50 m, draw all plant cards into a low-resolution grid (960×270 was enough) and add 1 for each card over each pixel. Do it once without and once with hiding by solid objects.

Limits of such counts:
- They look from the driver's eye. Replay cameras see more.
- They do not know the draw order, the alpha test, dust, reflections or physics.
- They compare two versions of **one** stage well, and two stages roughly.

## Plan for it from the start

- Near row: rich trees. Second row: a few real trees. Behind: strips and single cards.
- Never fill a wood polygon with hundreds of crossed trees just because the tool can.
- Few materials, shared atlases, a few models used many times.
- Collision and movable objects only where a car can get.
- Ask for one frame-rate reading in the **first** in-game test with plants, and after each new kind of plant.
- Compare renders before and after each saving.

### Woods from `rbr_scatter`
`plants.geojson` polygons and `--far` make crossed cards: three planes near, two planes far. This is right for hedges, loose groups and a thin row. It has no strips and no single cards, and it does not trim. A dense wood 40-200 m from the camera becomes the expensive case above. For such a wood place a loose front row with `rbr_scatter`, and draw the strips behind it in a script in the project's `tools/`.

## Open questions
- The slow corner: dust is not confirmed.
- Why one-bit transparency was so slow.
- Whether the game draws many copies of one movable model in one call, and whether it computes physics for objects at rest or out of view.
- Whether Clipping Planes hide the Super Bowl and Far blocks.
- The cost of `render-distance` alone, and of reflections.
