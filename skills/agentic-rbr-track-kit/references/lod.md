# Near, mid and far: level of detail and clean textures

How one stage uses three levels of detail, and how to stop textures from flickering, tiling and bleeding.

Labels: **[game]** seen in the game, **[measured]**, **[code]** read from the add-on or a sample, **[guess]** eyeballed or not tested in the game. "The reference project" is one urban asphalt stage.

## The levels the game knows

| Level | What it is | Use for |
|---|---|---|
| Geom Block Near | drawn to about 600 m, takes a baked shadow map | everything the car can touch or pass closely |
| Geom Block Any | drawn at every distance | ground beyond the driven area, large buildings, tall lamps |
| Geom Block Far | drawn from about 550 m | simple stand-ins for Near objects on long views |
| Object Block Near / Far / Both | same idea for trees, bushes, grass and people; can sway | plants and figures |
| Super Bowl | always drawn, no collision | horizon and everything the car never reaches |

For **Object Blocks** the border between Near and Far is 1500 m [code], not 550-600 m. On a compact stage a Far plant is therefore never used, and all plants within `render-distance` count at full detail: build them cheaply instead, see [vegetation.md](vegetation.md). A **Clipping Plane** is not a level but an invisible wall that hides what is behind it: [clipping-planes.md](clipping-planes.md).

