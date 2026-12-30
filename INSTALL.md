# Install instructions for agents

You were asked to add `agentic-rbr-track-kit` to the user's project. Do these steps in the user's project folder, not in this repository.

## 1. Install the skill

With Node:

```bash
npx skills add jaroslawfrydrych/agentic-rbr-track-kit --yes
```

Add `-a <agent>` (for example `-a claude-code`, `-a codex`, `-a cursor`) if the tool cannot tell which agent is in use.

Without Node, or if that command fails, clone this repository to a temporary folder and copy the folder `skills/agentic-rbr-track-kit` to the place your agent reads skills from:

| Agent | Folder in the project |
|---|---|
| Claude Code | `.claude/skills/agentic-rbr-track-kit/` |
| Codex, Cursor, Gemini CLI, OpenCode and most others | `.agents/skills/agentic-rbr-track-kit/` |
| No skill support | `.agents/skills/agentic-rbr-track-kit/`; the next step adds a pointer to `AGENTS.md` |

Copy the whole folder. `SKILL.md` needs `references/`, `scripts/` and `assets/`.

## 2. Set up the project

Read the installed `SKILL.md` and do its section **First use in a project**. It creates the project folders, the documents, `stage.json`, a Python environment and a short block in `AGENTS.md`. Existing files are kept.

Ask the user before you install programs such as Blender or the add-on.

The 3D preview (`rbr_preview.py`) also needs Node.js 20 or newer with npm. It is optional: everything else works without it. Offer it to the user when the first scene exists.

## 3. Report

Tell the user in a few lines what was created, what is missing on this computer, and ask the first questions from phase 0 of `references/workflow.md`.

## Update

```bash
npx skills update agentic-rbr-track-kit
```

Or copy the folder again. Do not keep your own changes inside the skill folder: an update replaces it. Site-specific scripts belong in the project's `tools/`. The exception is `tools/preview/`: it is a copy made by `rbr_preview.py` and replaced on every start. In a project set up with an older kit, add `tools/preview/` to its `.gitignore`.
