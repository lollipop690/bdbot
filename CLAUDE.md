# BDBot: project rules for Claude

BDBot is a personal Telegram bot for Keane (NTU, MLDA business development). It finds companies, researches them, matches them to club portfolios, writes a brief and an outreach email, sends it from Keane's NTU Outlook, tracks replies, drafts follow-ups and builds a pitch deck. It runs in Docker: WSL 2 on the laptop now, Raspberry Pi later.

## Source documents (read before coding)

- `docs/BDBot_v4_requirements.md`: business, functional, non-functional and technical requirements (BR, FR, NFR, TR IDs). This is the source of truth.
- `docs/BDBot_v4.1_MVP_workflow.md`: every screen, button and path in the bot.
- `docs/BDBot_build_checklist.md`: the build plan, stage by stage, with owners.
- `docs/progress.md`: what is done. Read it at the start of every session; update it at the end.
- `project.json`: chat context across sessions (decisions, Keane's preferences, open items, dated history). Read it at the start of every session, before anything else.

## project.json (update every turn)

At the end of every turn, if something significant changed (a file created, edited or deleted; a decision made or reversed; a preference stated; an open item resolved or added), update `project.json` in the same turn without being asked:

- Edit it with a short Python read-modify-write (`json.load`, change, `json.dump(..., indent=2)`), never by retyping it. Check with `python -m json.tool project.json`.
- Set `last_updated`, update the affected keys, remove entries that are no longer true, and add one line to `history` (`YYYY-MM-DD: what changed`). Condense the oldest history lines once there are more than about 40.
- Build status per checklist item goes in `docs/progress.md`, not here. Do not copy one into the other.
- Do not update it for questions answered without changes, or for reading files.
- End the reply with one short line saying what changed in it.

If code and requirements disagree, follow the requirements and tell Keane. If a requirement is unclear, ask; do not invent behaviour.

## How to work

- Build one checklist stage per session. Use the `build-stage` skill (`/build-stage <n>`).
- Do only `[Agent]` items. Do not do `[You]` items for Keane, but tick one in `docs/BDBot_build_checklist.md` once you have verified it is done on the machine (run a check, e.g. a version command or file check). Never tick a `[You]` item you cannot verify (accounts, sign-ins, approvals, phone tests): ask Keane to confirm, and tick it only after he says it is done. Stop at every `[Review]` item and tell Keane exactly what to check.
- Before starting a stage, confirm the `[You]` items it depends on are done (ask Keane).
- Write tests with the code. Run `pytest` before saying a step is done.
- Commit at the end of each checklist item: `stage <n>: <what>`. Never push without asking.
- Put the requirement ID in a comment where code implements it, e.g. `# FR-DUP-01`.

## Coding setup vs production setup

- `CLAUDE.md` and `.claude/` in the repo root are for writing code only.
- The bot's production agents have their own setup in `runtime/`: `CLAUDE.md`, `agents.json`, `schemas/` and `.claude/skills/`. Keane owns it (see `runtime/README.md`).
- You may read `runtime/` to write the code that loads it. Do not create, edit or rewrite anything there (blocked in settings). If something is missing or a schema does not fit the requirements, ask Keane.
- The bot must never load the root `CLAUDE.md` or `.claude/`.

## Hard rules

- Never read, print, edit or commit `.env`, `data/`, or the token cache. Use `.env.example` for variable names. Never log secret values.
- Never send a real email, and never run a paid Claude call, without asking Keane first. Tests use fakes and mocks only.
- Only the Telegram IDs in `ALLOWLIST_TELEGRAM_IDS` may use the bot. Check this before every handler (FR-ACC-01).
- No email is sent without Keane pressing Approve & Send.
- Contacts come only from public sources. Never scrape LinkedIn; only store links. Never guess email addresses (FR-CON-05, NFR-COMP-01).
- Stage outputs are versioned; never overwrite or delete. The only exception: when a project's company changes, its later unsent outputs (profile, ranking, brief, drafts, deck, contacts, To/CC) are deleted (FR-NAV-03). A portfolio change makes new versions and keeps the old ones. Sent emails, `send_log` and `usage_log` are never changed or deleted.
- Do not add features, services or dependencies that are not in the requirements without asking.

## Stack

Python 3.11+, python-telegram-bot v21+ (async, job-queue), Claude Agent SDK (`claude-agent-sdk`), MSAL + Microsoft Graph (`requests`), SQLite, ReportLab, python-pptx, pytest + pytest-asyncio, Docker Compose.

## Code layout

```
bot/            Telegram handlers, allowlist, keyboards (thin: no business logic)
auth/           /setup, /account, encrypted token cache
scheduler/      reply check (15 min), reminders (daily)
orchestrator/   stage rules and flow (all business logic lives here)
agents/         code that calls the production agents (one module per agent)
runtime/        production agent skills and prompts (Keane writes these; do not edit)
tools/          web, outlook (Graph), files (PDF, pptx), data (DB helpers)
storage/        SQLite schema, migrations, models, vector store (later)
tests/          mirrors the folders above
```

Handlers call orchestrator functions; orchestrator calls agents, tools and storage. Agents never touch Telegram or the database directly.

## Commands

```bash
python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt -r requirements-dev.txt   # pip asks first: new packages need Keane's OK
pytest -q
docker compose up -d --build   # always -d: a foreground run blocks the session
docker compose logs -f bdbot
```

## Skills in `.claude/skills/`

`build-stage`, `telegram-bot`, `agent-runner`, `outlook-graph`, `storage-sqlite`, `file-outputs`, `testing`, `requirements-check`, `session-journal`. Load the matching skill before working in that area.

When Keane says the session is ending ("end here for today", "end of session"), run `session-journal`: it writes a learning summary into `Session Summary Learning Journal/` and commits it.

## Subagents in `.claude/agents/`

- `code-reviewer`: run at the end of each stage, before the `[Review]` hand-off.
- `requirements-checker`: run at the end of each stage to confirm every requirement ID in the stage is covered.

## Style

Plain, short names and messages. Type hints on public functions. Bot messages to Keane use simple words and always say what to do next.
