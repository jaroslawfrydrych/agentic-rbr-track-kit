# Clipping Planes: hiding what the driver cannot see

A Clipping Plane is an invisible wall. The game does not draw what lies behind it. It saves work only where something solid already hides the view.

Labels: **[game]** tried in the game, **[measured]** counted from exported files, **[renders]** simulated or rendered, **[docs]** exporter documentation, **[guess]** a conclusion or not tested. "The reference project" and "the comparison stage" are explained in [performance.md](performance.md).

## What it is

- The documentation says that they "occlude geometry behind them" and are usually large rectangular planes [docs].
- Set it on the material: RBR Shader Type **Clipping Plane**. Its only input is `Backface Cull (don't connect)`: on = one-sided, off = two-sided [docs].
- It has no texture, no collision, and the driver does not see it. It is not a barrier for the car.
- In the exported `.lbs` the planes are segment 4 [measured]: number of one-sided triangles (u32), 3 × u16 for each; number of two-sided triangles (u32), 3 × u16 for each; number of vertices (u32), 3 × f32 for each in the order x, height, y. Use this to check your export or to study an installed stage.

**Does it hide Far blocks too?** The documentation names no exception for Geom Block Far, Object Block or Super Bowl. None of them was checked in the game [guess]. The Super Bowl is "always drawn", but it is not known whether that also beats a plane. Test this before you hide a skyline or let it stay visible over a wall.

## How other stages use them [measured]

| | |
|---|---|
| Most original stages | 38-198 triangles, almost all vertical and two-sided |
| Size and place | 140-470 m high, usually 30-80 m from the driven line |
| Without any | five of the original stages checked, and both official samples |
| One-sided | only four stages; in the two examined, the front always faces the road |
| Comparison stage | 62 two-sided rectangles; they hide 2% of the triangles in view on average, 33% at most |

So the planes are common, but they are not what makes the comparison stage fast.

## What happened on the reference project

The user wanted to hide a grandstand and everything else behind a wood on the inside of a curve.

| Variant | Result |
|---|---|
| Plane 40 m beside the road, in front of the farther trees | hides 60% of the triangles and 45% of the plants there [renders]; 76 FPS [game]; the lost trees are visible |
| Plane directly behind the wood | 80 FPS [game], against 60-80 without it in an earlier session |
| Planes inside grandstands and buildings | hide 0-3% of the triangles [renders] |

Both were rejected: a visible loss, no real gain.

Simulated for planes behind the wood and inside the grandstands [renders]:
- 1.7-26% of the picture lost in the worst view. A bare wood is not solid: between the trunks you see farther trees, bushes and ground.
- 0-27% of the triangles hidden, but only 0-0.4 of 8.9 plant layers. **The expensive cards are the wood itself, in front of the plane.** Hiding what stands behind it saves cheap triangles.
- Height matters: raising a plane inside a grandstand by 4-9 m increased the loss from 2-4% to 11-26%, because it began to cut the view over the roof.

## When to use one

**Use it** where the thing in front is opaque from every point of the route: an embankment, a hill crest, a rock cutting, a closed row of buildings, a dense evergreen wall [guess]. Best case: a winding stage where a whole other section with its woods lies behind a hill.

**Do not use it**
- behind bare or thin trees, nets and open fences;
- in front of the plants to be saved, unless you accept that they disappear;
- on a flat, open or compact stage where the same place is seen from another section;
- to hide one building. Removing all buildings and fences gave nothing on the reference project [game].

If a wood is expensive, make the wood cheaper: [vegetation.md](vegetation.md).

## How to place and check one

1. Find what is really hidden first. Put the camera on the driven line every 20 m, at the driver's height, looking ahead and to both sides. Take the **worst** view, not the mean.
2. Put the plane **inside or just behind** the solid object, never in front of it. Keep its top and ends inside the outline of the object, seen from every camera. The 3D preview draws the planes (Layers, *Clipping walls*; click one with Notes open to read whether it is one-sided or two-sided), but it hides nothing behind them.
3. On a stage with several laps or parallel sections check **both** sides. A two-sided plane also hides the road from there. Choose one-sided when it must work in one direction only, and check which way the front faces.
4. Compare renders with and without the hidden objects, pixel by pixel. Blender does not clip by itself: remove the hidden objects for the second render.
5. Count what you gain: triangles **and** plant layers behind the plane. Below a few percent do not add it.
6. Check replay and trackside cameras, spectator places, the start area and places where a car can leave the road. A calculation from the driver's eye does not include them.
7. Test in the game with an unchanged package in the same session. Look for objects that appear suddenly at the edge of the plane.
