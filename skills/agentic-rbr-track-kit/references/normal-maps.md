# Normal maps for the road

A normal map gives a flat road texture relief in low sun and in headlights: joints between slabs, grain, cracks, holes. The mesh, the grip and the car do not change.

Only players with RBRHUD 0.5.0.23 or newer see it (RallySimFans plugin v76, 2026-12-13). Plain RBR ignores the files. Exporter 1.0.0-rc.8 does not write them, so they are added **after every export**.

## Use

1. Put `"normal_maps": {}` in `stage.json`. That is enough for the ground textures of `rbr_textures.py`. Your own textures need an entry each, see below. Without the section the script changes nothing. Use the picture name (`asphalt`) in the settings. A kit scene packs the texture as `asphalt.png.TARMAC_FINE_CLEAN_DRY`; the script finds the picture and writes `asphalt.png.TARMAC_FINE_CLEAN_DRY_normal.dds` [not seen in the game yet: the maps tested there had plain names].
2. Look first: `python SKILL/scripts/rbr_normals.py --png model/normals`. Each picture shows the texture, the map and the relief lit from the top. This draws every ground picture, also those that get no map in the package (next section).
3. After the export: `python SKILL/scripts/rbr_normals.py model/export/stage/<ID-Name>`. With animated people, give the copy with people. It needs free disk space for a second copy of the package plus the maps.
4. To have it done by the button, add a step at the end of `export` and of `pacenotes` in `tools/build.json`, after `rbr_characters` if you use it: `"python rbr_normals model/people/<ID-Name>"`. `rbr_characters` makes the copy anew, without maps.
5. Test in the game, see "Test".

**Which textures get a map:** only those of a Road Surface material, which the export puts into the folders `new`, `normal` and `worn`. A kerb, pavement, grass or gravel with another material lies directly in `dry/` and gets none; whether RBRHUD would read a map there is not checked.

**Not seen in the game yet:** when the three ages of a texture are the same picture, the export packs only `new` and points the other two to it in `TextureFilenameMap<ID>.ini`. The map then lies only beside the `new` file. The stage tested in the game had all three files. If the relief shows on a new road and not on a worn one, this is the place to look.

```json
"normal_maps": {
 "textures": "model/textures",
 "surfaces": {
  "my_asphalt": {"tile": [8, 8]},
  "my_slabs":   {"tile": [4, 4], "joint_mm": 3, "joint_m": 0.32},
  "my_hexagons": {"tile": [2.8, 3], "joints": "any", "joint_mm": 18, "crack_mm": 5},
  "my_hexagons_overgrown": {"like": "my_hexagons", "fill": 0.5},
  "my_holes":   {"tile": [12, 12], "crack_mm": 3, "hole_mm": 20, "holes": "model/holes.npy"},
  "my_painted": {"tile": [16, 24], "flat": true},
  "my_verge":   {"tile": [8, 16], "by_age": true},
  "my_mud":     null
 }
}
```

`python SKILL/scripts/rbr_normals.py --help` explains every key. An entry replaces the default of a kit texture as a whole.

## Rules

- **Relief is shape, not darkness.** "Dark = deep" turns stains, patches and paint into pits. The script takes joints only from long straight dark lines (or, with `"any"`, from narrow dark lines), holes only from a mask.
- **The tile size must be true.** The slope is depth divided by metres. A wrong tile makes the relief too weak or too strong.
- **`joint_m`** is about 2/3 of the shortest side of a slab. Too short: stains become joints. Too long: joints disappear. Check it on the `--png` picture.
- **Do not give `joint_mm` to a picture without joints.** The threshold follows the strongest lines of the picture, so noise would become joints.
- **Narrow joints vanish in the mipmaps.** Real depth was too weak in the game: 9 mm joints of hexagonal pavers were hardly visible, 18 mm with a wide bevel looked right [one site]. Exaggerate the depth of narrow joints.
- **`by_age`** only when the drawing itself changes with wear, such as sand that moves. A change of colour needs no own map.
- **Two textures with the same layout** (clean and overgrown) use `like`, so the joints stay in the same place.
- The mask of holes must be the one that drew the holes in the picture. If the holes are also in the mesh, leave them out here.

## Format

| What | Value | Known from |
|---|---|---|
| File | `<texture>_normal.dds` beside `<texture>.dds` in `track-<ID>_<tint set>_textures.rbz` | seen working in the game, one site |
| Folder of a road texture | `track-<ID>_<tint set>_textures/<dry, damp, wet>/<new, normal, worn>/` | read from exports |
| Package | plain zip; stored and deflated entries both work | seen working in the game, one site |
| DDS | A8R8G8B8 without compression, all mipmaps. Side up to 1024: 5.6 MB for each file, 2048 is 22 MB | seen working in the game, one site |
| Red | to the right of the picture | seen working in the game, one site |
| Green | **down** the picture (DirectX) | tried both ways, night, one site |
| Alpha | gloss, 255 everywhere | instructions of RBRHUD; effect in rain not checked |
| `.ini` | no entry is needed | one site |

Strength of one texture is set in the map (`joint_mm`, `grain_mm`). `normal_strength` in the F4 editor of RBRHUD (Tools / TrackSettingsEditor) changes all textures at once.

Every copy of a map counts: one for each state and each age. On a stage with 31 road textures, three states and three ages, 279 files grew the package from 631 to 1477 MB and took about 70 s [measured]. Damp and wet use the map of the dry road.

## Test

Plain daylight under clouds hides both errors and the effect. Inverted green shows only when you look along V of the texture, so one view is not enough.

1. Drive at night with headlights, or in low sun, on a surface with clear joints.
2. Stop, look, then turn the car by 90 degrees and look again.
3. The edge of a slab that faces the car must be bright and the joint must look sunken in **both** directions. Joints that stand up like ridges in one direction mean wrong green; in the other direction wrong red.
4. Compare the same place without the maps. Keep the package from before as the way back.

Not checked yet: low sun, rain, and the cost in frames per second. Test these before you publish.

## When it goes wrong

| You see | Reason |
|---|---|
| No relief on one surface | its texture is not in `new`, `normal` or `worn`, see "Which textures get a map" |
| No relief at all | RBRHUD too old, or an export or `rbr_characters` ran after `rbr_normals` |
| `no settings for ...` | a road texture of the package has no entry: give its tile, or `null` |
| Joints stand up | the map was made by another tool with green up |
| A straight edge of light around a patch or a painted line | add `"flat": true` |
| A seam at every repeat | the picture itself does not repeat: `"edge": true` |
| The stage does not load after copying | put the package from before back. The game must be closed while you copy |
