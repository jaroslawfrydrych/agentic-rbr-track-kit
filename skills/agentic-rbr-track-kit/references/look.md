# Natural look

A real place is uneven. Hard cuts, repeated patterns and surfaces that are too clean are what users notice first. Numbers marked "one site" come from the reference project: use them as a start.

## Materials that survive export
- Every visible face needs the add-on's **RBR Shader**; faces without it are not exported. Node rules: [materials](https://richardburnsrally.github.io/blender-track-exporter/materials.html).
- Read vertex colours with the **Attribute** node, not Color Attribute. The second gave export errors in the reference project.
- The game does not know Blender's procedural textures. Compute colours and values as attributes, and bake patterns to images.
- Texture sides are powers of two. Keep PNG or JPG in the project; the exporter makes the DDS files.
- Turn off backface culling for fences and plants.
- `scripts/rbr_scene.py` builds materials from `model/materials.json`. Correct things there, not by hand in the `.blend`, or the next build loses them.

## Vertex colour
- Store light and shade of banks, walls and hollows in vertex colour. Without it the render looks flat.
- **Make hollows darker than the surface around them**, in the road and in the terrain: potholes, sunken patches, ruts, ditches, the foot of a slope. The shape alone is hard to see from the car [user decision, one stage]. Fade the tone in over the slope of the hollow, without an outline [guess]. Darken only hollows that are in the mesh or proven by a photo.
- On large areas add slow changes of tone. They hide texture tiling better than a bigger texture.
- Shadows of objects on the ground are baked separately, at the end ([workflow.md](workflow.md), phase 11).
- Colours sampled from an orthophoto carry its shadows, cars and tree crowns. Use clean parts only.
- **The game multiplies by about 1.2.** Keep vertex colour at or below 1/1.2 (`MAX_WHITE` in `rbr_scene_lib.py`), or light surfaces glow.
- Do not brighten or saturate textures to make a Blender render match a photo. On one stage the renders looked right and the user found the whole stage glaring in the game [game]. Judge saturation in the game, early.
- **Pale tints go grey under the baked shadow.** Above about 0.74 a difference between the channels is hard to see; if green and blue differ there, a yellow rim can appear at the edge of the shadow [Blender preview, one site, not seen in the game].

## Verges and transitions
The method was read from an official example scene and used in the reference project:

1. The road material has two textures. Texture 2 is an atlas of **edge strips** with its own UV: U runs along the edge, V is the distance from it, and the real edge is in the middle of the strip.
2. An irregular vertex alpha blends the two.
3. Put several strip variants in the atlas and change variant along the road (every 16–32 m, one site).
4. Add noise to the alpha, so the verge changes width.

Also:
- no hard line between asphalt and grass, but do not over-damage the edge either;
- asphalt patches are elongated, with irregular edges and a similar tone;
- old surfaces get sand, moss or grass in the joints **if photos show it**;
- use the same blend for asphalt to concrete, and for gravel pulled onto the road.
- where a narrow path meets the road, look for triangles that touch **both** edges of the path: every vertex is an edge vertex, so the whole triangle gets the edge colour and shows as a light or muddy wedge. Give those triangles plain asphalt [checked in Blender renders, four places on one site].

**Concrete slabs that fade into grass.** One site, look checked in renders only:
- Let the **grass overlap the outermost slabs**: grass is Texture 2 on the slab side, and its alpha rises to 1 at the shared edge. The triangles on the grass side stay pure grass.
- Rejected: a separate atlas of slab edges (a bright row and a straight line) and half-transparent slabs over blades of grass (an odd mixture of both).
- The fade is as wide as the triangles at the edge. Add a row of vertices about 0.6 m inside. The fade was then 0.24-0.66 m wide, and up to 4.7 m without the row [measured].
- Another way, also seen in renders only: on the **grass side** take the slab texture as Texture 2, continue its UVs from the neighbouring slab, and let the alpha fall from 1 to 0 over one triangle. It needs a row of vertices about 0.6 m from the edge, on the grass. Use one of the two ways, not both.
- One triangle has room for only one second texture. Decide which transition wins where three surfaces meet.

**Triangular teeth on a border** appear when the two sides of a shared edge have a different mixture. Give both sides the same look there, and alpha 1 at a border with clean asphalt. As a check, add up the length of the edges whose sides differ.

**Dirt road.** Use a tile as wide as the road, V along the direction of travel, with two dark wheel strips and lighter gravel on the middle hump and the edges [renders].

**Let the cross-section of the road show, but quietly.** Asphalt looks right when the driver can read the road across its width: wheel strips, middle, dirty edges, and the crown and ruts of the mesh [user decision, one stage].
- Texture and mesh must agree: a rut in the mesh lies under the darker strip in the texture, and the strips follow the road, not the driving line.
- Keep it subtle. In the accepted textures the strips differ from the asphalt beside them by about 13-16% in mean brightness, with soft borders; the plain asphalt tile has no strips at all [measured].
- No evidence of ruts means no ruts in the mesh. Tone alone is enough there.

