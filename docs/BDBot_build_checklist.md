# BDBot v4.1 build checklist

15 Dec 2026 · Follows BDBot_v4_requirements.md (v4.1) and BDBot_v4.1_MVP_workflow.md.

You build and test everything on your laptop first, with Docker Engine inside WSL 2 (no Docker Desktop). The Raspberry Pi is only needed in the last stage, so you can start now without it. Tick each box as you go. Each stage ends with a "Done when" check and the requirements it covers.

## Who owns what

- **[You]**: needs your accounts, secrets, sign-ins, hardware, school approvals, club decisions, or a test on your own phone. The agent cannot do these.
- **[Agent]**: code, config and tests in the repository. The agent works in `~/bdbot` in WSL.
- **[Review]**: the agent builds it; you check the result before the next stage starts.

Rules for the agent:

- Give the agent this checklist, BDBot_v4_requirements.md and BDBot_v4.1_MVP_workflow.md.
- Never give it secret values. It writes `.env.example` only; you fill in `.env`.
- One stage per session. The agent stops at each [Review] item and waits for you.
- The agent never sends a real email or runs a paid Claude call without asking you first.


## Folder layout

Create this in Stage 1. Each folder matches one layer of the architecture.

```
bdbot/
├── bot/                      # Telegram layer
│   ├── main.py               # starts the bot, registers handlers and commands
│   ├── allowlist.py          # owner-only check on every update
│   ├── keyboards.py          # inline button builders
│   └── handlers/             # start.py, status.py, update_status.py, back.py, cancel.py, callbacks.py
├── auth/                     # Registration
│   ├── setup.py              # /setup: MSAL device code flow in Telegram
│   ├── account.py            # /account: Reconnect, Disconnect
│   └── token_store.py        # encrypted MSAL token cache
├── scheduler/                # Background jobs
│   ├── reply_check.py        # every 15 minutes
│   └── reminders.py          # daily: 7 days, max 2
├── orchestrator/
│   ├── stages.py             # stage enum and allowed moves
│   └── flow.py               # calls one subagent per step, saves outputs, Back/Cancel/Reopen
├── agents/                   # code that calls the production agents (Claude Agent SDK)
│   ├── base.py               # shared runner, loads runtime/ only
│   ├── prospector.py         # stage 1
│   ├── researcher.py         # stage 2
│   ├── matcher.py            # stage 3
│   ├── contact_finder.py     # stage 5
│   ├── writer.py             # brief, emails, follow-ups
│   └── deck_builder.py       # stage 6
├── tools/
│   ├── web.py                # WebSearch / WebFetch settings
│   ├── outlook.py            # send_email, check_replies, get_thread (Microsoft Graph)
│   ├── files.py              # brief PDF, deck .pptx
│   └── data.py               # project DB access, search_club_knowledge
├── storage/
│   ├── db.py                 # SQLite connection, applies migrations
│   ├── migrations/           # 001_init.sql, 002_...sql
│   ├── models.py             # project, stage_output, contact, email, send_log, usage_log
│   └── vector.py             # Chroma or LanceDB (later)
├── data/                     # created at run time, never in git
│   ├── bdbot.db
│   ├── briefs/<project>/
│   └── decks/<project>/
├── club_materials/           # knowledge base files (added later)
├── templates/
│   └── slide template/MLDA_deck_template.pptx
├── scripts/
│   └── try_agent.py          # real Claude call for one agent (asks first)
├── tests/
│   └── fixtures/             # agents/*.json, graph/*.json
├── runtime/                  # production agent setup (you own; separate from .claude/)
│   ├── CLAUDE.md             # shared club context, portfolios, tone, rules
│   ├── agents.json           # per task: skill, tools, model, schema
│   ├── schemas/              # JSON output format per task
│   └── .claude/skills/       # prospector, researcher, matcher, contact-finder, writer, deck-builder
├── docs/                     # requirements, workflow, this checklist, progress.md
├── .claude/                  # Claude Code skills, review agents, settings
├── CLAUDE.md                 # rules for the coding agent
├── config.py                 # reads .env
├── requirements.txt
├── requirements-dev.txt      # pytest, pytest-asyncio, responses, freezegun, pypdf, ruff
├── Dockerfile
├── docker-compose.yml
├── .env.example              # names of all secrets, no values
├── .env                      # real secrets, never in git
├── .gitignore
├── .dockerignore             # keeps coding setup, docs, tests, secrets out of the image
└── README.md
```

