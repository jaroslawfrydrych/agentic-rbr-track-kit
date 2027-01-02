# Vegetation: rich to look at, cheap to draw

How to build grass, bushes, hedges, trees, woods and far tree lines, from the road outwards. Read it before planting. Why plants matter most for frame rate: [performance.md](performance.md).

Labels: **[game]** seen or read in the game, **[measured]** counted from files, **[renders]** judged on renders, **[code]**, **[guess]** eyeballed or not tested. Numbers are from one stage with many bare trees ("the reference project") unless another source is named.

## The idea

A plant is a picture on a flat card. The graphics card pays for the **whole area** of each card, also where the picture is empty, and again for every card behind it. So:

1. Spend cards where the driver sees depth: beside the road.
2. Behind that, let **one** card show **many** trees.
3. Cut away the empty part of each card.
4. Never let ten cards stand behind each other when three look the same.
5. The driver always sees a plant **from the side**. Cards stand upright and show the plant in profile. A card that lies flat or parallel to the ground disappears from the road.

| Zone, from the **driven line** | Build it as |
|---|---|
| 0-5 m | all grass tufts, bushes, single trees with real trunks |
| 5-15 m | fewer tufts, trees with 3 crossed trimmed cards |
| 15 m to the edge of the wood | trees with 2 crossed trimmed cards |
| inside of a dense wood, from about 20-26 m | flat strips, a real tree about every 24 m |
| about 100 m and more, never reached | one card facing the route for a tree, one panel for a group, in the Super Bowl |

The distances are what was accepted there [game, one stage]. On a wide open stage move them outwards.

### What the kit scripts do, and what you add

| | `rbr_scatter` | Write it in the project's `tools/` |
|---|---|---|
| Near plants | 3 crossed planes, instanced, with movement | 2 planes beyond about 15 m from the line |
| Far plants, `--far` (default 100 m from the driving line, at least 50) | 2 crossed planes in the Super Bowl, no movement, shadow or collision | one plane facing the route, panels for groups |
| Tufts | single planes in pieces of 80 m | thinning by distance |
| Cards trimmed to the crown | no | yes |
| Strips for dense woods | no | yes |

So `rbr_scatter` is right for hedges, loose groups and a thin front row. Do not fill a dense wood with it.

## Where the plants go

- Position comes from evidence: trunks from LiDAR or a tree map, wood outlines from the map or orthophoto, height from LiDAR. Single plants inside an outline are invented; do not call them measured.
- Sort by the **outline of the crown**, not the trunk, when you split plants by distance or keep them off the road.
- Collect the plants as points with kind, height and turn first. Create the cards last. Then you can change a whole zone without planting again.
- Use a few meshes and many instances. Turn and scale each one a little.
- Plant a **dense test piece** first and read the frame rate in the game, before you plant everything.
- Use a fixed random seed for each object. When you need a different result for some plants, overwrite the result and keep the same number of random draws: removing a draw changes everything that follows it.
- Do not copy meshes or textures from other people's stages. Measure how they are built and make your own.

## Make the picture from a 3D model

**For trees and shrubs: build a detailed 3D model first, then bake the cards from it.** Branches drawn by code, or cut out of photos, looked worse, and the user chose this way [user decision, one stage; renders, not yet seen in the game].

1. Model each variant in high resolution, with trunk, boughs and twigs, shaped after photos of the real species and season. Use a fixed seed. Triangles do not matter here: this model never goes into the game.
2. Render it from the side with an **orthographic** camera, transparent background and even overcast light. Strong light from one side would stay in the picture when the plant is turned.
3. Render each card of a crossed set from its **own** direction, with the trunk on the axis of the card and the same mean colour. One asymmetric picture on both cards looks like a mirror image.
4. Pack the renders into an atlas. Each card uses one field: a UV that crosses two fields gives square patches.
5. Make the levels from the same model, so that they match:
   - closest to the line: a real 3D trunk, and whole branches as baked cards. A big bough gets up to 3 cards in a star around its axis, each with different twigs. 122-246 triangles for a tree;
   - next: a 3D trunk up to just above the first branches, with 2 crossed cards (50-90 triangles);
   - then 2 crossed cards, and far away one card facing the route. Aim it at the mean direction to the route, weighted by distance, not at the nearest point;
   - shrubs: 4 upright cards (two crossed pairs) close to the line, then 2 crossed, then 1.
6. Choose the level once per plant, from its smallest distance to the driven line. The near and far limits of the game are too far away for plants.
7. Show all variants and levels to the user in a scene of their own before you plant them: [workflow.md](workflow.md), "Detail objects".

Boughs keep their natural angle. No 3D trunk with a triangular cross-section: it is visible. Two full cards look better than three sparse ones [renders].

## Grass tufts

- **Good photo-like tufts look better than tufts drawn by code.** Tufts from the original game beat the drawn ones in a side by side trial: no hard clumps, no straw stripes [renders; user decision, one stage]. Use them only if their licence or the author allows it ("Texture licensing" in [look.md](look.md)). Otherwise aim for that look with your own photos, and use drawn blades only as the fallback when the file is missing.
- Match the size and proportions of the source picture to the atlas cell, and bring its mean colour to the ground around it. Stretched 2 times it still looked good; a shrub stretched 4.3 times was worse than the drawn one [renders].