**Wavy streaks along a road** come from the UVs. Take U from the signed perpendicular distance to a line with a point every 5 cm and an interpolated direction. The 99th percentile of the stretch fell from 2.53 to 1.62 [measured]. Do not clip UVs to the edge of a patch: clipping stretched 344 m² of triangles around the patches, and 0.1 m² was left without it [measured]. If streaks stay at a joint of two surfaces in a bend, compute U at a right angle to the direction in which V grows.

`scripts/rbr_surface.py` computes UVs, edge blend and colour.

### Broken road edge
For an old road without a kerb, where photos or video show earth and rubble on the asphalt (checked on renders, one site):
- First correct the outline from the orthophoto. Asphalt drawn too wide, or with a square notch, still looks wrong under any texture.
- Then blend earth, fine rubble and leaves onto the asphalt in patches that reach .1–1 m inwards [eyeballed]. An even strip only moves the hard line.
- No rubber on the dirt: cut the tyre marks where it covers the asphalt.

## Variety
A stage looks good when surfaces and details change along the way: old and newer asphalt, slabs, setts, gravel, patches, different kerbs, fences and walls [user decision, one stage].
- Take the variety from the real place. Go through photos and orthophoto and list every surface and every kind of detail in the route table; most places have more than you first model.
- Do not merge similar surfaces into one material to save work. Do not invent a surface to fill a dull stretch either.

## Repetition
- Look down long straight parts and across squares; repetition shows there, not in close views.
- Vary by variants, slow tone changes, and rotated or mirrored instances. Do not add random damage.
- Neighbouring objects of one kind must differ: the reference project used up to 4 variants per colour set of tyre stacks.
- Tyre stacks stand close to the car, so the tread must be dense and readable, with real tyre proportions. A plain dark cylinder was rejected by the user of the reference project. Fix it in the `tyre` texture first, not with more triangles.
- Scatter plants in clumps with gaps, not on a grid.
- Before you accept a ground texture, lay it out 4 × 4 and look at it from the driver's eye height. One clear stain becomes a pattern.
- Do not draw repairs or patches into a tile: in an 8 m tile they form a visible grid on a large square. Keep the tile plain and place patches separately, see "Patches and surface direction" in [mesh.md](mesh.md).

## Textures from photos
- A photo is not always the better texture. It repeats its stains and can show joints twice. For paving, draw the raster and take only tone, grain and wear from photos.
- A perfectly even raster looks new. Measure in the photos how much the tone differs from stone to stone and how crooked the joints are, and draw that.
- Take the colour of plants and surfaces from photos of the target season and weather. The layout may come from another year.
- Compare from the driver's height, next to an onboard frame of the same place. A texture that looks good from above can fail there.
- Ask the user for photos like this. Ground: straight down, dry, overcast, with something of known size in the picture. Plants: the whole plant against the sky, overcast, at least 2500 px high.
- A mask made by a colour limit on a **drawn** texture is wrong after you replace the drawing with a photo. Keep the old mask, or make it from the layout.

Textures that shimmer, bleed, repeat or show streaks at a distance: [lod.md](lod.md).

## Markings and decals
- Model road markings as thin meshes slightly above the road: 2 cm in the reference project (assumed value; flicker in the game not verified).
- A painted line lies flat on the asphalt, never on a kerb or on grass. Clip it to the asphalt with a margin from the kerb, and take its height from the mesh **triangle** under each point, not from the nearest vertex. Check every point: asphalt below, at least 4 cm from the kerb, 0.2-3.5 cm above the ground (limits from one site). `scripts/rbr_check_lines.py` checks it; drawing the lines stays a site script.
- No collision on markings and other decals.
- Put the marking objects in a collection named `painted_lines`: `rbr_preview` then shows them as a layer of their own.
- Take position and wear from orthophoto or photos of the target date.
- Store one real line as one line, not as pieces placed by eye. Fit it to the orthophoto with a cheapest-path search along the paint: the median of cross-sections bends towards tree shadows. Lay the result over the orthophoto and check the distance to the road edge.
- Tyre marks: [course-objects.md](course-objects.md).

## Stretched sides: kerbs, steps, low walls
"Fine from above, stretched from the side" has two different causes. Measure before fixing.

- **Measure:** take the Jacobian of the UV map, in metres, in the plane of each triangle. The ratio of its singular values is 1.0 when nothing is stretched. Report vertical, sloped and flat faces separately.
- **Wrong UV:** compute V of the side per vertex, as the 3D distance along the face from its top edge. The reference project required a 99th percentile below 1.5.
- **Streaks in the texture itself:** plaster with vertical stains looks stretched on a low step even with perfect UVs. Use a texture without direction on low and flat concrete.
- **Windows and plinths that step along a curved wall:** each piece took its own ground level. Give the whole wall one common level.
- **Kerb side darker than its top:** wanted. Together with the band in the shadow map it makes the kerb readable, see [shadows.md](shadows.md).

## Plants
How to build every kind of plant, from tufts to far woods, with sizes: [vegetation.md](vegetation.md). Here are the rules for their look.

