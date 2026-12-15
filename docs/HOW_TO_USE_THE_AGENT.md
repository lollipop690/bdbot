# How to build BDBot with Claude Code

## What is in this folder

| Path | Purpose |
|---|---|
| `CLAUDE.md` | Project rules Claude Code reads at the start of every session |
| `.claude/settings.json` | Allowed commands; blocks reading `.env` and `data/`; asks before `git push` and paid test calls |
| `.claude/skills/` | 8 skills: build-stage, telegram-bot, agent-runner, outlook-graph, storage-sqlite, file-outputs, testing, requirements-check |
| `.claude/agents/` | 2 review subagents: code-reviewer, requirements-checker |
| `runtime/` | Production agent setup for the bot (shared context, agents.json, schemas, 6 skills). You own it; the coding agent can read but not edit it. See `runtime/README.md` |
| `.dockerignore` | Keeps the coding setup, docs, tests and secrets out of the bot image |
| `docs/` | Requirements, workflow, build checklist, progress log, this guide |
| `project.json` | Chat context across sessions: decisions, preferences, open items, dated history. Claude reads it at the start of each session and updates it when something changes. Local only: in `.gitignore` |

## One-time setup (in WSL Ubuntu)

1. Copy the contents of `bdbot-setup/` into the root of `~/bdbot` (the `.claude` folder is hidden in File Explorer; turn on "Hidden items" to check it copied).
2. Install Claude Code: `curl -fsSL https://claude.ai/install.sh | bash` (or see https://code.claude.com/docs).
3. `cd ~/bdbot && claude`, sign in.
4. Run `/skills` and `/agents` to check the 8 skills and 2 agents are listed.
5. Commit: `git add CLAUDE.md .claude docs runtime .dockerignore && git commit -m "Add coding and runtime setup"`.

## Each stage

1. Finish the `[You]` items the stage needs (see the checklist).
2. Start a new session: `claude`, then `/build-stage <n>`.
3. The agent builds the `[Agent]` items, runs tests, runs both review subagents, updates `docs/progress.md`, and stops at `[Review]`.
4. Do the review steps it lists. Tell it what to fix, or say "stage <n> approved".
5. Push when you are happy: `git push` (the agent will ask first if it does it).
6. Use `/clear` or a new session before the next stage.

## Things the agent will ask you before doing

- Any real Claude call (`scripts/try_agent.py`): costs money.
- Any real email.
- `git push`.
- `pip install` (new packages).

## If something goes wrong

- Ask: "Run the requirements-checker for stage <n>" or "Run the code-reviewer".
- To undo the last stage commit: `git log --oneline`, then `git revert <commit>`.
