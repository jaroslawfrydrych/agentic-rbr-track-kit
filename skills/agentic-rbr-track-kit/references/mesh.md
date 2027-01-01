# Mesh rules and numbers

Density makes sense where wheels feel it or the driver sees it. Everywhere else it costs frame rate and memory. On the reference project stacked plant cards cost far more frame rate than triangles: [performance.md](performance.md).

Labels: **measured** (read from a scene or data), **proposal** (starting value, not a norm), **one site** (from the reference project only). RBR has no published density standard that we know of.

## Measured in two official example scenes
Median edge length in metres, by distance from the driveline (measured):

| Band | Asphalt example | Gravel example |
|---|---|---|
| 0–2 m | 2.67 | 2.53 |
| 2–4 m | 2.15 | 2.31 |
| 4–6 m | 2.55 | 2.49 |
| 6–10 m | 2.89 | 3.17 |
| 10–20 m | 3.43 | 3.57 |
| Any, 80–160 m | 13.5 | not measured |
| Any, 160–320 m | 18.5 | not measured |

Triangles (measured):

| Part | Asphalt, about 6 km | Gravel, about 10 km |
|---|---|---|
| Total | 637,900 | 825,624 |
| Object Block near / far | 294k / 101k | 346k / 129k |
| Collision | 68k | 126.5k |
| Geom Block near / any / far | 64.6k / 12.7k / 3.9k | 126k / 11k / 5.3k |
| Super Bowl | 966 | 1.4k |

Both are stages of the original game's age. Newer stages may be denser; we have not measured any. Measure any scene with `scripts/rbr_mesh_stats.py`.

## Follow the road, not the driven line
- Edge loops follow the axis and edges of the **real** road, path or square, across its full width.
- A chicane, a hairpin between tyres or a cut corner does not change the mesh. The road runs on; the tyres are separate objects.
- Split junctions and squares along their outlines and surface borders.
- Model connecting roads that the stage does not use, with density falling with distance.
- "The road looks too narrow": first measure how far the texture of leaves or dirt reaches onto it (1.6 m on one site [measured]). Change the outline only after that.
- The driven line only selects density zones and defines the driveline.

## Zones and target sizes (proposal)
Measure distance from the **edge of the driven roads and squares**, not from the line.

| Zone | Edge length | Type |
|---|---|---|
| Full width of a driven road, plus 6 m | 1–2 m, along the road | Near + collision |
| Proven bump, gate threshold | 0.3–0.5 m, only locally | Near + collision |
| 6–20 m | 3–4 m | Near + collision |
| 20–40 m | 4–8 m | Near; collision everywhere the car can get to |
| over 40 m | 13–20 m | Any |
| Horizon and background masses | simple shapes | Super Bowl or Far |

