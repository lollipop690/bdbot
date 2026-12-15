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

- `agents/base.py` runs every task with `cwd=runtime/` and `setting_sources=["project"]`, so only this folder's `CLAUDE.md` and skills are loaded.
- The task text tells the agent which skill to use. Tools, model and schema come from `agents.json`.
- In Docker the folder is mounted read-only at `/app/runtime`, so you can edit skills and restart the container (`docker compose restart bdbot`) without a rebuild.

## Before first use

Replace every `[placeholder]` in `CLAUDE.md` (club name, what we do, your role, sign-off, portfolio descriptions). Until then, drafts will show placeholders, which is expected (FR-KB-04).

## Changing an output format

If you add or rename a field in `schemas/*.json`, also ask the coding agent to update the matching Python check and test fixture. Adding a new optional field needs no code change.