- Moving plants near the road are **Object Block** materials, not Geom Block. Movement comes from vertex attributes: frequency, amplitude and phase offset. `rbr_scatter` writes them (`--sway`).
- If a material reads these attributes, **every** mesh using it must have them, also still trees (amplitude 0). A missing one is an export error for each object, although Blender looks fine.
- Amplitude is 0 at the base. In the two official examples the top had up to 0.2, frequency 0.16–0.24, with a random phase per clump (measured). Such small amplitudes were not noticeable in the game; the reference project then chose 0.4–0.5, not yet verified in the game. A few other stages read later use up to about 1 at frequency 0.8–1.2 (measured). Flags need more: [effects.md](effects.md).
- Blades are narrow, almost upright and darker than the ground texture. Wide, tilted, bright blades look like fern from close up and like leaves from above. If the plane is wider in proportion than its picture, the lean grows by the same ratio [eyeballed, on renders].
- Plants from an atlas: a cell stretched 2 times still looks good, 4.3 times is blurred [eyeballed].
- Every transparent plane costs frame rate over its whole area, also where the picture is empty. Rich trees near the road, flat strips and single planes behind: [performance.md](performance.md).
- Grass is clumps of 2–3 crossed planes with alpha. Turn crossed bushes so that they miss trunks and posts.
- Grass clumps left out of the shadow bake can glow against darkened ground. `rbr_shadows` darkens each tuft of `rbr_scatter` by the shadow at its foot; for clumps of your own, copy the ground tone under the clump after baking.
- The same holds for every plant without a shadow map. One site used the ground's shadow times its light, plus darker copies of the plant material for half shade (×.76) and deep shade (×.55) [eyeballed].
- **Hedges:** a box with a leaf texture looks like a flat fence and was rejected in the game. Use rows of separate bushes with different sizes and turns: draw the hedge as a line in `sources/route/plants.geojson` and `rbr_scatter` makes the row. Their collision is separate: [exporter.md](exporter.md), section 6, "Hedges and bushes".
- **Tree rows, woods, undergrowth:** the same file, a line or a polygon with `kind`, `height_m`, `spacing` and `source`. Draw only what a photo or map shows. The outline is evidence, the single plants in it are not: list the trees that matter in `plants.csv`. Only the foot of a plant is kept off the road, so end a wood about half a crown before the edge; `rbr_check_drive` and `rbr_check_overlap` found trees of a wood drawn up to the road [measured on the demo].
- **Shrubs growing through a fence:** let some branches pass to the road side, but only where the fence stands far enough back. One site kept every shrub at least 2.5 m from the driven line. Crossing the fence is intended here; crossing the car's space is not, so run `rbr_check_foliage` and `rbr_check_drive`.
- **Crossed planes seen edge-on** are thin bright streaks. Near the road turn them so that no plane points at the driver.
- Planes near the road overlap the car's space with their transparent parts. `rbr_check_foliage` counts only visible pixels; `rbr_check_drive` counts the whole plane.

## Season and weather
- Take the season from the target date: leaves, grass colour, fallen leaves, bare branches, wet patches. Do not mix photos of different seasons without noticing.
- Orthophotos are often from spring or summer. Use them for position, not for winter colours.
- Overcast light needs no strong directional shadows; sunny light must match date and hour.
- **Plant colours from a video:** exposure changes from frame to frame. Divide the colour of trees and grass by the brightness of the road in the same frame, take the median of 20 or more frames, and do the same with renders that have the baked shadows [used on one stage, 22 frames].
- Start with **one** tint set and one weather while building; before you hand the stage over, fill all day weathers ([exporter.md](exporter.md), section 9). Each further tint set needs its own shadows. Each ticked surface state (Dry, Damp, Wet) needs an image for every texture.

## Blender renders and the game
- The preview render is darker than the game. For a picture close to the game: no lamps, exposure +0.75 EV, and sky and fog colours divided by the exposure [one site, overcast].
- Median colour (sRGB) there, render / game / onboard video [measured]: asphalt 130,128,121 / 130,128,129 / 141,137,138; grass 110,117,73 / 114,118,85 / 103,120,68; trees 92,87,76 / 97,93,89 / 96,90,89.
- Fog as a volume in the World turns the car black. Use a box with a volume [renders].
- Arrow heads painted on the road: build them as quads from their corners.

## New ground texture invisible or too dark?
Check in this order: grass clumps covering it; brightness of the vertex colour; blend alpha. Compare colours on a render and a photo of the same place, **after** baking shadows.

## Texture licensing
- Use your own photos, textures drawn by script (`scripts/rbr_textures.py`), or sources whose licence clearly allows use in a published mod.
- Textures and models from other stages, the original game or example scenes are not free to reuse unless their licence says so.
- Orthophotos have licences too: check if derived textures may be redistributed and how to credit them.
- Leave out logos and advertising unless the user has the right to use them. This includes the example logos in `assets/objects/`. Blur people and number plates in photo textures.
- Write source, author and licence of each texture into `docs/SOURCES.md` when you add it, not at the end.
