# {{NAME}}: route table

One row per place where something changes: junction, surface, width, object, bump. The geometry lives in `sources/route/`; this table explains it.

| Distance m | Onboard time | Place | Surface | Width m | Kerbs, bumps, repairs | Objects left / right | Evidence | Certainty |
|---|---|---|---|---|---|---|---|---|

## Bumps
Only with evidence: a jolt at the same spot in several runs, a trace in LiDAR, a photo, or the user's word. Check first whether the LiDAR mesh already contains it.

| Distance m | Height, length m | Evidence | Certainty | In the mesh? |
|---|---|---|---|---|
