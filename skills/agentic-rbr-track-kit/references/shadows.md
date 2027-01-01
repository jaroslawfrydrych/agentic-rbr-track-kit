# Shadows: bake them last

RBR does not cast live shadows from your buildings and trees onto the ground. They are baked into shadow maps on the ground (Geom Block Near). Official page, read it first: [shadows](https://richardburnsrally.github.io/blender-track-exporter/shadows.html).

`scripts/rbr_shadows.py` does the procedure. This file explains it, so you can check or change it. Numbers come from one site unless stated.

## When

- Baking is the **last** modelling step. Any change to the ground mesh, or a new unwrap, makes the bake invalid.
- Moving or changing a building, wall, fence, gate or tree does not break the UVs, but the shadow is then in the wrong place. Bake again.
- A script that builds the scene from zero deletes the bake. Run the bake at the end of that build.
- A changed PNG texture needs only a new export.
- Bake a small trial first, look at it, then bake in full.

| Run | Pixels per metre | Samples | Atlas | Bake time [measured, laptop CPU] |
|---|---|---|---|---|
| Trial | 1 | 8 | 852² | 38 s |
| Full, with the kerb band | 4 | 64 | 2040² | 224 s |

## Before you start

- Ground vertices are merged. Islands form only where faces share vertices.
- Collision, driveline, objects and plants are final.
- Walls, fences and gates have no gaps at bends, corners and the foot: see "Walls, fences and gates" below.
- The right tint set is active. Only the active one is baked. Repeat for each further tint set.
- The `.blend` has a backup copy, or can be rebuilt by a script.

## Procedure

All operators work in `blender -b` [measured]. Each must return `{'FINISHED'}`.

1. **Strength.** Write the vertex attribute `shadow-strength` on the ground: 1 near the driven area, falling to 0 further away. Starting values: 1 up to 15 m, 0 from 35 m [proposal, one site]. Average it per vertex, so there are no steps.
2. `bpy.ops.rbr.unwrap_shadow_uvs()` creates the UV map `shadow-uv`.
3. `bpy.ops.rbr.create_shadow_images()` creates the atlas.
4. `bpy.ops.rbr.add_shadow_readback()` adds the `RBR Shadow Readback` modifier.
5. `bpy.ops.rbr.wire_shadow_materials()` connects the materials and sets Shadows to Blend. The script then sets `shadow_mode` to `MULTIPLY`, see below.
6. `bpy.ops.rbr.prepare_for_shadow_texture_bake()` selects the objects and the target image.
7. `bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT','COLOR'}, margin=...)` with Cycles.
8. `image.pack()` for the atlas, restore everything you changed for the bake, save.

Settings in `scene.rbr_shadow_bake`:

| Property | Value | Note |
|---|---|---|
| `pixels_per_metre` | 4 | 1 for a trial |
| `min_pixels_per_metre` | 0.5 | faces with little strength |
| `margin` | 3 | space between islands |
| `bake_margin` | 2 | must be smaller than `margin` |
| `centreline` | driveline or road curve | empty uses the driveline |
| `missing_strength` | `'ZERO'` | meshes without the attribute |

The atlas in the scene can be up to 16384², the exported maps up to 4096².

## Multiply or Blend

The add-on has two ways to use the map. The kit script uses **Multiply**.

| | Multiply (kit script) | Blend (reference project) |
|---|---|---|
| What the map does | multiplies the vertex colour; 1 changes nothing | **replaces** the brightness of the vertex colour, by strength |
| What goes into the map | only what objects take away from the sky light | the light **and** the brightness of the vertex colour |
| `shadow-strength` | ignored by the shader [read from the add-on code], so the script fades the map itself | used by the shader |
| Edge of the mapped area, add-on preview | no visible step: 102.6 and 102.8 of 255 [measured] | mapped side darker: 85 and 103 of 255 [measured on the demo] |
| In the game | not driven yet | shadows visible on one site [game] |

If you choose Blend in your own script, a bake of light alone removes the dirt and wear painted into the vertex colour. Give the ground a plain Diffuse with colour = (brightness of the vertex colour)^2.2, because the map is stored in sRGB, and look for a step where strength reaches 0.

A long tail of low strength wastes atlas space in both modes.

What the script does, so that you can check it:
1. It bakes the ground alone, then the fade, then the ground with all objects.
2. The map is the third divided by the first, faded out between `--full` (15 m) and `--zero` (35 m) from the driven area.
3. `--bounce` (0.3) adds back light reflected from walls and ground, which the bake ignores.
4. `--skip PREFIX` leaves out objects that must not cast a shadow, such as flat decals. The tufts of `rbr_scatter` never cast one.
5. It stops if the scene already has baked shadows. Run `rbr_scene` again first.
6. It adds a dark band at the foot of every kerb (`--kerb`), see below.

## Dark band at kerbs

A kerb looks flat without a dark line at its foot, and the plain bake does not give one. Shadow from an overcast sky fades within about one kerb height, 3-15 cm, but one texel at 4 px/m is 25 cm wide. So the script draws the band, and the kerb texture has a darker side.

1. **On the road, in the shadow map.** Brightness is multiplied by `1 - 0.5 * h * (1 + cos(π * d / 0.6 m)) / 2`. `d` is the distance from the kerb foot. `h` grows with kerb height, is full from 4 cm and is smoothed over about 1 m along the kerb, so the band does not flicker. Only the side that the kerb face looks at gets the band, never the pavement behind it.
2. **On the kerb face, in the texture.** An 8 cm face is about a third of a texel, so the map cannot darken it. `KERB_SIDE` (0.7) in `rbr_textures.py` does. This also works outside the mapped area.

- All these numbers were chosen by eye against a well-made stage. They are not checked in the game.
- The band is drawn as a map seen from above (10 cm pixels) from the line of the kerb foot, and the bake reads it by position. Do not store it at triangle corners: road triangles are 1-4 m long, so the band gets dark wedges and gaps. On one site more than 0.1 of brightness was wrong on 2.6% of the band area [measured], and the user saw it.
- A Cycles bake read a picture that existed only in memory (`images.new`, also packed) as black, without an error [measured, Blender 5.3.1]. Save it to a file first. `rbr_shadows` does, and stops when the band does not reach the map.
- The kerbs of one site were 4 / 8 / 14 cm high at the 5th, 50th and 95th percentile [measured].
- The band is multiplied **after** the map is divided by the bare ground. The division removes every shade the ground casts on itself, so a band added before it would vanish.
- `--kerb 0` turns the band off, `--kerb-width` sets its width. The script finds kerbs by the face attribute `kerb` from `mesh.npz`. If you write your own mesh, fill it: 0 no, 1 side, 2 top.
- Raising the pixels per metre instead costs atlas space and still shows little.
- Compare close views with and without the band. It should read as dirt and shade, not as a painted line.
- Do not paint a second dark band into the picture of the kerb side: the side then looks cut in half. One even, darker tone is enough. In photos of one site the side had 0.70-0.77 of the brightness of the top [measured].

## Walls, fences and gates

One rule for everything that stands on the ground and casts a shadow:
1. **Close the joints before the bake.** A gap at a bend or corner lets light through and leaves a bright streak in the shadow. How to build them: "Joints of walls, fences and gates" in [mesh.md](mesh.md).
2. **Hide the bottom edge** in the ground or in the wall below. Keep a real opening, such as the space under a gate.
3. **Darken the foot of solid parts**: low wall, base of a fence, building wall, post, solid gate leaf. Do not do this for mesh and open bars; their shadow comes from the alpha of the texture [proposal].
4. **Bake again** after any change to them.

### Dark band at low walls
A low wall has the same problem as a kerb. The reference project uses this band at low walls, fence bases, terraces, steps, gates and building walls. `rbr_shadows -- --wall 0.55` draws it; without `--wall` there is none. It finds the solid objects that stand on the ground, uses the width below, and has one strength for all sides. It is written to skip mesh, bars (texture with alpha) and movable objects [unverified: tested on the demo stage with one low wall]; look at the result before you keep it. Kerbs keep their own strength in `--kerb`. For a different strength on the sunny side, write a site script. Values from one site [eyeballed, not checked in the game]:
- Width `0.4 + 0.5 * H`, kept between 0.6 and 1.2 m, where `H` is the height of the wall. Full strength from H = 0.4 m.
- Strength 0.45 on the sunny side, 0.7 on the other. Draw it only on the outer sides, not under the wall.
- Treat a narrow post as a low wall. Darken both sides of a solid gate leaf. Give a plinth the strength of the full wall above it, not of the plinth alone.
- Skip mesh and bars. If you skip them by material name, compare your list with every material that uses alpha: one mesh gate got through a name list.
- Split the face of a low wall into 3 strips by height and darken the lowest by vertex colour.
- Texels under the wall are zero after the bake. Fill them from their neighbours before you apply `--bounce`, or black wedges show beside the wall.
- Keep walls and kerbs in separate channels of the band map, so that you can change one alone.

## Cycles set-up

- The RBR Shader glows in Cycles. Give each material a second Material Output with target `CYCLES`, and set the original to `EEVEE`.
- Ground: white Diffuse for Multiply, the Diffuse described above for Blend. Other objects: plain grey Diffuse.
- Leaves, fences and nets: mix Diffuse and Transparent by the texture's alpha. Set `transparent_max_bounces` to 64, or dense trees turn into black boxes.
- Overcast: no sun lamp, white world, strength 1. Open ground should come out near 0.97 and never above 1 [measured].
- Sunny: a Sun lamp with the direction for the date and time [not tested by the kit]. It must match `light_direction` in the world settings.
- `toggle_exposure_check` shows light above 1 in magenta.
- Sky-only light makes places beside walls too dark, hence `--bounce` 0.3: `out = 0.3 + 0.7 * baked` [eyeballed against photos on one site].

Hide from render during the bake, then restore:
- collision shapes
- the Super Bowl backdrop
- flat overlays such as road lines and manhole covers
- grass tufts: they only add noise

## Traps

| Trap | What to do |
|---|---|
| The operators take every Near Geom Block, buildings too | set `geom_block_type` of the other materials to `ANY` during the bake, then back to `NEAR` |
| Grass tufts glow on shaded ground [game] | after the bake, darken each tuft by the shadow of the ground under it. `rbr_shadows` does this for objects named `tufts_`, never below `--tuft-min` (0.3, or tufts turn black [eyeballed]), and prints how many it darkened [exported on the demo, not seen in the game]. It takes the mean of all tint sets, because a vertex has one colour |
| Bright streak in the shadow of a wall, fence or gate | a gap at a joint or under the foot: close it in the mesh, then bake again |
| Atlas empty, exit code 0 | check pixel values, see below |
| Bake never starts with many objects | hiding objects one by one took over 10 minutes at 74,000 objects; set `hide_render` with `foreach_set` or hide whole collections: 18 s [measured] |
| Bake stops overnight | the computer went to sleep. On macOS start it with `caffeinate -i` |
| Shadows gone after a small fix | `rbr_scene` builds from zero, so the bake is lost. Collect fixes, then bake once: about 92 min at 74,000 objects [measured, one computer] |
| Atlas lost after saving | pack the image before saving |
| Hard edge where the strength ends | make the falloff longer; in Blend also bake with `COLOR` |
| Atlas too large | shorten the falloff before you lower the pixels per metre |
| Dark ground after the bake | expected: ground became 3-6% darker [measured]. Compare textures and photos after the bake, not before |
| An object far from the road has no shadow | the strength has fallen to 0 there, and Any ground gets no map. Set full strength and `NEAR` for the ground triangles under it (14 triangles for one vehicle [measured]): strength 1 on all corners of the triangles under the object and 1.5 m around it. Call `view_layer.update()` before you read `matrix_world`, or the place is wrong. `rbr_shadows.py` does not do this; use a script in `tools/` [measured, one site, not tested in the game] |
| Light and dark wedges on the asphalt beside a kerb | neighbouring triangles lie in different islands of the shadow UV, and one texel is 25 cm: jumps of 0.05-0.14 in brightness [measured, one site]. To tell this from a fault in the texture, render once with the shadow strength at 0 |
| A new material in a copy of a baked scene has no shadow | copy it from a baked material of the same ground, then change the texture |

## Checks

1. Every operator returned FINISHED.
2. The atlas is not empty and its maximum is at most 1. Print the 1st, 50th and 99th percentile. Reference: 0.42 / 0.81 / 0.97, overcast, Blend with the kerb band on a dense urban site [measured]. In Multiply open ground is 1.
3. The same camera view before and after: soft shade under trees and beside walls, no bright streaks at the joints of walls, fences and gates, no seam where strength reaches 0, dirt still visible, buildings unchanged.
4. Trial export with 0 errors. Reference: 113,096 triangles in one shadow map, 66,985 with vertex colour only [measured].
5. In game: ground shadows were visible on the reference project [game]. Ask the user to look for glowing plants and seams.

If the package is too large, the export option "Simplify shadows (experimental)" can shrink the maps. Check the result in game.
