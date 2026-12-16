# BDBot build progress

The coding agent updates this file at the end of every session. Keane ticks `[You]` items in `BDBot_build_checklist.md`.

## Stages

| Stage | Status | Last updated | Open items |
|---|---|---|---|
| 0 Accounts and prerequisites | Waiting for Keane | 2026-12-16 | Entra app, NTU approval check and NTU acceptable-use rules on hold (Gmail first) |
| 1 Project skeleton | Done | 2026-12-16 | Repo is public by choice (private-repo item unticked); Gmail values are placeholders until Stage 4 |
| 2 Bot layer | Done | 2026-12-16 | Built on branch stage-2 (not merged or pushed yet) |
| 3 Storage | Not started | | |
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
| FR-MENU-01 | Covered | bot/keyboards.py, bot/handlers/start.py | tests/bot/test_start.py, tests/bot/test_keyboards.py | Buttons are placeholders; the Menu button comes later |

## Questions for Keane

- Stage 2 extras, beyond the requirements: the bot only answers in private chats (silent in groups, even for you); "/update status" with a space works like /update_status; /setup and /account descriptions say "mailbox" (Gmail first). OK to keep?

- Repo is public: old commit 27b5f79 still contains project.json (your name and a Windows path, no secrets). Keep it, or rewrite history and force-push?
- Approved deviations from the requirements: MAIL_PROVIDER switch with Gmail as test mailbox; optional model and timing settings; public repo. Requirement lines still to add.

## Notes for later stages

- Old buttons: Stage 2 menu buttons work from any old /start message. When real flows arrive, reject a press if the project is no longer at that stage ("This step is closed.").
- Bot listens only to messages and button presses (allowed_updates); add types here if a later stage needs them.

## Session log

(Date — stage — what was done — what Keane needs to do next.)

- 2026-12-16 — Stage 1 — skeleton, config, logging, Docker; 22 tests pass; code review and requirements check done, fixes applied — Keane fills in .env and runs the [Review] check.
- 2026-12-16 — Stage 1 — Keane ran docker compose up; log shows "config loaded", no secrets — Stage 1 done; next is Stage 2.
- 2026-12-16 — Stage 2 — long polling, allowlist guard, 7 commands, keyboards, error handler, /start menu; 77 tests pass; code review and requirements check done, fixes applied — Keane runs the [You] test from two Telegram accounts.
- 2026-12-16 — Stage 2 — Keane's two-account test passed (start menu for him, "Access not allowed" for the second account) — Stage 2 done; next is Stage 3.