- Near is visible to about 600 m and Far from about 550 m ([exporter features](https://richardburnsrally.github.io/blender-track-exporter/print.html)). Compact stages often need no Far.
- What goes to which level, and low poly models: [lod.md](lod.md).
- Collision must reach at least to the brake wall.

## General rules
- Leave flat areas sparse. Add an edge for a change of shape, surface or shadow, not "for density".
- Avoid long thin triangles where cars drive.
- Join zones with **shared vertices**. A gap in collision drops the car out of the world. Shared vertices are also needed to unwrap shadows.
- Only **one collision surface** under the car. Do not add collision to pavements, low steps or decals already covered by the ground.
- Do not duplicate geometry for a second lap.
- Make repeated objects (tyres, blocks, trees, lamps) instances of one mesh.

## Terrain from LiDAR
- Use ground points (class 2) and smooth them. Do not carry point noise into the mesh; it was about 5 cm per point in the reference project (one site).
- List holes in the data (under cars, buildings, bridges) and check each. A second flight can fill them after a **measured** height correction.
- **Drops beside the road:** an outlier filter can remove real points at the top of a bank and fill the gap with an average from below. The verge then disappears and the drop starts at the asphalt. Do not loosen the filter everywhere; that damaged other banks in the reference project. Set heights there locally, straight from the LiDAR points.
- When sampling heights from the mesh by nearest triangle centres, long thin triangles are missed and give NaN. Search wider for those points, and stop the script on any remaining NaN.

## Kerbs
1. Measure the step across the edge and average **along** it; single points do not show it. `scripts/rbr_kerb_steps.py` does this. The reference project used 5 m windows and got a value for only 74 of 135 sections of 20 m (one site). Draw the edge exactly first: an edge drawn 0.2-0.5 m off gave 5 cm where the kerb is about 10 cm (measured, one site), so treat the result as a lower bound.
2. Fill a gap from the same kerb nearby (up to 40 m there). If that fails, use a photo or ask. No evidence means no kerb. If the user or photos confirm that the kerb is **continuous**, fill every gap, however long, with one height: the median measured on that road. Interpolating between neighbours gave about 5 cm where the road had 9 cm, because LiDAR heights are a lower bound (one site). Refill about 2 m at both ends of each gap too, where the height ramps to zero. Check on the side faces of the mesh, not in the height table. `rbr_mesh.py` fills short gaps only; put the other heights into the kerb CSV.
   A missing measurement is not a missing kerb. On one site the script gave a value on only 74 of 135 sections, because it skipped bends, changing widths and places with few points [measured]. Fill the rest from photos or a rule agreed with the user.
3. Build kerbs only between a low surface (road) and a high one (pavement, verge). Accepted range there: 3–15 cm, up to 25 m from driven roads; beyond that it was noise or a bank. All these limits are starting values from one site.
4. Geometry: separate loops for road, bottom, top and back. Divide along the kerb like the road, finer only in bends. No bevels. Make chips with texture, and with geometry only where cars run over them.
5. Look at the result: LiDAR may have measured soil under a hedge instead of a kerb.
6. A step of 3-6 cm between a lane and grass can be the edge of the turf, not a kerb. Check steps near the lower limit on the onboard video and exclude the wrong ones by place. Do not raise the limit: real low kerbs would go too.
7. Heights to compare with, from one finished mesh: 5 % of the kerbs below 4 cm, median 9 cm, 95 % below 14 cm [measured in the mesh]. Where nothing was measured the user chose 15 cm beside a stand and 12 cm all round islands [user decision, one site].

Low steps in a curve: a pair of edge loops (±3 cm) per step, inside the ground mesh.
**Straight lines.** Real kerbs have no notches, zigzags or waves. These come from edge points read through shade or grass, and from joints of two outlines. Compare each kerb line with its own version smoothed over a few metres, list deviations above 5 cm and check each on the orthophoto. Correct the outline, not the mesh, then run the whole chain again.
Steps left by tracing a raster can be smoothed: use a line smoothed over 3 m wherever it stays within 7-10 cm of the line smoothed over 0.4 m, so real corners remain. The 95th percentile of the change of direction fell from 4.4° to 0.35° [measured, one site].

**A kerb needs a high surface behind it.** It forms only on a border between carriageway and grass or pavement. For a kerb between two paved areas, draw a narrow strip of that class behind it.

**A height you set by hand.** Raising only the top edge makes a hump: on one site the top was at 15 cm and the pavement 0.6 m behind it at 7 cm [measured]. Raise the ground behind the kerb too: fully for 1.5 m, fading out at 4 m (one site). A limit on the distance from the driven road, such as the 25 m above, silently cuts such a kerb. Check the step along its whole length.

Before you set a height by hand, measure the pavement every 5 m along the kerb. Where it slopes or has steps, one height for the whole kerb is wrong: let the top follow the pavement. Then check the ground 0.4, 0.8 and 1.5 m behind the kerb, not only at its edge.

Side textures: "Stretched sides" in [look.md](look.md).

**A kerb sunk to the road level.** The groove or hump is only 1-3 cm, so smoothing removes it: 3.3 cm became 0.9 cm on one site [measured]. Measure it against control lines moved 2-6 m to the side, give it two point rows of its own, and set its height as the last step. Keep other extra points, such as those for holes, at least 20 cm from the middle of the kerb, or one lands inside the stone.

## Patches and surface direction
All of this comes from one site and was checked in renders.

- **Direction.** Lay the UV of asphalt and of paving in a curve along the real road: U across, V along, in metres, from a smoothed axis half way between the edges. At a junction the main road wins. Test the direction against the road edge, not against the axis you used to make it.
- **Triangles between two axis places.** If the corners of one triangle fall on distant places of the axis, the texture is torn. Give such a triangle one rigid frame.
- **Joints.** Parallel carriageways share one length along the road. Neighbouring areas of the same surface use one direction and one origin: on a shared edge the UV may differ only by whole tiles.
- **Sharp border between two surfaces:** an edge in the mesh, a second row of points 0.3 m from it, and a material of its own. Vertex blending alone gives a soft, toothed border.
- **Single patches:** use the second texture of the ground material, weight 1 inside and 0 on the ring of points around it, UV in true scale. Do not clamp the UV in the ring. Two overlapping patches cancel each other, so keep them apart.
- **Flat decals on terrain:** divide them until they follow the ground within 1 cm. One 3.7 m quad was 9-10 cm off [measured]. Leave a gap at the kerb face.

## Small bridges and culverts
All from one site; the look was checked in renders.

- **The hump is already in the LiDAR.** Do not add it again. Compare the mesh with the points first.
- **Keep the ground level up to the wall or railing.** Drop to the ditch only behind it, and hide the drop inside the thickness of the wall: two rows of points, one on each side of the wall axis. Otherwise the road seems to fall away before the wall. Exception: a real strip of grass between road and drop.
- Rows that worked on one site: 0.14 m from the wall axis on the road side, 0.24 m on the drop side. Measure the distance of free points to the constrained **segments**, not to their vertices. A minimum-distance filter must not thin these rows, or earth shows in front of the wall: a smaller threshold there cut the wedge from 13 to 0 cm (median) and from 30 to 11 cm (95th percentile) [measured]. Check sections every 0.3 m.
- Join neighbouring points of each row with constrained edges. With points alone the triangulation can pull a triangle from the drop to the kerb: moving a kerb by 12 cm made a 35 cm dip in the road [measured].
- Take the height at the road side of the wall from the nearest road or kerb, not from smoothed LiDAR. Smoothing mixes in the ditch.
- Set these heights **locally**. Do not loosen the LiDAR filter for the whole site.
- A filter that removes points too close together can delete one of the two rows. Use a smaller limit there.
- Railing on both sides, straight, with a post at each end. Its top follows the road, not the ditch.
- Check from the driver's view and from the side: no gap under the wall, no slope in front of it. Then check that the collision ground runs on without a hole.

**Retaining wall with the road on the higher side.** Put one row 0.14 m from the axis on each side, a point at least every 0.6 m, both rows as constrained edges. On a wall 0.35 m thick, rows at 0.24 m lie outside it: the ground at the wall was up to 0.98 m off, and 0.08 m after the change [measured, one site]. Check both faces of the wall.

After any change to a kerb near the wall, check the ground at the wall again. A minimum distance of 5 cm between mesh points removed some points of these rows and left a 12 cm pit; 2 cm was fine [measured, one site].

**Joints of walls, fences and gates.** Leave no gap at a joint: light comes through it and spoils the baked shadow. This holds for low walls, building walls, fences and gates. Real openings stay open, such as the space under a gate. Low walls made of separate straight boxes open at every bend: gaps up to 4.2 cm, and 5.4 cm in the cap [measured, one site]. Build one strip instead. Neighbouring pieces share their corner points on the bisector of the angle, and so do the pieces of the cap. Put end faces only at the real ends, and let the texture run on along the whole wall. The gaps became 0 [measured, low walls only]. Hide the bottom edge in the ground or in the wall below. Shadows at the foot: "Walls, fences and gates" in [shadows.md](shadows.md).

**Gates** [asked for by the user, one site]:
- Leaves and posts stand level. On a slope the gap under the leaf changes, up to 25 cm.
- Both leaves of an open gate open to the same side.
- A gate post never stands on the road surface. Every post and strut reaches the ground on its own side and touches its neighbour without cutting into it. Look from both sides.

**Pillars and roofs.** Boxes made from building walls miss thin pillars: give each pillar its own cylinder. Run a fence under a roof right up to the wall [one site].

**Concrete apron.** Put it above the highest ground under it and keep grass tufts off it [one site].

## Manholes that stick out in the driving lane
Make them part of the ground mesh, not a separate object: a flat top and a gentle cone down to road level, sharing vertices with the road. A vertical side or a second collision body in the road may stop the car or let it fall through.

Reference values (one site): 4 cm high (eyeballed), top radius 0.38 m, base radius 0.85 m, 10 sides, slope about 6° (measured in the mesh). The cover pattern is a decal 1 cm above, without collision. Do not overlap a manhole with a kerb: thin triangles appear. In-game behaviour is unverified.

## Bumps only with evidence
Add a bump or hole only if at least one of these is true:
- a shake at the same place in several **separate** runs (two laps of one car are weaker proof);
- a trace in LiDAR;
- a photo;
- confirmation from the user.

With noise around 5 cm per point, a deviation under 3 cm proves nothing. Check first that the bump is not already in the LiDAR mesh, or you add it twice. Never add bumps to make a stage "more interesting". Record each in `sources/route/bumps.csv` with its source.

What else can look like a bump:
- A shake on video may come from a kerb, braking or body roll. Its place is known to 5 or 10 m only.
- A dip where the line crosses a kerb or a pavement may be the kerb or its ramp.
- A dip that is present in two flights is older than the first one. One was 12 and 13 cm deep in flights three years apart [measured].

Longer unevenness is already in the LiDAR ground. On one site the road deviated from its smoothed profile (sigma 8 m) by 3.1 cm RMS in the mesh and by 3.2 and 3.6 cm in two flights, with a correlation of 0.95 [measured]. Nothing shorter than about 1 m is in it. Do not add small bumps without a decision of the user. Even two sources that agreed were shown to the user first.

**Potholes that photos show and LiDAR does not:** 3 cm deep [user decision, one site, not measured], patches about 0.5 × 1.5 m and 0.9 × 1.6 m [eyeballed]. For a broken yard draw one mask and use it three times: for the texture, for a 3 cm hollow in the mesh and for the loose grip (`GRAVEL_FINE_SHALLOW_DRY`). Make the textures first, then the mesh [built, not driven]. A drawn pothole may be stretched up to 1.5 times; at 2 to 4 times it was smeared [renders].

`rbr_mesh` applies bumps to the driven surface only. A bump may be wider than the road: it fades to 0 over the last 0.4 m before the road edge [eyeballed], and the bank keeps its points and heights. Before this rule, bumps wider than a 2.6-2.8 m road left the road edge 9-14 cm rough, against 1-2 cm after it [measured on one site].

### A step across the road
Where the asphalt is worn down to bare earth, the car drops over a step. Look for it in the LiDAR mesh first; on one site it was already there [measured].
1. Measure the dip in the mesh **along the driven line**, once per lap; two laps cross it at different places.
2. If the user wants it deeper, add a small local offset that fades to 0 at its border. Record it as a user decision, not a measurement. One site: +4 cm turned dips of 5 and 4 cm into 9 and 8 cm [measured in the mesh; not tested in the game].
3. Assert in the script that the offset lowers some vertices and stays on the road, so that a later change of the outline cannot drop it silently.
4. Take the heights of the driven line, tyre marks and other overlays again from the new mesh, then run `rbr_check_drive`.

The dirt that belongs to such a place: "Broken road edge" in [look.md](look.md).

### Rough gravel
A gravel road built from LiDAR alone is too smooth to feel like gravel. If the user or a video says it is rough, a **pattern** is allowed: record "rough" as evidence and the single bumps as invented. This one was driven and accepted by the user on one site [game]; places and sizes are [eyeballed]:

| Part | Height | Length | Width | Spacing |
|---|---|---|---|---|
| Potholes, each wheel track on its own (.75 m from the middle), 70% holes | −.03 to −.065 m | 1-2.2 m | .7-1.1 m | 1.8-4.2 m |
| Small humps, the other 30% | +.02 to +.04 m | same | same | same |
| Long waves over the whole road | ±.02 to ±.045 m | 3-5.5 m | 2.6 m | 4.5-8 m |

Leave about 4 m without bumps at each joint to asphalt. Use a fixed random seed and one factor for all heights, so the user can ask for more or less. The mesh must be fine enough to hold a 1 m hole.

## Super Bowl
- Put background the car can never reach in the Super Bowl. It is always drawn; the same objects in Near alone disappear with distance.
- Keep it light: the two examples use about 1,000–1,400 triangles (measured). The reference project used about 12,000, and a lighter backdrop helped there: single cards, no walls that are never seen, objects joined by material ([performance.md](performance.md)).
- Trees between the near ones and the horizon: `rbr_scatter --far`, 4 triangles each, on top of the budget above. For loose trees; a dense wood is cheaper as strips. 400 of them were 1,600 triangles on the demo [measured; not seen in the game].
- A useful border: the edge of the ground mesh. Leave no visible gap between them.

## Collision of objects
Hard limits per shape: **30 vertices, 84 edges, 56 triangles**; at most 8192 different collision meshes per stage ([mesh types](https://richardburnsrally.github.io/blender-track-exporter/objects-mesh.html)). Equal static boxes share one mesh, but **every soft box counts** as one, and so does each collision mesh of a movable object [measured: an export with 27,456 soft boxes failed]. Use a separate simple shape, never a copy of the visible model.

- **Buildings, walls, fences:** boxes along the wall, each up to 5 m long. This is a precaution: the longest shapes in the two examples are 5.9 m and 6.9 m (measured), and a car once drove through a wall that had a 50 m box. That length was the cause is not proven.
- Box face on the visible face, thickness going into the building. For a thin fence, put the thickness on the side **away from the road**; a centred box sticks out invisibly.
- Bottom 0.5 m below ground, thickness at least 0.3 m (proposal: a fast car might skip a thinner one).
- **Trunks, lamps, posts:** one shared shape per kind, with a few thickness classes for trunks.
- **Trunks on a bank:** take the place from the tree's own origin. The cut of crossed pictures at bumper height is shifted on a slope, and the box ends up beside the trunk.
- **Rocks and lumps:** a convex ring prism up to 5 m across is enough; the visible mesh is not needed.
- **Low steps:** a ramp instead of boxes. Its lower edge must be under the ground across its **whole width**; extend it until it is, and keep boxes behind it lower than the ramp. A foot of constant length left a 9 cm lip where the ground falls away [measured]. With a movable object in front of the step, shorten the foot to a few cm, so that the lip equals the visible step.
- **Movable objects:** visible mesh plus separate collision mesh, scale 1.
- **Hedges and bushes** slow the car and let it through: thin trunks plus soft boxes. `rbr_collision_objects` adds them to the bushes of `rbr_scatter`; a hedge that is one mesh needs them by hand. See "Hedges and bushes" in [exporter.md](exporter.md), section 6. Earlier `BENDABLE_TREE` spheres on one site had centres 195–584 m from their instances, because they had no parent [measured in the `.trk`].
- Keep spectator collision behind the fence or tape: touching that shape ends the stage, even without touching the visible person.

`scripts/rbr_collision_objects.py` prepares the shapes and `scripts/rbr_check_walls.py` lists what it missed. Rocks and heaps get upright boxes around their outline at car height; model a separate low shape if the car must ride up on them. Faces under 45° count as drivable [guess]. Add your own shapes in `sources/route/collision_manual.csv` ([scripts.md](scripts.md)). How to check them is in [pitfalls.md](pitfalls.md).

## Budget
- Working target: about 600–800k triangles in total (proposal, from the two examples).
- Compute it from **unique road length**, not driven kilometres.
- A twisty compact stage shows much of itself at once: a reason to save.
- For comparison (one site, about 2.7 km of unique road): 376,000 exported triangles plus 12,000 in the Super Bowl. Median ground edges were 1.3 m within 6 m of the line, 1.6 m at 6–20 m, 3.4 m at 20–40 m, 8 m at 40–80 m and 14 m at 80–160 m. It is denser than the examples because the mesh follows road edges and kerbs.

## Before you hand it over
Run `rbr_mesh_stats.py` and `rbr_check_mesh.py`, compare with the tables, and give the user the numbers. Collision must have no holes and no duplicate vertices.