## Stage 0: Accounts and prerequisites (laptop)

- [x] [You] Install WSL 2 with Ubuntu: `wsl --install -d Ubuntu` in PowerShell (admin), then restart.
- [x] [You] In Ubuntu, turn on systemd: add `[boot]` and `systemd=true` to `/etc/wsl.conf`, then run `wsl --shutdown` in PowerShell and reopen Ubuntu.
- [x] [You] Install Docker Engine and the Compose plugin in Ubuntu from Docker's apt repository (not the `docker.io` package); run `sudo usermod -aG docker $USER`, then reopen Ubuntu.
- [x] [You] Run `sudo systemctl enable --now docker` and check with `docker run hello-world`.
- [x] [You] Install Python 3.11 or later, `python3-venv` and Git in Ubuntu.
- [x] [You] Install VS Code on Windows with the WSL extension, and install your build agent (for example Claude Code) in Ubuntu.
- [x] [You] Keep the project in the Ubuntu file system (`~/bdbot`), not under `/mnt/c`, because file access and Docker volumes are much slower there.
- [x] [You] Create the bot with @BotFather in Telegram; save the bot token.
- [x] [You] Get your own Telegram user ID (for example from @userinfobot); this is the only allowlist entry.
- [x] [You] Create an Anthropic API key in the Claude Console and add credit.
- [ ] [You] (Optional, Stage 12) Register an app in Microsoft Entra ID with your NTU account: public client, device code flow on, delegated permissions Mail.Send, Mail.Read, offline_access. Save the client ID and tenant ID.
- [ ] [You] (Optional, Stage 12) Check whether NTU lets you approve the app yourself. If it shows "admin approval required", ask NTU IT now, because this can take time (FR-ACC-07).
- [ ] [You] Read NTU IT's acceptable-use rules for sending email from your student account (NFR-COMP-02).

**Done when:** you have the bot token, your Telegram ID and the Anthropic key. (The Entra app is optional; see Stage 12.)

## Stage 1: Project skeleton

