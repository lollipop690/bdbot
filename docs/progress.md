# BDBot build progress

The coding agent updates this file at the end of every session. Keane ticks `[You]` items in `BDBot_build_checklist.md`.

## Stages

| Stage | Status | Last updated | Open items |
|---|---|---|---|
| 0 Accounts and prerequisites | Waiting for Keane | 2026-12-16 | Entra app, NTU approval check and NTU acceptable-use rules on hold (Gmail first) |
| 1 Project skeleton | Done | 2026-12-16 | Repo is public by choice (private-repo item unticked); Gmail values are placeholders until Stage 4 |
| 2 Bot layer | Not started | | |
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

## Requirement coverage

| ID | Status | Code | Test | Note |
|---|---|---|---|---|
| TR-13 | Covered (reviewed) | Dockerfile, docker-compose.yml, bot/main.py | tests/test_log_setup.py | arm64 checked in Stage 11 |
| NFR-SEC-01 | Covered | config.py, log_setup.py, .gitignore, .dockerignore | tests/test_config.py, tests/test_log_setup.py | |
| TR-04 | Covered | config.py (MODEL_MAIN, MODEL_FAST) | tests/test_config.py | |
| FR-ACC-01 | Partly | config.py (ALLOWLIST_TELEGRAM_IDS) | tests/test_config.py | Handler check in Stage 2 |
| NFR-SEC-02 | Not covered | bot/allowlist.py (empty) | | Stage 2 |

## Questions for Keane

- Repo is public: old commit 27b5f79 still contains project.json (your name and a Windows path, no secrets). Keep it, or rewrite history and force-push?
- Approved deviations from the requirements: MAIL_PROVIDER switch with Gmail as test mailbox; optional model and timing settings; public repo. Requirement lines still to add.

## Session log

(Date — stage — what was done — what Keane needs to do next.)

- 2026-12-16 — Stage 1 — skeleton, config, logging, Docker; 22 tests pass; code review and requirements check done, fixes applied — Keane fills in .env and runs the [Review] check.
- 2026-12-16 — Stage 1 — Keane ran docker compose up; log shows "config loaded", no secrets — Stage 1 done; next is Stage 2.
