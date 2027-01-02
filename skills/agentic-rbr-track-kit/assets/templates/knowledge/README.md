# {{NAME}}: decisions and how the stage is now

Two kinds of files:

- `specs/<topic>.md` says how the stage **is now**: one file per topic (route, road surface, one building, trees, event set). It is never edited directly.
- `changes/<YYYY-MM-DD>-<slug>/` holds one decision: `change.md` (why and what) and `delta.md` (which rules of the specs it adds, changes or removes). Finished changes stay there as the history.

## Steps

1. New decision, from the user or proposed to the user: make a new folder in `changes/` with both files, `Status: proposed`. Look for a spec or an older change on the same topic first.
2. Ask the user about open points. Show renders or a plan where the decision is about looks or places.
3. The user accepts: `Status: accepted`. A decision the user stated plainly is accepted already.
4. Do the work. Then apply the delta to the specs, word for word, and set `Status: done`.
5. Dropped: `Status: rejected` and one line why. The specs stay as they were.

A later decision is always a new change. Do not rewrite an old one. A small decision needs only a few lines, but it still needs its delta. Measured facts, sources and open questions stay in `docs/`; link to them.

## change.md

```markdown
# <decision in one line>

Status: proposed | accepted | done | rejected
Date: YYYY-MM-DD
Who: user | kit default | proposed by the agent

## Why
## What
## Evidence
Pictures, measurements or the user's words, each labelled measured, eyeballed, unverified or user decision.
```

## delta.md

```markdown
# Delta: <slug>

## ADDED
- `trees.near-trunk` (specs/trees.md): Trees within 15 m of the line have a 3D trunk.

## MODIFIED
- `trees.far-card` (specs/trees.md): new full text of the rule.
  Before: old full text of the rule.

## REMOVED
- `trees.old-rule` (specs/trees.md): why it goes.
```

Leave out empty sections. An id is `<topic>.<short-name>` and never changes.

## specs/<topic>.md

```markdown
# <Topic>

- `trees.near-trunk`: Trees within 15 m of the line have a 3D trunk. [user decision, changes/YYYY-MM-DD-slug]
```
