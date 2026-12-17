# runtime/: production agent setup

This folder is what the bot's Claude agents load when they run. It is separate from the coding setup (`CLAUDE.md` and `.claude/` in the repo root), which is only for building the code.

| Path | What it holds | Who edits |
|---|---|---|
| `CLAUDE.md` | Shared context for every agent: club, portfolios, tone, rules | Keane |
| `agents.json` | Per task: skill, tools, model, output schema | Keane |
| `schemas/*.json` | JSON output format per task; the code checks results against these | Keane (tell the coding agent when a format changes) |
| `.claude/skills/<agent>/SKILL.md` | How each agent does its task | Keane |

Agents: `prospector`, `researcher`, `matcher`, `contact-finder`, `writer`, `deck-builder`.

## How the bot uses it

- `agents/base.py` runs every task in a fresh temporary copy of this folder's `CLAUDE.md`, `agents.json`, `.claude/` and `schemas/`, with `setting_sources=["project"]`, so only this setup is loaded, never the repo root's. Anything else you put here is not copied.
- The task text tells the agent which skill to use. Tools, model and schema come from `agents.json`.
- In Docker the folder is mounted read-only at `/app/runtime`. Changes to `CLAUDE.md`, skills and schemas apply from the next AI call; after changing `agents.json`, restart the container (`docker compose restart bdbot`). No rebuild is needed.
- The agents see only this folder. The email sign-off (`templates/email signoffs/`) and the slide template (`templates/slide template/`) are added by the bot's code, not the agents. `club_materials/` becomes searchable in Stage 9 (`search_club_knowledge`); until then, put club facts the agents need in `CLAUDE.md`.


## Changing an output format

If you add or rename a field in `schemas/*.json`, also ask the coding agent to update the matching Python check and test fixture. Adding a new optional field needs no code change.
