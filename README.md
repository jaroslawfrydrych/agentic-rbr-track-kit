![agentic-rbr-track-kit](docs/images/banner.png)

# agentic-rbr-track-kit

A kit that lets your AI agent help you build your own **Richard Burns Rally** stage, from maps, LiDAR and onboard video to a stage you can drive. It works with any agent that reads files and runs commands.

**Sample projects: [Służewiec](#sample-project-służewiec-warsaw), [Boby](#sample-project-boby) · [Install](#install) · [How it works](#how-it-works) · [3D preview](#3d-preview-in-the-browser) · [Polska wersja](README.pl.md)**

**Based on the official [RBR Track Exporter documentation](https://richardburnsrally.github.io/blender-track-exporter/introduction.html).** The add-on and its documentation are the work of their authors. This kit is an independent project. It does not copy the documentation or the sample stages; it tells the agent where to get them.

## Sample project: Służewiec, Warsaw

The kit grew out of this stage: a 5.4 km tarmac loop around the Służewiec horse racing track, modelled on the 2021 Barbórka Rally. These are Blender renders of the scene, with an overcast sky added behind it.

| | | |
|---|---|---|
| ![Tyre chicane on the avenue, with tyre marks](docs/images/sluzewiec-chicane.jpg) | ![Mud on the road behind the old grandstand](docs/images/sluzewiec-old-stand.jpg) | ![The new grandstand, with tyre marks on the slabs](docs/images/sluzewiec-new-stand.jpg) |
| Tyre chicane on the avenue, with tyre marks | Mud on the road behind the old grandstand | The new grandstand, with tyre marks on the slabs |
| ![Benches by the hexagonal paving](docs/images/sluzewiec-benches.jpg) | ![Green gate and a sponsor banner on the fence](docs/images/sluzewiec-gate.jpg) | ![Slabs, asphalt and grass meet](docs/images/sluzewiec-tyres.jpg) |
| Benches by the hexagonal paving | Green gate and a sponsor banner on the fence | Slabs, asphalt and grass meet |
| ![The start, with boards and clock](docs/images/sluzewiec-start.jpg) | ![TV truck with camera operators on the roof](docs/images/sluzewiec-tv-truck.jpg) | ![Hexagonal concrete paving by the new grandstand](docs/images/sluzewiec-hex-paving.jpg) |
| The start, with boards and clock | TV truck with camera operators on the roof | Hexagonal concrete paving by the new grandstand |

The stage itself is not part of this repository. Map data: GUGiK (geoportal.gov.pl), © OpenStreetMap contributors. The tree textures in these renders come from the original game and are not included in the kit.

## Sample project: Boby

The second stage has a very different character: 9.2 km of narrow country road through fields, villages and a wooded gorge, modelled on the Boby stage of the 2026 Nadwiślański Rally. Most of it is worn asphalt, with a gravel section and a road of concrete slabs. It has been driven in the game and corrected after the drive.

| | |
|---|---|
| ![Warning plate, tyre stacks, then the bridge railing](docs/images/boby-bridge.jpg) | ![Yellow railing on a small bridge](docs/images/boby-railing.jpg) |
| Warning plate, tyre stacks, then the bridge railing | Yellow railing on a small bridge |
| ![Post against cutting, arrow board, tyre marks](docs/images/boby-corner.jpg) | ![Dirt carried onto the asphalt at a corner](docs/images/boby-stones.jpg) |
| Post against cutting, arrow board, tyre marks | Dirt carried onto the asphalt at a corner |
| ![The gravel section](docs/images/boby-gravel.jpg) | ![Between a bank and trees](docs/images/boby-trees.jpg) |
| The gravel section | Between a bank and trees |
| ![The start](docs/images/boby-start.jpg) | ![Finish boards on both sides, off the asphalt](docs/images/boby-finish.jpg) |
| The start | Finish boards on both sides, off the asphalt |

What it added to the kit: light and weather that work in the game, plants close to a narrow road, dirt on the asphalt, gravel bumps, posts against cutting, the order of objects at a bridge, and heavy movable signs and fences.

This stage is not part of the repository either. Same map data credits as above. Some plant and ground textures and the road sign pictures in these renders belong to others and are not included in the kit.

## Install

Tell your agent:

> Install https://github.com/jaroslawfrydrych/agentic-rbr-track-kit in this project and follow its INSTALL.md.

Or do it yourself:

```bash
npx skills add jaroslawfrydrych/agentic-rbr-track-kit
```

Then say: *"Set up this project with agentic-rbr-track-kit. I want to build a stage at …"*

No Node? Copy `skills/agentic-rbr-track-kit` into your project. [INSTALL.md](INSTALL.md) has the details.

## What you need

- Blender 5.3.x and RBR Track Exporter 1.0.0-rc.8
- Python 3.10 or newer
- Node.js 20 or newer with npm, only for the 3D preview
- Richard Burns Rally on Windows, only for the in-game test
- Materials for your place. The agent helps you find open data. Onboard videos and your own photos help most.

## What is inside

| Part | Content |
|---|---|
| Workflow | Phases from the first idea to the in-game test, with gates and checks |
| Rules | Mesh density, near/mid/far detail, kerbs, small bridges, textures, wear, plants, collisions, physics, shadows |
| Course | Start, finish, boards, movable objects, tyres, tyre marks, animated marshals, pacenotes, replay cameras |
| Environments | City, countryside, tarmac, gravel, snow |
| Data sources | National map services, orthophoto, LiDAR, buildings, licences |
| Grip | Rules and a script for the 16 x 16 grip maps: every part of a texture gets the grip of what it shows. A live HTML page shows the result |
| 3D preview | Your stage in the web browser: top view, free flight, a drive along the driveline, layers, collisions, notes for the agent. See [3D preview](#3d-preview-in-the-browser) |
| Scripts | Data download, terrain, mesh, textures, scene, shadows, checks, export, people, pacenotes, weather, packing and installing |
| Example objects | E46 Compact rally car, eight other low-poly vehicles, rally boards with time control clocks, Frydrych Racing and MotoDesk banners: standing and hanging, tyre stacks in several colours, posts against cutting, arrow boards, temporary fence with black sheets, cones, timing photocells, countdown boards, extinguisher, crowd barrier, toilet cabin, gate arm, park bench, bridge railing, marshal tent and more |
| Project documents | Markdown templates for the brief, route, sources, gaps, decisions, review and log |

![Example objects: rally car, fire engine and ambulance, boards, banners](docs/images/example-objects.jpg)

![Course objects: tyre stacks, post against cutting, arrow board, warning plates, cone, bale, railing, logs, pallets, temporary fence with black sheets](docs/images/example-course.jpg)

## How it works

The work goes from the general to the detailed, in small steps:

![The same view as bare mesh, with surfaces, and as the full scene](docs/images/sluzewiec-steps.jpg)

1. You describe the place, the route and what matters to you.
2. The agent collects materials and lists the gaps. You answer the questions.
3. It builds the mesh of roads and terrain first. Then come buildings, greenery, materials and the horizon, and the stage itself after that.
4. After every step you get screenshots. You say what is wrong while it is still easy to change, and the agent fixes it before it adds more detail.
5. At the end you bake shadows, export, drive the stage in RBR and report what is left.

Everything is recorded in `docs/` and `knowledge/`, so a new session or another agent can continue.

## 3D preview in the browser

A fast way to look at the stage, to say what is wrong, to paint grip, to edit pacenotes and to start builds, without opening Blender or the game. It runs only on your computer.

The sample project Służewiec in the preview.

| ![Top view with the driveline and metres](docs/images/preview-top.jpg) | ![Fly: hexagonal paving with kerbs](docs/images/preview-fly.jpg) |
|---|---|
| Top view with the driveline and metres | Fly: hexagonal paving with kerbs |
| ![Drive: patched tarmac beside a concrete yard](docs/images/preview-drive.jpg) | ![Layers: collisions over the surfaces](docs/images/preview-collisions.jpg) |
| Drive: patched tarmac beside a concrete yard | Layers: collisions over the surfaces |

![Surfaces: the grip of one texture, cell by cell](docs/images/preview-surfaces.jpg)

Surfaces: the grip of one texture, cell by cell. Yellow is coarse tarmac, red is gravel in the holes.

**What you need**

- Node.js 20 or newer with npm: [nodejs.org](https://nodejs.org). The first run downloads three.js and three fonts, so it needs the internet once.
- Blender 5.3.x with the RBR Track Exporter: the preview reads your scene through it, in the background.
- A project with `stage.json`. No scene (`model/stage.blend`) yet? Build it in the Build panel, or ask the agent for the demo stage.

**How to run it**

Tell your agent: *"Open the 3D preview."* Or run this in the project folder:

```bash
python3 .claude/skills/agentic-rbr-track-kit/scripts/rbr_preview.py --open
```

If your agent keeps its skills in `.agents/skills/`, use that folder in the command. On Windows write `python` instead of `python3`. The page is `http://localhost:5180`; `--port 5190` picks another port. Ctrl+C in the terminal stops it. If Blender is not found, set the variable `BLENDER` to the full path of the program.

The preview has been run on macOS only. Windows and Linux should work, but nobody has tried them yet.

**What you can do**

| Key | Action |
|---|---|
| 1, 2, 3, 4 | Top view, Fly, Drive along the driveline, Surfaces |
| Arrows | move and turn; with Shift five times faster |
| A, D, Q, E | sideways, lower, higher |
| − and + | speed, or zoom in the top view |
| Space | go or stop in Drive |
| C | look along the track; in the top view show the whole track |
| L | layers: collisions, brake wall, clipping walls, driveline, tapes, plants, replay cameras and more |
| U, O, B | notes, pacenotes, build |

- **Notes.** Open Notes, click a place and write what is wrong. The note goes to `notes/*.md` in your project with the coordinates and the metre of the stage. Paste a screenshot (Ctrl+V, ⌘V on macOS) or add an image file to show what you mean. Then tell the agent: *"Do the open notes."* It marks each one as done.
- **Fog.** After an export you can see the fog of its noon weathers.
- **Surfaces.** Pick a ground texture and paint its 16 x 16 grid: tarmac, gravel, dirt and so on, for every cell. The build uses it: run *Scene without terrain* and then an export.
- **Pacenotes.** See the calls on the track and in a list, change them, add new ones, and save. To see the calls of your codriver by name, copy the text files of their pack into the project once ([how](skills/agentic-rbr-track-kit/references/scripts.md#pacenotes-panel)). No pack comes with the kit.
- **Build.** Buttons that rebuild the scene, export the stage for the game, put only the new pacenotes into the last export, or pack a zip. You see every step and can stop it. The zip is for you to copy: the tool never writes to the game folder.
- **After a rebuild** a button appears that loads the new scene.

Looking, painting and writing never change your `.blend` or the export. Only a build that you start does. **A rebuild makes the scene from zero**, so changes made by hand in Blender are lost; keep them in the project's scripts. The panel asks before it does this.

What you save goes to `notes/`, `sources/route/grip_paint.json` and `pacenotes/`. The tool's own folder `tools/preview/` is replaced on every start.

The build steps are in `tools/build.json`. New projects get this file. In an older project ask the agent to add it, together with the project's own scripts. The brake wall is drawn standing on the ground so that you can see it; in the export it is flat.

## Limits

- The rules come from two stages: an urban tarmac loop and a country road with a short gravel section. Advice for snow and for full gravel stages follows the exporter documentation and is marked where it has not been tried.
- The scripts give a solid base. A few vehicles, rally boards, banners and course objects are included. Buildings, road signs and special objects of your place still need their own scripts or modelling.
- An export without errors is not proof. Only a drive in the game is.

## Licence and credits

- This kit is free software under the [GNU GPL, version 3 or later](LICENSE) (GPL-3.0-or-later).
- The Frydrych Racing and MotoDesk logos and other brand marks in `assets/objects/` belong to their owners. The GPL does not give you a right to the marks.
- The E46 rally car (`assets/objects/e46_compact.*`) is the kit author's own model and is covered by the GPL like the rest of the kit.
- RBR Track Exporter and its documentation: [richardburnsrally.github.io](https://richardburnsrally.github.io/blender-track-exporter/introduction.html).
- Not affiliated with the makers of Richard Burns Rally, the exporter or RallySimFans.
- Map data you download has its own licence. The agent records it in `docs/SOURCES.md`.