- 2-3 crossed planes with narrow blades, **almost upright and darker than the ground**. Wide, tilted or bright blades look like fern from the side and like fallen leaves from above [renders].
- The card must have the same proportions as its picture. A 2:1 picture on a 4:1 card doubles the lean of the blades.
- Give a tuft the tone of the ground below it, after the shadow bake. Otherwise it glows on shaded ground.
- Thin out by distance from the driven line: all tufts to 5 m, 10% left at 10 m and beyond, smoothly between them. Keep about 50% where dry or tall grass stands along a fence, because the gap is visible there.
- Tufts are a small cost: 0.23 of 14 layers, and 86 FPS without any, within reach of the session spread. Thin them for order, not as the main cure.

## Bushes and hedges

- Two or three crossed cards. Turn each bush so that its planes miss trunks, posts and walls, and so that no plane near the road is seen edge-on: that looks like a thin bright streak.
- **A hedge is a row of separate bushes** with different sizes and turns. A box with a leaf texture looks like a flat fence and was rejected [game].
- Branches may grow through a fence where the fence stands well back, but not into the space of the car.
- Without all bushes and hedges: 78 FPS, so no clear gain [game].

## Trees

- Near the road: trunk and main branches as geometry if the driver passes closely, then crossed cards for the crown.
- 3 crossed cards to about 15 m from the line, 2 beyond. One card per tree beyond 15 m would save more (5.9 → 4.9 layers) but trees look flat when you pass them [renders].
- Trees far outside the fence need no trunk geometry. They had 12-16 triangles each there.
- Trees whose crown is almost hidden by others are not worth a search: removing 105 of them saved 0.02 layers.

- Where the pictures come from, and the version with a 3D trunk: "Make the picture from a 3D model" above.

### Trim the card to the crown

Only 44% of the card area of bare trees was not empty [measured].

| Shape | Area saved | Triangles per card |
|---|---|---|
| narrower rectangle | 1% | 2 |
| convex outline | 25-28% | more: all cards together 23,000 → 185,000 |
| **8 horizontal bands, each with its own left and right limit** | **26%** | 16 |

How to make the bands:
1. Add up the alpha of **all** variants of the picture that use the same card (dry, damp, wet). Count a pixel as visible from alpha 8 of 255.
2. Put band borders at fixed heights, closer together where the outline changes fast. For the trees there: 0, .06, .20, .28, .36, .45, .65, .85 of the picture height and the top of the crown.
3. Find for each border the left and right point so that the area is smallest and all visible pixels are inside. This is a small linear program (`scipy.optimize.linprog`).
4. Add a margin of about 1.2% of the picture width, for the smaller mips.
5. Stop the build if more than 0.1% of the visible pixels are cut off.
6. Compute the UV from the position, so that the picture does not move.

Trimming together with 2 cards instead of 3 took away 44% of the tree layers (6.1 → 3.7 for all plants), while the triangles grew from 360,000 to 395,000. The renders looked almost the same, and it was accepted in the game.

## Dense woods: flat strips

This is the most important saving. The comparison stage does its whole far wood with 174 triangles: strips about 31 m high and 59 m long, 92% of their area farther than 120 m from the line [measured]. On the reference project 884 trees became 46 strips with 1.9 km in total, 111 real trees stayed among them, and the layers fell from 8.7 to 6.1.

**1. Draw the picture from your own trees.**
- One wide texture, 2048×512, that repeats sideways. Trees crossing one edge continue on the other.
- Use the same tree pictures as the single trees, or colours and branch thickness will not match.
- Paint about 5 rows of 11 trees, the farthest first. Mirror and shift them at random. Tree height .78-.93 of the picture, so that the top line is uneven.
- Put two pictures per tree, one at .5 and one at .9 of the width: this looks like crossed cards.
- The bottom is closed with ground and undergrowth, so no light gap shows below.
- Fill the colour **under** the transparent pixels with a blurred copy, or light outlines appear in the smaller mips.
- Make the weather variants (dry, damp, wet) in the same way as for the trees. If a script makes variants of every texture in a folder, keep the finished ones outside it, or they are darkened twice.

**2. Lay out the lines.**
- Follow lines of equal distance from the driven line. Used there: 26, 46, 68 and 90 m. Each row hides the gaps of the row before.
- Only where the wood is dense: at least 5 trees within 11 m of the point. Loose groups stay real trees.
- Keep at least 21 m from **every** part of the route, also from the next lap or a parallel section. Keep off paved ground (.6 m) and buildings (1.5 m), and 15 m from other strips.
- One panel per 8 m, at least 2 panels. A strip replaces the trees within 13 m of it.

