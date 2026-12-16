# BDBot build progress

The coding agent updates this file at the end of every session. Keane ticks `[You]` items in `BDBot_build_checklist.md`.

## Stages

| Stage | Status | Last updated | Open items |
|---|---|---|---|
| 0 Accounts and prerequisites | Waiting for Keane | 2026-12-16 | Entra app, NTU approval check and NTU acceptable-use rules on hold (Gmail first) |
| 1 Project skeleton | Done | 2026-12-16 | Repo is public by choice (private-repo item unticked); Gmail values are placeholders until Stage 4 |
| 2 Bot layer | Done | 2026-12-16 | Merged into main and pushed |
| 3 Storage | Done | 2026-12-16 | Review passed; merged into main (not pushed) |
| 4 Registration and Outlook | Not started | | |
| 5 Orchestrator and flow | Not started | | |
| 6 Agents (Claude) | Not started | | |
| 7 Files | Not started | | |
| 8 Sending, tracking and follow-ups | Not started | | |
| 9 Knowledge base | Not started | | |
| 10 End-to-end test | Not started | | |
| 11 Raspberry Pi | Not started | | |

Status values: Not started, In progress, Waiting for review, Waiting for Keane, Done.

## Agent items done

(One line per item: `stage n — item — commit`.)

- stage 1 — folder layout and empty files — b20b9c5
- stage 1 — .gitignore — e752335
- stage 1 — .env.example (MAIL_PROVIDER switch, optional settings) — babcc25
- stage 1 — requirements.txt, requirements-dev.txt, pyproject.toml, fixture folders — e4c3242
- stage 1 — config.py — 59dcc80
- stage 1 — logging to console and data/bdbot.log, secrets hidden — 5ac2a64
- stage 1 — Dockerfile and docker-compose.yml — 6e1877d
- stage 1 — review fixes — 5fd885d
- stage 2 — start the bot with long polling — fc07671
- stage 2 — allowlist check before every handler, with unit tests — 3be7234
- stage 2 — register the commands in Telegram — b12906b
- stage 2 — inline button helpers — a7f5733
- stage 2 — global error handler — 9262276
- stage 2 — /start shows New and Existing outreach project placeholders — ba7a6a9
- stage 2 — review fixes (private chats only, old buttons, message and button updates only) — 31cfbfb
- stage 3 — SQLite schema, migrations and stage names — e99722f
- stage 3 — versioned stage outputs, never overwritten — 68b9ee9
- stage 3 — helpers: create, get, list project, save and latest output, duplicate check — e8ce159
- stage 3 — send_log and usage_log insert-only — 4539814
- stage 3 — tests for create, version, duplicate check and list — e99722f..c962718 (with each item)
- stage 3 — New outreach project saves a named project; /status lists projects (for the [Review]) — 92f2775
- stage 3 — review fixes (stage CHECKs, projects never deleted, email version unique, name length, LinkedIn links) — c962718
- stage 3 — new company deletes later unsent outputs (FR-NAV-03, Keane's decision) — c31f046, 35576e3

## Requirement coverage

| ID | Status | Code | Test | Note |
|---|---|---|---|---|
| TR-13 | Covered (reviewed) | Dockerfile, docker-compose.yml, bot/main.py | tests/test_log_setup.py | arm64 checked in Stage 11 |
| NFR-SEC-01 | Covered | config.py, log_setup.py, .gitignore, .dockerignore | tests/test_config.py, tests/test_log_setup.py | |
| TR-04 | Covered | config.py (MODEL_MAIN, MODEL_FAST) | tests/test_config.py | |
| FR-ACC-01 | Covered (reviewed) | config.py, bot/allowlist.py, bot/errors.py | tests/test_config.py, tests/bot/test_allowlist.py, tests/bot/test_errors.py | Two-account phone test passed |
| NFR-SEC-02 | Covered (reviewed) | bot/allowlist.py, bot/main.py (group -1) | tests/bot/test_allowlist.py | Private chats only |
| TR-01 | Covered for long polling | bot/main.py | tests/bot/test_main.py | Webhooks come with the team rollout |
| TR-14 | Covered for registration | bot/main.py (COMMANDS, post_init) | tests/bot/test_commands.py | /setup, /account (Stage 4), /status, /update_status, /back, /cancel are placeholders |
| NFR-USE-02 | Covered | bot/errors.py | tests/bot/test_errors.py | Later stages must keep to it |
| FR-MENU-01 | Covered | bot/keyboards.py, bot/handlers/start.py | tests/bot/test_start.py, tests/bot/test_keyboards.py | Existing is still a placeholder (Stage 5); the Menu button comes later |
| TR-08 | Covered | storage/db.py, storage/migrations/001_init.sql, tools/data.py | tests/storage/test_db.py, tests/tools/ | Versioning enforced by a no-UPDATE trigger |
| FR-MENU-02 | Covered (reviewed) | tools/data.py, orchestrator/flow.py, bot/handlers/callbacks.py | tests/tools/test_projects.py, tests/bot/test_projects_flow.py | Stops after the name; "Find a company or have one?" is FR-MENU-03 (Stage 5) |
| FR-MENU-06 | Covered (reviewed) | bot/handlers/status.py, orchestrator/flow.py | tests/bot/test_projects_flow.py | |
| FR-EML-04 | Storage side covered | tools/data.py save_output | tests/tools/test_outputs.py | Refine button in Stage 5 |
| FR-DUP-01 | Storage side covered | tools/data.py company_key, find_duplicates | tests/tools/test_duplicates.py | Warning in Telegram in Stage 5 |
| FR-DUP-03 | Storage side covered | tools/data.py set_company, linked_projects; duplicate_link table | tests/tools/test_duplicates.py | Proceed anyway button in Stage 5 |
| FR-NAV-03 | Storage side covered | tools/data.py set_company, _delete_company_outputs | tests/tools/test_duplicates.py | Back flow in Stage 5; file deletion in Stage 7 |
| FR-ACC-03 | Storage side covered | send_log table (insert-only), tools/data.py log_send | tests/tools/test_logs.py | Called on send in Stage 8 |

## Questions for Keane


- Repo is public: old commit 27b5f79 still contains project.json (your name and a Windows path, no secrets). Keep it, or rewrite history and force-push?
- Approved deviations from the requirements: MAIL_PROVIDER switch with Gmail as test mailbox; optional model and timing settings; public repo; bot answers only in private chats; "/update status" alias; "mailbox" wording for /setup and /account (approved 2026-12-16). Requirement lines still to add.

## Notes for later stages

- Project owner kept (Keane, 2026-12-16): recorded from Telegram, ready for more users later. storage-sqlite skill now matches the schema.
- FR-NAV-03 (Keane, 2026-12-16): a new company is the only case where saved work is deleted. set_company already deletes later outputs, unsent drafts and contacts and clears To/CC. A portfolio change keeps old versions. Stage 7: also delete the project's brief and deck files on a company change. Rule updated in the requirements, workflow, checklist, CLAUDE.md and the storage-sqlite and file-outputs skills.
- Project names are capped at 100 characters (Keane approved 2026-12-16; not in the requirements yet).
- Stage 5: portfolios (1-4) and contact helpers are not written yet; validate the 1-4 rule and linkedin.com/in links (also checked in SQL) in the setters. Email drafts: decide whether versions live in the email table, stage_output (email_draft) or both.
- SQLite calls run on the event loop (fast at this size). Use asyncio.to_thread for heavy reads in the reply check (Stage 8).
- Old buttons: Stage 2 menu buttons work from any old /start message. When real flows arrive, reject a press if the project is no longer at that stage ("This step is closed.").
- Bot listens only to messages and button presses (allowed_updates); add types here if a later stage needs them.

## Session log

(Date — stage — what was done — what Keane needs to do next.)

- 2026-12-16 — Stage 1 — skeleton, config, logging, Docker; 22 tests pass; code review and requirements check done, fixes applied — Keane fills in .env and runs the [Review] check.
- 2026-12-16 — Stage 1 — Keane ran docker compose up; log shows "config loaded", no secrets — Stage 1 done; next is Stage 2.
- 2026-12-16 — Stage 2 — long polling, allowlist guard, 7 commands, keyboards, error handler, /start menu; 77 tests pass; code review and requirements check done, fixes applied — Keane runs the [You] test from two Telegram accounts.
- 2026-12-16 — Stage 2 — Keane's two-account test passed (start menu for him, "Access not allowed" for the second account) — Stage 2 done; next is Stage 3.
- 2026-12-16 — Stage 3 — schema and migrations, versioned outputs, project helpers, duplicate check, insert-only logs, New project → name → /status; 152 tests pass; code review and requirements check done, fixes applied — Keane runs the [Review] check.
- 2026-12-16 — Stage 3 — Keane's review passed (project created from Telegram, shown in /status); checklist ticked; stage-3 merged into main — next is Stage 4 (needs the Google Cloud setup for Gmail first).