- [ ] [You] Create a private Git repository named `bdbot` and clone it to `~/bdbot` in Ubuntu.
- [x] [You] Copy the setup (`CLAUDE.md`, `.claude/`, `runtime/`, `docs/`, `.dockerignore`) into `~/bdbot`, install Claude Code, and commit (see `docs/HOW_TO_USE_THE_AGENT.md`).
- [x] [Agent] Create every folder and empty file in the layout above.
- [x] [Agent] Add `.gitignore` with `.env`, `data/`, `__pycache__/`, `*.pyc`, token cache files.
- [x] [Agent] Write `.env.example` with: `TELEGRAM_BOT_TOKEN`, `ANTHROPIC_API_KEY`, `MS_CLIENT_ID`, `MS_TENANT_ID`, `TOKEN_ENCRYPTION_KEY`, `ALLOWLIST_TELEGRAM_IDS`.
- [x] [You] Copy `.env.example` to `.env` and fill in the real values. Create `TOKEN_ENCRYPTION_KEY` with `python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
- [x] [Agent] Write `config.py` to load `.env` (python-dotenv) and stop with a clear error if a value is missing.
- [x] [Agent] Add `requirements.txt`: `python-telegram-bot[job-queue]`, `claude-agent-sdk`, `msal`, `requests`, `python-dotenv`, `cryptography`, `reportlab`, `python-pptx`, `jsonschema`.
- [x] [Agent] Add `requirements-dev.txt` (`pytest`, `pytest-asyncio`, `responses`, `freezegun`, `pypdf`, `ruff`), pytest settings in `pyproject.toml`, and empty `tests/fixtures/agents/` and `tests/fixtures/graph/` folders.
- [x] [Agent] Write a `Dockerfile` (Python slim base) and `docker-compose.yml` with one `bdbot` service, `restart: unless-stopped`, `env_file: .env`, and volumes for `data/`, `club_materials/` and `runtime/` (read-only, mounted at `/app/runtime`).
- [x] [Agent] Set up logging to the console and `data/bdbot.log`; never log secret values.
- [x] [Review] Run `docker compose up` and check the log.

**Done when:** `docker compose up` starts the container and the log says "config loaded" (TR-13).

## Stage 2: Bot layer

- [x] [Agent] Start the bot with long polling in `bot/main.py`.
- [x] [Agent] Add the allowlist check in front of every handler; anyone else gets "access not allowed" and nothing runs (FR-ACC-01, NFR-SEC-02).
- [x] [Agent] Register the commands in Telegram: `/setup`, `/account`, `/start`, `/status`, `/update_status`, `/back`, `/cancel` (TR-14).
- [x] [Agent] Build the inline button helpers in `keyboards.py`.
- [x] [Agent] Add a global error handler that tells you what went wrong and what to do next (NFR-USE-02).
- [x] [Agent] Make `/start` show New outreach project and Existing outreach project (placeholders for now).
- [x] [Agent] Write unit tests for the allowlist check.
- [x] [You] Test `/start` from your account and from a second Telegram account.

**Done when:** your account gets the start menu, and a second Telegram account gets "access not allowed".

## Stage 3: Storage

- [x] [Agent] Create the SQLite schema in `storage/db.py`: `outreach_project`, `stage_output`, `contact`, `email`, `send_log`, `usage_log`.
- [x] [Agent] Store every stage output as a new version; never overwrite, except that a new company deletes later unsent outputs (FR-EML-04, FR-NAV-03, data rules).
- [x] [Agent] Write helper functions in `tools/data.py`: create project, get project, list projects, save output, latest output, duplicate check by company name.
- [x] [Agent] Make `send_log` and `usage_log` insert-only.
- [x] [Agent] Write tests for create, version, duplicate check and list.
- [x] [Review] Run the tests; create a project from Telegram and see it in `/status`.

**Done when:** the tests pass and `/start → New outreach project` saves a project you can see in `/status` (FR-MENU-02, FR-MENU-06).

## Stage 4: Registration and Gmail

The bot uses your personal Gmail through SMTP and IMAP with an app password. NTU Outlook is optional (Stage 12).

- [x] [You] Turn on 2-Step Verification in your Google account.
- [x] [You] Create an app password named `BDBot` at myaccount.google.com/apppasswords.
- [x] [You] Put `GMAIL_ADDRESS` and `GMAIL_APP_PASSWORD` in `.env`. While testing, also put your test addresses in `GMAIL_TEST_RECIPIENTS`; leave it empty to send to anyone.
- [x] [Agent] Add `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD` and `GMAIL_TEST_RECIPIENTS` to `config.py` and `.env.example` in place of the Gmail client ID and secret (NFR-SEC-05).
- [x] [Agent] Write the mail layer in `tools/mail.py` with the backend picked by `MAIL_PROVIDER` (TR-18).
- [x] [Agent] Write `tools/gmail.py`: `send_email` (returns the thread ID; follow-ups in a chosen thread), `get_thread`, `check_replies` (same-thread replies and separate emails from the company's domain). Use a fake mail server in tests (FR-GML-06, FR-GML-07, TR-17).
- [x] [Agent] Add migration `002`: the `project_thread` table, with helpers to add, list, link and unlink threads and to find the thread of the latest reply (FR-GML-07, FR-GML-08).
- [x] [Agent] Write `/setup`: check the login and reply "Gmail connected: <address>", or explain the fix (FR-GML-01, FR-GML-02).
- [x] [Agent] Write `/account` with Reconnect and Disconnect (FR-GML-03).
- [x] [Agent] Refuse To or CC addresses outside `GMAIL_TEST_RECIPIENTS` while it is set (FR-GML-05).
- [x] [Agent] Handle a rejected login: message you with Reconnect; pause sending and reply checks; keep drafts (FR-GML-04, NFR-INT-01).
- [x] [Agent] Write `scripts/try_mail.py`: send one test email (asks first), then print the replies in its thread and any separate emails from the same domain or address.
- [x] [You] Run `/setup` in Telegram and check it says "Gmail connected".
- [x] [You] Run `scripts/try_mail.py`; reply to the email, and send a fresh email from another test address at the same domain (or the same address). Run it again and check the reply shows as "same thread" and the fresh email as "separate email".

**Done when:** `/setup` connects your Gmail from Telegram, a test email reaches your inbox, and the reply and the separate email are both read back with the right labels.

## Stage 5: Orchestrator and flow (sample outputs)

Build the full flow first with fixed sample outputs, like the MVP, so you can test the buttons without spending tokens.

- [x] [Agent] Define the stages and allowed moves in `orchestrator/stages.py`: draft, s1 to s6, deck ready, cancelled.
- [x] [Agent] Wire each stage's buttons (Continue, Approve, Edit, Understand, Refine, Approve & Send, Now/Later).
- [x] [Agent] Add the duplicate check on Select and on typed company names, with Proceed anyway / Choose another (FR-DUP-01 to 03).
- [x] [Agent] Add Search again with no round limit, leaving out companies already shown (FR-FIND-03 to 05).
- [x] [Agent] Add Back to stages 1-4 until the email is sent, reusing saved outputs; delete later outputs when the company changes, make new versions when portfolios change (FR-NAV-01 to 03).
- [x] [Agent] Add Cancel at every stage and Reopen at the saved stage (FR-NAV-04, 05).
- [x] [Agent] Add Existing outreach project: Resume, Reopen, Send follow-up (FR-MENU-04, 05).
- [x] [Agent] Add `/update_status` as the only way to set meeting set, meeting done, partnered, declined (FR-STS-01 to 03).
- [x] [Agent] Add Documents on an opened project: everything saved, latest version first, older versions on request, read-only (FR-MENU-07).
- [x] [Agent] Write tests for the stage moves.
- [x] [Review] Click through every path in BDBot_v4.1_MVP_workflow.md in Telegram and list anything that differs.

**Done when:** you can click from `/start` to stage 6 and back with sample outputs, and every button in BDBot_v4.1_MVP_workflow.md works.

## Stage 6: Agents (Claude)

Replace the sample outputs one agent at a time. The production agent skills in `runtime/` are written by you, separately from the coding setup. The coding agent writes only the code that runs them, checks their output, saves it and logs tokens.

- [x] [You] Fill the `[placeholder]` club details in `runtime/CLAUDE.md` and review the six skills, `agents.json` and `schemas/` in `runtime/`.
- [x] [Agent] Write `agents/base.py`: shared runner that reads `runtime/agents.json`, loads only `runtime/`, checks output against `runtime/schemas/`, logs usage, and can be faked in tests.

- [x] [Agent] Prospector: 5-10 companies with reasons, using WebSearch (FR-FIND-01, TR-05).
- [x] [Agent] Researcher: company profile with six fields and a source note (FR-RES-01, 02).
- [x] [Agent] Matcher: score the 4 portfolios, pre-select the top one, allow several, warn below 50%, answer "Why not X?" (FR-MAT-01 to 06).
- [x] [Agent] Writer: one-page brief (FR-BRF-01) and the outreach email, leading with the top portfolio (FR-EML-01, 02, 04).
- [x] [Agent] Contact Finder: publicly listed people with source and LinkedIn links; redirectable search; never guess emails (FR-CON-03 to 06).
- [x] [Agent] Deck Builder: deck outline, agenda and talking points; edit only named slides (FR-PIT-01, 02).
- [x] [Agent] Log model, tokens and duration for every call in `usage_log` (NFR-COST-01, NFR-MAINT-01).
- [x] [Agent] On an AI error, show it and keep the project at its stage (NFR-INT-02).
- [x] [Agent] Send emails as HTML with a plain-text copy; the code adds the sign-off from `templates/email signoffs/` (FR-GML-09). Before this, change the sign-off block in `runtime/CLAUDE.md` so the Writer stops at "Best regards," ([You]).
- [x] [Agent] Model provider set in config; only `agents/` changes on a swap (NFR-MAINT-02).
- [x] [Agent] Add contact button: name, role, email, LinkedIn; set as To or CC (FR-CON-05).
- [x] [Review] Read each agent's output for one real company and update its skill in `runtime/`.

**Done when:** a real project runs from stage 1 to stage 6 with Claude outputs.

## Stage 7: Files

- [ ] [Agent] Build the brief PDF with ReportLab; save it in `data/briefs/<project>/` and send it in Telegram (FR-BRF-02, TR-15).
- [x] [You] Add your club deck template to `templates/slide template/MLDA_deck_template.pptx`.
- [ ] [Agent] Build the deck with python-pptx from the template; save it in `data/decks/<project>/` and send it in Telegram (FR-PIT-03).
- [ ] [Agent] Build the meeting notes PDF (agenda, talking points, what each slide covers) with ReportLab; save it in `data/decks/<project>/`; Meeting notes PDF button at stage 6 and under Documents (FR-PIT-06).
- [ ] [Agent] Add the brief PDF, deck .pptx and meeting notes PDF to Documents (FR-MENU-07).
- [ ] [Review] Open the PDF and the deck on your phone and laptop.

**Done when:** both files arrive in Telegram and are saved under `data/`.

## Stage 8: Sending, tracking and follow-ups

- [ ] [Agent] Add the recipients step: Change To, Add CC, Clear CC, Find contacts, Continue; check email format (FR-CON-01, 02).
- [ ] [Agent] Block Approve & Send until Outlook is connected; keep the draft (FR-ACC-04).
- [ ] [Agent] Send through Outlook, save the conversation ID, write `send_log`, then ask Draft slides now? (FR-EML-06, 07, FR-ACC-03).
- [ ] [Agent] Show sending-limit errors and keep the email unsent (NFR-INT-03).
- [ ] [Agent] Scheduler: check each conversation every 15 minutes; message you on every reply, cancelled projects included (FR-TRK-01 to 05).
- [ ] [Agent] Scheduler: daily reminder draft after 7 days with no reply, max 2 (FR-FUP-01, 02).
- [ ] [Agent] Send follow-up menu: Reminder, Thank you, Answer a query; Re-draft or back to menu after discard (FR-FUP-03 to 06).
- [ ] [Agent] Write tests with mocked Graph replies and a shorter test interval.
- [ ] [You] Send a real email to a second address you own, reply from it, and check the Telegram message.

- [ ] [Agent] Show each reply labelled "In the same thread" or "Separate email (new thread)" with a Not related button; send answers and thank-yous in the thread of the latest reply and reminders in the thread of the club's last email (FR-GML-07, FR-GML-08).

**Done when:** you send a real email to a test address, reply from that address, and get the reply message in Telegram within 15 minutes.

## Stage 9: Knowledge base (when materials are ready)

- [ ] [You] Put club files in `club_materials/` (portfolio descriptions first).
- [ ] [You] Choose embeddings (Voyage AI or local). If Voyage, create the key and add it to `.env`.
- [ ] [Agent] Set up Chroma or LanceDB in `storage/vector.py`.
- [ ] [Agent] Write a re-index script and `search_club_knowledge(query, portfolio?)`.
- [ ] [Agent] Load portfolio descriptions from the knowledge base; keep [placeholders] when it is empty (FR-KB-01 to 04).
- [ ] [Agent] Record the source file for each club fact in drafts (FR-KB-02).
- [ ] [Review] Check that drafts use correct club facts.

**Done when:** drafts quote club facts with their source file, and the bot still works with an empty folder.

## Stage 10: End-to-end test on the laptop

- [ ] [Agent] Write a test script for the three runs below and the acceptance criteria it can check automatically.
- [ ] [You] Run case 1: find a new company, search again, pick portfolios, send, get a reply, answer it, `/update_status` → meeting done, thank-you email.
- [ ] [You] Run case 2: a company already in a project (duplicate warning), Back from stage 5 to stage 3, Cancel, Reopen.
- [ ] [You] Run the failure cases: stranger message, Outlook not connected, sign-in expired, AI error.
- [ ] [You] Tick each acceptance criterion in BDBot_v4_requirements.md that you tested.
- [ ] [Agent] Write a backup and restore script for `data/`.
- [ ] [You] Back up `data/` once and restore it to check the backup works.
- [ ] Note: the bot stops when the laptop sleeps or WSL shuts down. This is expected for testing; restart with `docker compose up -d`.

**Done when:** all three runs pass with no manual database fixes.

## Stage 11: Move to the Raspberry Pi (when you have it)

- [ ] [You] Get a Raspberry Pi 4 or 5 (4 GB RAM or more), a power supply, a USB SSD and a case with cooling.
- [ ] [You] Install 64-bit Raspberry Pi OS; enable SSH; update the system.
- [ ] [You] Mount the USB SSD and plan to keep `data/` and `club_materials/` on it (NFR-DATA-01).
- [ ] [You] Install Docker and Docker Compose.
- [ ] [Agent] Check that the Claude Agent SDK runs on arm64. If it does not, switch the agents to the Anthropic Python SDK (TR-16).
- [ ] [Agent] Write the Pi setup steps in `README.md` and a daily backup cron job for `data/` (NFR-AVAIL-02).
- [ ] [You] Clone the repository, copy `.env` securely (not through git), and copy `data/` from WSL (for example `scp -r ~/bdbot/data pi@<pi-address>:~/bdbot/`).
- [ ] [You] Run `docker compose up -d`; reboot the Pi and check `restart: unless-stopped` brings the bot back (NFR-AVAIL-01).
- [ ] [You] Set the backup target to a second device.
- [ ] [You] Stop the WSL copy (`docker compose down`) so only one bot polls Telegram.
- [ ] [You] Repeat the Stage 10 cases on the Pi.

**Done when:** the bot answers from the Pi after a reboot, with your Outlook still connected.

## Stage 12: Switch to NTU Outlook (optional, when NTU approves)

Only needed if you want outreach to go from your NTU Outlook. Until then the bot uses your Gmail (Stage 4).

- [ ] [You] Do the two optional Stage 0 items: register the Entra app, and check whether NTU needs admin approval (FR-ACC-07).
- [ ] [You] Put `MS_CLIENT_ID` and `MS_TENANT_ID` in `.env`.
- [ ] [Agent] Add the Outlook backend to the mail layer with Microsoft Graph: `send_email` (returns the conversation ID), `get_thread`, `check_replies`; mocked Graph responses in tests (TR-06, TR-07, TR-18).
- [ ] [Agent] Add the Outlook path to `/setup`: MSAL device code flow, link and code in Telegram, wait in the background, reply "Outlook connected: <address>" or offer a new code (FR-ACC-04).
- [ ] [Agent] Encrypt the MSAL token cache with `TOKEN_ENCRYPTION_KEY` under `data/` (NFR-SEC-03).
- [ ] [Agent] Show the "NTU admin approval needed" message if Microsoft refuses consent (FR-ACC-07).
- [ ] [Agent] `/account`, expired sign-in and Reconnect for Outlook (FR-ACC-05, FR-ACC-06).
- [ ] [You] Set `MAIL_PROVIDER=outlook`, run `/setup` and sign in with your NTU account.
- [ ] [You] Send one test email to yourself, reply to it, and check the bot reads the reply.

**Done when:** `/setup` connects your school Outlook from Telegram and a test email reaches your inbox.

## Summary

| Stage | You | Agent | Review |
|---|---|---|---|
| 0: Accounts and prerequisites (laptop) | 13 | 0 | 0 |
| 1: Project skeleton | 2 | 7 | 1 |
| 2: Bot layer | 1 | 7 | 0 |
| 3: Storage | 0 | 5 | 1 |
| 4: Registration and Gmail | 5 | 9 | 0 |
| 5: Orchestrator and flow (sample outputs) | 0 | 9 | 1 |
| 6: Agents (Claude) | 1 | 8 | 1 |
| 7: Files | 1 | 2 | 1 |
| 8: Sending, tracking and follow-ups | 1 | 9 | 0 |
| 9: Knowledge base (when materials are ready) | 2 | 4 | 1 |
| 10: End-to-end test on the laptop | 5 | 2 | 0 |
| 11: Move to the Raspberry Pi (when you have it) | 9 | 2 | 0 |
| 12: Switch to NTU Outlook (optional) | 4 | 5 | 0 |
