![agentic-rbr-track-kit](docs/images/banner.png)

# agentic-rbr-track-kit

A kit that lets your AI agent help you build your own **Richard Burns Rally** stage, from maps, LiDAR and onboard video to a stage you can drive. It works with any agent that reads files and runs commands.

**[Sample project](#sample-project-służewiec-warsaw) · [Install](#install) · [How it works](#how-it-works) · [Polska wersja](README.pl.md)**

**Based on the official [RBR Track Exporter documentation](https://richardburnsrally.github.io/blender-track-exporter/introduction.html).** The add-on and its documentation are the work of their authors. This kit is an independent project. It does not copy the documentation or the sample stages; it tells the agent where to get them.

## Sample project: Służewiec, Warsaw

The kit grew out of this stage: a 5.4 km tarmac loop around the Służewiec horse racing track, modelled on the 2021 Barbórka Rally. These are Blender renders of the scene, with an overcast sky added behind it.

| | |
|---|---|
| ![Tyre chicane on the avenue](docs/images/sluzewiec-chicane.jpg) | ![The old grandstand](docs/images/sluzewiec-old-stand.jpg) |
| Tyre chicane on the avenue | The old grandstand |
| ![Worn paving by the new grandstand](docs/images/sluzewiec-new-stand.jpg) | ![Gate marked with tyres and tape](docs/images/sluzewiec-gate.jpg) |
| Worn paving by the new grandstand | Gate marked with tyres and tape |
| ![Slabs, asphalt and grass meet](docs/images/sluzewiec-tyres.jpg) | ![Old road markings at an island](docs/images/sluzewiec-island.jpg) |
| Slabs, asphalt and grass meet | Old road markings at an island |
| ![The curve behind the first gate](docs/images/sluzewiec-benches.jpg) | ![The new grandstand as a spectator sees it](docs/images/sluzewiec-spectator.jpg) |
| The curve behind the first gate | The new grandstand as a spectator sees it |

The stage itself is not part of this repository. Map data: GUGiK (geoportal.gov.pl), © OpenStreetMap contributors. The tree textures in these renders come from the original game and are not included in the kit.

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
| Scripts | Data download, terrain, mesh, textures, scene, shadows, checks, export |
| Example objects | E46 Compact rally car, six other low-poly vehicles, rally boards, Frydrych Racing and MotoDesk banners: standing and hanging |
| Project documents | Markdown templates for the brief, route, sources, gaps, decisions, review and log |

![Example objects: rally car, fire engine and ambulance, boards, banners](docs/images/example-objects.jpg)

## How it works

The work goes from the general to the detailed, in small steps:

![The same view as bare mesh, with surfaces, and as the full scene](docs/images/sluzewiec-steps.jpg)

1. You describe the place, the route and what matters to you.
2. The agent collects materials and lists the gaps. You answer the questions.
3. It builds the mesh of roads and terrain first. Then come buildings, greenery, materials and the horizon, and the stage itself after that.
4. After every step you get screenshots. You say what is wrong while it is still easy to change, and the agent fixes it before it adds more detail.
5. At the end you bake shadows, export, drive the stage in RBR and report what is left.

Everything is recorded in `docs/`, so a new session or another agent can continue.

## Limits

- The rules were proven on one urban tarmac stage. Advice for gravel and snow follows the exporter documentation and is marked where it has not been tried.
- The scripts give a solid base. A few vehicles, rally boards and banners are included. Buildings, road signs and special objects of your place still need their own scripts or modelling.
- An export without errors is not proof. Only a drive in the game is.

## Licence and credits

- This kit is free software under the [GNU GPL, version 3 or later](LICENSE) (GPL-3.0-or-later).
- The Frydrych Racing and MotoDesk logos and other brand marks in `assets/objects/` belong to their owners. The GPL does not give you a right to the marks.
- The E46 rally car (`assets/objects/e46_compact.*`) is the kit author's own model and is covered by the GPL like the rest of the kit.
- RBR Track Exporter and its documentation: [richardburnsrally.github.io](https://richardburnsrally.github.io/blender-track-exporter/introduction.html).
- Not affiliated with the makers of Richard Burns Rally, the exporter or RallySimFans.
- Map data you download has its own licence. The agent records it in `docs/SOURCES.md`.