The distances come from the [exporter features](https://richardburnsrally.github.io/blender-track-exporter/print.html). The game does not make simpler versions for you: you build each level as a mesh and assign its material.

`render-distance` is a separate limit. It is an attribute on the driveline helper mesh, 300 m by default; the official samples use about 200 and 298 [measured]. A larger value shows more and costs more. The reference project uses 1000; the cost of that value alone was not measured. Frame rate depends more on stacked plant cards: [performance.md](performance.md).

## What to put where

| Part | Near (driven area to about 40 m; trees to about 15 m) | Mid (about 40-100 m; trees from about 15 m) | Far (over 100 m, or never reached) |
|---|---|---|---|
| Ground | 1-2 m edges, then 3-8 m, collision | Any, 13-20 m edges | coarse ground or none |
| Trees | trunk and branches as geometry, crossed alpha planes, sway | two crossed planes, trimmed to the crown; the inside of a dense wood as flat strips | one plane facing the route, or a strip for a group, in the Super Bowl |
| Grass | tufts beside the road only | ground texture only | ground texture only |
| Buildings | real outline, windows and doors in the texture, separate deep parts | box with a facade texture | plain shape in the Super Bowl |
| Lamps, masts | geometry, collision shape | same mesh, material `ANY` | Super Bowl |
| People | full figure, only up to 5 m from the driving line [user decision] | the light figure from 5 m on, about 300 triangles [measured]; `A.person` chooses it by itself | none |
| Vehicles | the hero ones in detail | 700-900 triangles, one atlas each | flat shape or none |

Ground zones in detail: [mesh.md](mesh.md). The metres above are [guess]; the ground numbers are from the reference project [measured].

Rules:
- Choose the level by **what the driver can reach and see**, not by distance alone. A tree 60 m away behind a building can be simple. A tower at 300 m on open ground must never disappear.
- On a large open area move trees and lamps farther than about 100 m from the driveline to the Super Bowl. In the reference project they popped in and out while the car approached [game]. The result of the move is not confirmed in the game. `rbr_scatter --far` does it for trees: past 100 m from the driving line, or the distance you give, a plant is two crossed planes instead of three, and may stand on the backdrop outside the mesh. Use it for loose trees only: crossed planes of a dense wood 40-200 m from the camera were the main cost on the reference project [game], so draw such a wood as strips or single planes ([performance.md](performance.md)). The draw order against ordinary objects was not checked in the game [unverified]. If the game draws the Super Bowl behind all else, such trees hide nothing behind them, and ground or buildings farther away can cover them, for example on a rising slope. Look at this in the game before you rely on it.
- Sort trees by the outline of the crown, not by the trunk. One crown reached 0.94 m over the border and stopped the build [one site].
- Never put the same object in Near **and** Any at the same place: the two surfaces flicker.
- A Near and a Far version may overlap between about 550 and 600 m. Give them the same silhouette and average colour, so that the change is not noticed.
- **A Far version of plants helps only on a stage with views beyond 1500 m**, because Object Block Far starts there [code]; on a compact stage it changes nothing, see [performance.md](performance.md). On one stage every plant used an Object Block `BOTH`, 1.32 million triangles; with crossed cards as `FAR`, and low grass only as `NEAR`, it came to 0.83 and 0.14 million [measured]. The gain in frame rate was not measured. Leave the Far cards out of the shadow bake.
- **Watch the size of the `.lb2`.** Denser trees took one from 126 to 232 MB, about 95 bytes per triangle [measured, one stage]. Compare with installed stages before you hand it over.
- Ground levels must share vertices at the border. A dense edge against a coarse edge leaves T-junctions and visible cracks: stitch them with triangles.
- Use the same range for the normal fog and the Super Bowl fog, or the backdrop changes brightness at the border ([exporter.md](exporter.md), section 9).
- The official samples keep the Super Bowl near 1,000-1,400 triangles [measured]. The reference project had about 12,000. A package without its far plants gained little, one without all backdrop objects reached 86 FPS instead of 60-80; after the backdrop was made lighter it was accepted [game], see [performance.md](performance.md).

## Make a low poly model from a detailed one

1. Finish or obtain the detailed model. Check its licence.
2. Render it orthographically from the front, side, back and top.
3. Build a simple shape that follows the silhouette. Spend triangles on the outline and wheels, not on flat panels.
4. Project the renders onto the shape and pack them in one atlas.
5. Look at it from the distance and height of the driver, not from close up.

Background vehicles drawn by a script came to 772-872 triangles, each with its own 1024×512 atlas [measured]. Seven of them are bundled, see `course-objects.md`. Do not use photos of real cars as skins for them; blur number plates.

- **Shape of a background car** [one site, seven cars, accepted by the user on renders, not seen in the game]:
  - Give every model its own outline, taken from photos of that model. One generic body with other numbers and colours did not look like any real car.
  - Take the side outline from a photo straightened on the wheel plane, and correct it for depth: glass and roof lie further from the camera than the wheels. Check the result against a front and a rear photo, with the model rendered from the same camera and the outline laid over the photo.
  - The A-pillar is the gap between the edge of the windscreen and the drawn side glass. Check its width on every car in a close crop; it goes wrong first.
  - Compare the rear glass width with the body width on a rear photo. Put seams between texture panels in plain paint only, never through a lamp, glass or a handle.
  - Bake soft shading of the paint from the normals. White paint needs a narrow range; saturated paint turns brown, so weaken it per car.
  - Glass is a gradient, a horizon line and dark seat shapes. Lamps are bright lenses with soft units inside, without strong rings.
  - Draw lettering, plate and wiper as separate small quads where left and right differ.

- **Lamps of parked cars:** a lamp that is off is grey glass, without large bright spots of colour. Judge its size against the number plate (520 mm wide in most of Europe).
  - What the user accepted: one dark lens with a soft highlight inside grey glass, no strong orange or blue [renders, one site].
  - A corner lamp lies on two projections: give its outline the same height on both sides of the seam, not above the corner of the seam.
  - Mirrored AMBULANCE text belongs on the bonnet only.
  - Judge renders from all four corners, not the atlas.
- **Low poly from a detailed model:** simplify without the symmetry option, then cut the result in half and mirror it [one site].
  - Order that worked [one site, not seen in the game]: rays onto a closed shell, close gaps, simplify without symmetry, cut and mirror. Symmetry inside the simplifier, or snapping to the axis, made fins.
  - Give the size of the closing window in metres, not in grid cells. Close on radius × cosine of the angle: a plain maximum and minimum left a ridge of about 1 cm on a flat roof; after the change the error was within 2 mm [measured].
  - Texture: each triangle takes one flat projection by its normal. Weaken the top projection on steep fronts and tailgates, or grille and badge stretch.
  - Compare the source and the low poly side by side from the same cameras, with front and rear on the axis.

## Texture sizes and files

- Sides are powers of two. 2048 is enough for every texture in the reference project: 57 textures, 39 DXT1 and 18 DXT5, 47 MB [measured].
- The exporter writes DXT1 without alpha and DXT5 with alpha, both with a full mip chain [measured]. Alpha that is not needed doubles the size.
- A changed PNG reaches the game only through a new export.
- Keep the texture density even where surfaces meet. A sharp kerb beside a blurred road looks wrong.

## Problems and cures

| What you see | Cause | Cure |
|---|---|---|
| The same spot repeats down the road | one tile, no large variation | several variants of each surface, slow tone changes in the vertex colours over 10-50 m, patches and dirt as separate layers. Remove any single striking stain from the tile |
| Texture stretched on slopes, kerbs, walls | UV projected from above | map sides along their own length and height. Measure the stretch of every triangle; 99% should be below 1.5 |
| Visible line between two surfaces | the texture changes on a triangle edge | a transition strip or blended second texture, with the same tone on both sides ([look.md](look.md)) |
| Light or dark outline around leaves, fences, nets | transparent pixels have another colour, which smaller mips mix in | fill the colour under the transparent area with the colour of the object, far beyond the edge |
| Thin branches or nets vanish with distance | alpha averages away in small mips | thicker lines, higher alpha coverage in the source, or a simpler far version |
| Horizontal streaks in the air above far trees | the texture repeats vertically, so small mips of the top row mix with the bottom row | turn `V Clamp` on (below) |
| Parts of a neighbour in the atlas show up | small mips cross the margin between cells | wider margins, larger cells, or one texture per object. A margin of 6 px is gone by mip 3 |
| Two surfaces flicker | they lie at the same height | give each layer its own offset: 2 cm above the road for markings, 1.5 cm plus 1 mm steps for crossing tyre marks |
| Flicker on a thin sheet, banner or board | two faces at the same place, one for each side | one face with backface culling off, or a real gap |
| A net or fence shows double bars | two parallel alpha planes | one plane plus a solid frame |
| Shimmering grass or gravel | too much fine contrast for the distance | lower the contrast of the finest detail |
| Grass blades too bright and wide | flat light colour, no shadow map | narrow, darker blades, and a brightness taken from the shadow below, not under .3 ([shadows.md](shadows.md)) |

### V Clamp

The kit sets it on `plants`, `plants_far`, `tufts` and `backdrop_trees`. For your own plant pictures add `"clamp": true` to the entry in `model/materials.json`. In a site script set it on the RBR texture node, for each material:

```python
for n in material.node_tree.nodes:
    if n.bl_idname == 'ShaderNodeRBRTexture':
        n.inputs['V Clamp'].default_value = True
```

- It works for Object Block, Super Bowl and Interactive Object Visual [code].
- Leave `U Clamp` off where the texture repeats sideways, for example a row of trees or a fence.
- In the reference project a 2048 tree atlas had an alpha of .24-.47 along its top row from mip 4 on [measured on the PNG]. The cure is not confirmed in the game.

## Check

1. Shrink each alpha texture to 1/16 and look at the edges and the top row.
2. Render the stage at the driver's height at 20, 100, 300 and 600 m from a landmark.
3. Drive a trial export and watch the horizon and open areas: does anything appear, disappear or change tone?
4. Search for faces at the same place: `scripts/rbr_check_overlap.py` for the ground and for pairs of objects (`LOOK` lines). It does not see overlaps inside one merged object: look at those by eye.
5. Count triangles per level with `scripts/rbr_mesh_stats.py` and compare with [mesh.md](mesh.md). Triangles alone do not explain a low frame rate: [performance.md](performance.md).
