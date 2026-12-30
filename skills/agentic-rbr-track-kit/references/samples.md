# Official samples and docs

The exporter project publishes two sample stages and a start clock. Study them to learn how a working stage is built. The kit does not include them.

## Files

Sizes read from the server on 2026-12-24.

| File | Size (bytes) | What it is |
|---|---|---|
| [bisanne-blender.7z](https://github.com/RichardBurnsRally/blender-track-exporter/raw/master/blender-assets/tracks/bisanne-blender.7z) | 24,975,198 | asphalt stage, output of an importer: good for measuring, not an exportable project |
| [east-west-blender.7z](https://github.com/RichardBurnsRally/blender-track-exporter/raw/master/blender-assets/tracks/east-west-blender.7z) | 25,859,169 | gravel stage, native project of the add-on: the better example of settings |
| [start-clock.blend](https://richardburnsrally.github.io/blender-track-exporter/assets/start-clock.blend) | 189,893 | the start clock object |

The old documentation of the add-on (`legacy/assets.md`) says that Bisanne was taken from a stage of the original game. Credit it, and check the licence before you reuse a part. Its spectators have 130 to 170 triangles and are 1.5 to 2 m high. Its brake wall is an old mesh with inner, outer and respawn groups [measured]; do not copy it, use a curve.

## Download

1. **Ask the user first.** Name the file, the source and the size. Check free disk space: the unpacked files are larger.
2. Give each archive its own new folder in `sources/samples/`.
3. Compare the size, then unpack.

```bash
mkdir -p sources/samples/east-west
curl -L --fail -o sources/samples/east-west/east-west-blender.7z \
  https://github.com/RichardBurnsRally/blender-track-exporter/raw/master/blender-assets/tracks/east-west-blender.7z
wc -c sources/samples/east-west/east-west-blender.7z
cd sources/samples/east-west && 7z x east-west-blender.7z
```

Without `7z`: `pip install py7zr` in the project's virtual environment, then `python -m py7zr x FILE.7z TARGET_FOLDER`.

Open samples with scripts disabled (`blender --disable-autoexec`), and do not save over them.

## What to study

| Question | Where to look |
|---|---|
| How dense is the mesh near the road and far away? | `blender -b FILE.blend -P scripts/rbr_mesh_stats.py`; compare with [mesh.md](mesh.md) |
| How are Near, Any, Far and Super Bowl divided? | material settings, one distance band at a time |
| How is a material built? | RBR Shader and RBR Texture nodes, fallback, second texture |
| How does collision look? | meshes with a collision type: size, length, number of vertices |
| How are bushes and spectators made? | Empties with soft collision: type, scale |
| Where are start, splits, finish and stop? | the driveline curve settings and Car Location |
| How much do plants move? | sway attributes on the vertices |

Take only the part you need: open the file headless, print numbers and close it. Do not load both samples into the user's scene.

## May I reuse them?

We found **no licence or terms** for the contents of the sample stages. The add-on's own licence (GPL-3.0-or-later) does not clearly cover them. So:
- measuring them and learning from them is what they are for
- do not copy their models, textures or people into the user's stage, unless the user finds terms that allow it
- the start clock is offered in the docs as an asset for stages: see [stage-assets](https://richardburnsrally.github.io/blender-track-exporter/stage-assets.html)
- stages by other authors are not samples: do not open them for parts without the author's permission

## Reading the docs

- [print.html](https://richardburnsrally.github.io/blender-track-exporter/print.html) is the whole book on one page (about 210 kB). Fetch it once, then search in it.
- The other pages have short names, for example `materials.html` or `objects-fences.html`. `exporter.md` links each one at the right topic.
- The online docs follow the newest version. Check the version against the installed add-on.
- If the docs and the add-on disagree, trust a small test export and write the result into `docs/LOG.md`.
- Older pages about the former add-on (marked legacy) explain some game limits, but their steps no longer apply.
