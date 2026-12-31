# Adapting to other places and surfaces

> **Two stages have been built with this method and driven by the user:** a short urban asphalt stage, and a countryside stage of about 9 km on narrow asphalt with a village, wooded gorges and about 0.7 km of gravel. Sections marked *unproven* are guidance, not experience. Tell the user so. The two sites needed different things: do not carry a rule from one to the other without evidence.
>
> Before building a whole stage of another kind, make a **small sample** (one typical stretch with its surface, edge, one of each object type and collision), export it, and let the user drive it. Write what you learn to the Lessons section of `docs/LOG.md`.

Numbers here come from one site each and are labelled. Measure your own in your sources or in the sample.

## For every place
1. Look for evidence first: what the wheels touch, what limits the road, what the car can hit, what closes the view.
2. Define the surfaces in `stage.json` → `surfaces`: one class for each ground that drives or looks different.
3. Choose physical materials below as a **starting point**. The exporter docs give no friction values; tune in the game.
4. Zones, collision limits and evidence rules in [mesh.md](mesh.md) still apply.

The names below are from exporter 1.0.0-rc.8. `{A,B}` means choose one. List all in Blender's Python: `from bl_ext.rbr.rbr_track_exporter.types import MaterialId`. For damp and wet, prefer the exporter's automatic maps ([physical materials](https://richardburnsrally.github.io/blender-track-exporter/physical-materials.html)).

| Ground | Starting material |
|---|---|
| Good / patched / ravelled asphalt | `TARMAC_{FINE,MEDIUM,COARSE}_CLEAN_DRY` |
| Smooth concrete | `TARMAC_FINE_CLEAN_DRY` |
| Asphalt with sand or gravel on it | `TARMAC_{FINE,MEDIUM,COARSE}_{SPRINKLED,COVERED}_DRY` |
| Setts, cobbles | `SETT_DRY`, `COBBLE_DRY` |
| Gravel | `GRAVEL_{FINE,MEDIUM,COARSE}_{SHALLOW,DEEP,DEEPER}_DRY`, `US_` variants |
| Soil, field, forest track | `DIRT_{HARD,MEDIUM,SOFT}_DRY` |
| Grass | `GRASS_HARD_DRY`; one grip for the whole stage ([exporter.md](exporter.md), "Grass") |
| Rough ground, rock | `ROUGH_{ROUGH,VERYROUGH}_DRY` |
| Snow | `SNOWONGRAVEL_{SHALLOW,MEDIUM,DEEP}`, `SNOWONICE_{SHALLOW,MEDIUM,DEEP}` |
| Snow bank, ice on asphalt | `SNOWWALL`, `SNOWWALL_BOTTOM`, `BLACK_ICE` |

Matching a real surface to a name is a judgement: mark it unverified until driven.

### Tips for surfaces
From one urban site, unless marked.

- Good asphalt changed from `TARMAC_FINE_CLEAN` to `TARMAC_MEDIUM_CLEAN`, and the user then called the stage too slippery [game, one site]. It went back to FINE, and the user then confirmed that the grip is good in general [game, one site]. FINE is now the default, varied by 16 x 16 maps. If asphalt feels slippery, first check for a loose Texture 2 on the lane ([exporter.md](exporter.md), section 3).
- **Grip follows what is really there.** Setts, slabs and pavement are slippery when damp, which also discourages cutting. Choices made: `COBBLE_WET` for pavement, `SETT_DRY` for setts on the route [exported, not tested in the game]. The old exporter manual calls sett slightly grippier than cobble, without numbers. `COBBLE_WET` in the dry state is a deliberate exception to "paint the DRY names" in [exporter.md](exporter.md): a material that says WET is used on purpose as a slippery surface. How it changes on a damp or wet road is unverified.
- A strip of dirt needs both the look and the physics of gravel or dirt. A changed texture alone does not change grip: run `rbr_grip` after it.
- Old asphalt laid on concrete slabs may be smoother than the rest. Give it its own class if a source shows it.
- Sand collects along kerbs, up to about 1 m wide [eyeballed]. Use the edge blend.
- Paving with many joints, such as hexagonal slabs, is an even roughness. Do not model it as single bumps.
- Step between old hexagonal concrete slabs when it cannot be measured: 2 cm [user decision, one site].
- Take the outline of patches from the orthophoto. Do not take colours of small objects from compressed video.
- Before you add a bump, check that the LiDAR mesh does not have it already.
- Where a shortcut is possible, first look for what blocks it in reality: tyres, tape, blocks. Ask the user before you add something.

---

## City — *proven in part: open urban area, asphalt*
- **Evidence:** city edge maps, LoD2 buildings, LiDAR kerbs, street photos, onboard.
- **Surfaces:** several asphalts, concrete, paving, setts.
- **Mesh focus:** kerbs, junctions, squares, gates, manholes.
- **Roadside collision:** buildings, walls, posts, fences, parked objects.
- **Objects:** lamps, signs, bollards, street trees, hedges.
- **Lamps:** the arm of a single lamp is at right angles to its row and points to the main carriageway; a lamp outside a row is at right angles to the road edge; lamps on a median are double, with the arms across [user, one site]. Count all asphalt, not only the driven part, or lamps turn round where the route leaves the road. The rule agreed with 6 lamps in LiDAR within 1 to 23° [measured].
- **Not proven:** tram tracks and overhead wires, continuous old-town blocks, viaducts, tunnels.

## Village and open countryside — *proven on one stage*
- **Evidence:** orthophoto for field borders and driveways, LiDAR for ditches and banks, onboard for verges, gates and mud on the road.
- **Surfaces:** narrow asphalt with broken edges, gravel entries, soil, grass.
- **Mesh focus:** crown and camber, ditches, culverts, field entries, the edge drop from asphalt to verge. A ditch missed by smoothing changes how the stage drives.
- **Roadside collision:** trees near the road, poles, farm walls, fences, culvert heads.
- **Objects:** power lines, barns, road signs, bales, tall grass, lone trees.
- **Watch:** long views. Check the backdrop and where distant ground ends. Keep crops seasonal.

Lessons from the countryside stage:
- **Scale changes the work.** A long stage has tens of thousands of plants and objects: 37,000 in the export, 153 MB, 12 files [exported]. Write scripts that handle all of them at once, and budget the shadow bake in hours ([shadows.md](shadows.md)).
- **Road width** decides how fast the stage feels. Compare the mesh with edges seen in LiDAR intensity and the orthophoto every few metres; report the median error per section, not one figure for the stage. One site was corrected to a median of about 5 cm [measured].
- **Cut corners.** Cars drag soil and gravel onto the asphalt on the inside of bends. Where a video of a **late** starter shows it, add the picture and the `SPRINKLED` or `COVERED` physics. An early car shows a clean road.
- **Anti-cut posts** stand on the inside of bends, on the verge. Take each from video ([course-objects.md](course-objects.md)).
- **Small bridges:** warning plate, then tyre stacks, then railing, in the order the driver meets them ([course-objects.md](course-objects.md)).
- **Hedges and undergrowth** are rows of separate bushes, not textured boxes: lines and polygons in `plants.geojson` ([look.md](look.md)).
- **Roadside objects a car can hit** were made movable and heavy: garden fences, signs, thin trees [user decision, one site]. Trees over 6 m are fixed ([exporter.md](exporter.md), section 6).

## Forest — *proven in part: wooded gorges along a road*
- **Evidence:** a LiDAR ground class under trees (check density, gaps are likely), a leaf-off orthophoto, onboard for trunk distance and undergrowth. Canopy hides road edges on orthophotos, so confirm the width another way.
- **Surfaces:** gravel, soil, needles and leaves, grass in the middle strip.
- **Mesh focus:** road profile, ruts and banks, stumps close to the edge.
- **Roadside collision:** trunks next to the road first; no detailed collision deep in the forest.
- **Objects:** few tree models, many instances in the front rows; flat strips with a picture of the same trees behind, see [vegetation.md](vegetation.md) (a row in one object gets one collision box per trunk only while the trunks are more than about 1 m apart, measured 0.4 m above the ground; where crowns touch the ground, make every tree its own object); undergrowth, log piles.
- **Watch:** stacked alpha planes were the main cost of frame rate on a stage with woods [game], and they cost shadow-bake time. Test a dense sample for frame rate before planting everything: [performance.md](performance.md).
- **Gorges and sunken roads:** the banks need plants down to the edge, roots and bare soil on steep parts, and no grass tufts on slopes over about 24° [eyeballed]. A trunk on a bank gets its collision from its own foot, see [mesh.md](mesh.md).
- **Not proven:** a forest road without asphalt, a closed forest over a whole stage.

## Mountain — *unproven*
- **Evidence:** LiDAR or terrain model over a much larger area, plus coarse terrain for distant ridges; photos of rock, barriers and retaining walls.
- **Surfaces:** asphalt with stones near rock faces, gravel, rock.
- **Mesh focus:** hairpins with changing camber, retaining walls, drops, rock faces. Steep faces need real vertical geometry; a height raster smears them. Overhangs and tunnels cannot come from a height raster at all.
- **Roadside collision:** guard rails, rock, walls; decide with the user what an open drop does.
- **Objects:** guard rails, marker posts, stone walls, galleries.
- **Watch:** much of the route is visible at once from above. Check that the brake wall has collision ground under it on steep slopes, and that no hairpin of the driveline bends more than 180° between two points.

---

## Asphalt — *proven on two stages*
Look for changes of asphalt, patches, broken edges and dirt at corner cuts. Rules: [mesh.md](mesh.md), [look.md](look.md).

## Gravel — *proven only as a part of an asphalt stage*
- Set the scene **Surface** to Gravel.
- **Evidence:** onboard for ruts, stones and depth; photos of the target date, because gravel roads change through a season and through an event.
- Decide with the user which state is modelled: fresh, normal or worn. The exporter supports these ages for road-surface textures.
- **Mesh focus:** ruts and crown only with evidence. Edges are soft: rely on blending more than on sharp borders.
- The gravel example in [mesh.md](mesh.md) gives measured densities.
- **A smooth gravel mesh feels like asphalt.** LiDAR is too coarse to show potholes. The user rejected the smooth version after driving it and accepted the one with bumps [game]; the pattern is in [mesh.md](mesh.md), "Rough gravel".
- A two-track gravel road needs grass or bare soil in the middle strip, stones at the edges, and worn wheel tracks in a lighter tone, if the video shows them.
- No tyre marks: rubber leaves none on gravel. On a mixed stage they stay on asphalt, concrete and setts ([course-objects.md](course-objects.md)).

## Mixed surfaces — *unproven beyond short changes*
- Split the mesh **exactly at the border** between surfaces, so that sound and grip change where the eye expects.
- Use `SPRINKLED` or `COVERED` asphalt where gravel is dragged out, with evidence.
- The scene has one Surface category: choose the dominant one and test how the rest behaves. About 0.7 km of gravel in a stage set to Tarmac drove without problems [game, one site].

## Snow and ice — *unproven*
- Set the scene **Surface** to Snow.
- **Evidence:** winter photos and onboard. Orthophotos and LiDAR are mostly made without snow, so road width and bank height must come from pictures or the user.
- Decide what lies under the snow (gravel or ice) and where bare patches are.
- **Mesh focus:** ploughed width, banks, rounded edges. Banks need collision; the exporter has a **Snow Wall** preset.
- **Look:** white ground shows shading errors and overexposure at once. Check brightness and fog early in the game.

## Rain and wet roads — *unproven*
- Tick only the surface states you will finish. Each needs an image for every texture ([scene settings](https://richardburnsrally.github.io/blender-track-exporter/scene-settings.html)).
- The exporter can derive damp and wet physical maps from the dry ones.
- The state of the road is separate from the weather: it does not come from the World [exporter code, not tested in the game].
- How much darker one official sample is [measured in its textures]: asphalt × 0.76 when damp and × 0.45 when wet; most other textures about 20 and 40 lower per channel, banners about 15 and 25. Wear changes little in the grip of two finished asphalt stages: about 6 of 32 maps, where the edge of the road goes CLEAN, SPRINKLED, COVERED and the driven lane stays clean [measured].
- Average brightness (0-255) on a finished gravel stage, dry / damp / wet: ground 94 / 80 / 52, road 148 / 130 / 58. Worn is only a few units darker than new [measured].
- `scripts/rbr_conditions.py` makes the damp, wet, normal and worn pictures from the dry ones. Run it after every script that writes textures. The scene build stops if a variant is older than its dry picture. Three states with three ages made the test package of the demo stage about 5 times larger (28 to 146 MB, uncompressed textures) [measured].
- All states with three ages make the package large, see "Size" in [exporter.md](exporter.md), section 10.
- Puddles: use evidence or low points of the mesh. Water Splash quads can be limited to wet weather ([mesh types](https://richardburnsrally.github.io/blender-track-exporter/objects-mesh.html)); a ford is active in all weathers.
- Rain, snow and fog are weather settings of the World ([world settings](https://richardburnsrally.github.io/blender-track-exporter/world-settings.html)).

## Night — *unproven, may not be possible as expected*
- The tint sets are Morning, Noon, Evening and Overcast; the exporter documentation we read has **no night set**.
- Two finished stages have night sections in one `TrackSettings` file, named `[<ID>o_e_<weather>_night]`, for all eight weathers [read from their files]. That the community launcher finds the night by this name is a [guess], not tested in the game. `rbr_weather.py --all-weathers` writes such sections with assumed factors [guess]; its check and `--fill` look only at the 24 day sections.
- Do not promise a night stage. Ask what the user expects, then export a short dark sample and let them judge headlights, lamps and fog.
- In the reference project the car lights came on in daylight and changed only with sun direction and atmosphere settings together; the threshold is unknown. The opposite also happened: a daytime stage looked like night because sun and extinction were set too low, see [exporter.md](exporter.md), section 9.