**3. Shape them.**
- Height: median of the 6 nearest trees, smoothed along the strip, times 1.03. The foot is .15 m in the ground and follows it.
- Let the line wave ±1.4 m from panel to panel. At ±2.6 m the folds were visible [renders].
- **End every strip in a real tree** and keep the strip at most .82 of its height there. A free end looks like a cut-off tower.
- Keep a real tree about every 24 m along the strip. This gives the depth when you drive past.
- Cut it into objects of about 7 panels, so that the game can skip those outside the view.
- UV: U = length ÷ (4 × height) for a 4:1 picture, plus another offset for each strip, so that the repeats do not line up.
- Material: a copy of the plant material with another picture. It then keeps V Clamp, fog and light. The attributes for movement must exist, with amplitude 0.

**4. Look at it from the side.** Drive past in renders, look across the widest lawn and along the strip. The view ahead hides mistakes.

## Backdrop trees

- One card per tree, **facing the route**. Direction: towards the parts of the route that see it, with the nearest counting far more (weight 1/r⁴ was used).
- A group within about 26×32 m, of similar height (±45%) and at least 8 m tall, becomes one panel with the strip picture.
- Join by material in tiles of about 110 m. With 250 m, the centre of a tile came too close to the line for the Super Bowl; keep it about 100 m away.
- Effect: 906 → 93 objects, 17,790 → 10,491 triangles, card area of the far trees 470,000 → 104,000 m². The backdrop had 1.8 layers, and 1.54 of them were far trees; buildings and ground only .13. So start with the trees, not the walls.
- Do not simplify the farthest trees further: beyond 300 m from the camera only .14 of about 4 layers were left.

## Material, texture and format

- Plants near the road: **Object Block**. Far, never reached: **Super Bowl**. There is no need for collision there.
- **Object Block has its own limit between Near and Far, 1500 m** [code], against about 550-600 m for Geom Blocks. On a compact stage you never get that far away: a Far version of a plant is never used there and all plants within `render-distance` count at full detail. Save with strips and fewer cards instead of LOD.
- DXT5 is right for plants. Original stages use DXT3; the comparison stage DXT5. One-bit alpha (`OneBitOpacity=true`, DXT1 one-bit) is used by the originals mostly for backdrop and road edges. On the plants of the reference project it gave **46 FPS** with the graphics card at 54% [game, reason unknown].
- Turn `V Clamp` on, or the top row shows streaks in the sky: a 2048 atlas with 6 px margin had an alpha of .24-.47 there from mip 4 on.
- A cell stretched 2 times is good, 4.3 times is blurred. More texture problems: [lod.md](lod.md).
- A smaller texture for the second row probably saves nothing: at a distance the game already reads a smaller mip, and the number of pixels stays the same [guess].
- One card with backface culling off. Two cards back to back cost twice.

## Movement

- Attributes: frequency, amplitude, phase. Every mesh of the material needs them; still plants use amplitude 0.
- Amplitude is 0 at the foot and grows to the top. The phase is random for each clump.
- Offset at a vertex = sin(frequency × time + phase) × amplitude × .075 m [code]. That time is in seconds is an assumption. In the official samples the amplitude at the top is up to .2 (median .09 and .016), the frequency .16-.24. An amplitude of .09 is **7 mm**: nobody sees it.
- The reference project then chose .5 for tufts and .4 for bushes [guess, not confirmed in the game]. Far strips do not move.

## Collision

- Trunks near the road need it. Bushes may slow the car softly. Everything the car cannot reach needs none.
- An object close to the line without collision lets the car drive **through** it. Decide by distance and by where cars leave the road.
- Removing all plant collision gave no FPS (60-80). Removing only the collision far from the line gave none either (91 → 91). Keep the count reasonable for file size and processor, not in the hope of frame rate. Limits of one shape and shared shapes: [performance.md](performance.md).

## Order of work

1. Trunks, wood outlines and heights from the sources.
2. Near row and one dense test piece. Read the frame rate in the game.
3. Strips and backdrop, from your own tree pictures.
4. Trim the cards.
5. Tufts and bushes near the road.
6. Shadows last, with the plants that are really exported.
7. Compare renders before and after, ahead **and** sideways, then ask the user for FPS and for their opinion of the look.

If the stage already exists, do 3 and 4 on a **copy during the export** and keep the scene complete:
- One switch turns it off. Store a fingerprint of the source mesh; when a mesh has changed, leave it as it is and print a warning.
- Stop when the computed data is older than its source.
- Switch off the `depsgraph_update_post` handlers of the add-on while the script changes many objects, and restore them afterwards. Otherwise the scene is computed again after each change.
- `bmesh` drops the `material_index` attribute when all values are 0. Handle a missing attribute as 0.
- Join objects only when material **and** the set of attributes are the same.

## Check

- [ ] No strip or card row ends free against the sky.
- [ ] No strip is closer than about 20 m to any part of the route.
- [ ] Strip and real trees have the same colour, also in wet weather.
- [ ] No light gap under the strip, no floating foot on a slope.
- [ ] `rbr_check_foliage` and `rbr_check_drive` pass.
- [ ] Shadows on the ground still fit the trees that are left.
- [ ] Layers counted before and after; FPS read in the game.
