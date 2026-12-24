# agentic-rbr-track-kit

A kit that lets your AI agent help you build your own **Richard Burns Rally** stage, from maps, LiDAR and onboard video to a stage you can drive. It works with any agent that reads files and runs commands.

[Polska wersja](README.pl.md)

**Based on the official [RBR Track Exporter documentation](https://richardburnsrally.github.io/blender-track-exporter/introduction.html).** The add-on and its documentation are the work of their authors. This kit is an independent project. It does not copy the documentation or the sample stages; it tells the agent where to get them.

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
| Rules | Mesh density, near/any/far split, kerbs, textures, wear, plants, collisions, physics, shadows |
| Environments | City, countryside, tarmac, gravel, snow |
| Data sources | National map services, orthophoto, LiDAR, buildings, licences |
| Scripts | Data download, terrain, mesh, textures, scene, shadows, checks, export |
| Project documents | Markdown templates for the brief, route, sources, gaps, decisions, review and log |

## How it works

The work goes from the general to the detailed, in small steps:

1. You describe the place, the route and what matters to you.
2. The agent collects materials and lists the gaps. You answer the questions.
3. It builds the mesh of roads and terrain first. Then come buildings, greenery, materials and the horizon, and the stage itself after that.
4. After every step you get screenshots. You say what is wrong while it is still easy to change, and the agent fixes it before it adds more detail.
5. At the end you bake shadows, export, drive the stage in RBR and report what is left.

Everything is recorded in `docs/`, so a new session or another agent can continue.

## Limits

- The rules were proven on one urban tarmac stage. Advice for gravel and snow follows the exporter documentation and is marked where it has not been tried.
- The scripts give a solid base. Buildings, signs and special objects of your place still need their own scripts or modelling.
- An export without errors is not proof. Only a drive in the game is.

## Licence and credits

- This kit is free software under the [GNU GPL, version 3 or later](LICENSE) (GPL-3.0-or-later).
- RBR Track Exporter and its documentation: [richardburnsrally.github.io](https://richardburnsrally.github.io/blender-track-exporter/introduction.html).
- Not affiliated with the makers of Richard Burns Rally, the exporter or RallySimFans.
- Map data you download has its own licence. The agent records it in `docs/SOURCES.md`.
