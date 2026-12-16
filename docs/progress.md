# BDBot build progress

The coding agent updates this file at the end of every session. Keane ticks `[You]` items in `BDBot_build_checklist.md`.

## Stages

| Stage | Status | Last updated | Open items |
|---|---|---|---|
| 0 Accounts and prerequisites | Waiting for Keane | 2026-12-16 | Entra app, NTU approval check and NTU acceptable-use rules on hold (Gmail first) |
| 1 Project skeleton | Done | 2026-12-16 | Repo is public by choice (private-repo item unticked); Gmail values are placeholders until Stage 4 |
| 2 Bot layer | Done | 2026-12-16 | Merged into main and pushed |
| 3 Storage | Done | 2026-12-16 | Review passed; merged into main and pushed |
| 4 Registration and Gmail | Done | 2026-12-16 | Live tests passed; merged into main (not pushed). Reconnect notice is wired in Stages 5/8 |
| 5 Orchestrator and flow | Done | 2026-12-16 | Review passed; merged into main (not pushed) |
| 6 Agents (Claude) | Not started | | |
| 7 Files | Not started | | |
| 8 Sending, tracking and follow-ups | Not started | | |
| 9 Knowledge base | Not started | | |
| 10 End-to-end test | Not started | | |
| 11 Raspberry Pi | Not started | | |
| 12 NTU Outlook (optional) | Not started | | Only if NTU approves |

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
- stage 4 — Gmail requirement lines and checklist (Keane approved) — bd51d83
- stage 4 — config: GMAIL_ADDRESS, GMAIL_APP_PASSWORD, GMAIL_TEST_RECIPIENTS — d7a3701
- stage 4 — mail layer tools/mail.py and Gmail backend tools/gmail.py (SMTP + IMAP), fake Gmail for tests — 032beb6
- stage 4 — migration 002: project_thread, mailbox state, seen_message.thread_id; thread helpers — bf7bbbf
- stage 4 — /setup, /account (Reconnect, Disconnect), test-address guard, rejected login pauses mail — 913a4ed
- stage 4 — scripts/try_mail.py — 84b1ec7
- stage 4 — extra tests and review fixes — ecbb314, 5edb397
- stage 4 — try_mail.py reply (answer their latest message in its thread) — cf9f73d
- stage 5 — stages and allowed moves (orchestrator/stages.py), migration 003, flow data helpers — ee0d7fc
- stage 5 — stage buttons, duplicate check, Search again, Back, Cancel/Reopen, Existing project, /update_status, follow-ups, tests (one commit: the items share one dispatcher) — df4e9bf
- stage 5 — review fixes — e94138e
- stage 5 — Documents on an opened project (FR-MENU-07, Keane's request) — 5bf0c53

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
| FR-GML-01 | Covered (live-tested) | auth/mailbox.py connect, tools/gmail.py verify_login, bot/handlers/account.py | tests/auth/test_mailbox.py, tests/bot/test_account.py, tests/tools/test_gmail.py | |
| FR-GML-02 | Covered | bot/handlers/account.py REJECTED | tests/bot/test_account.py, tests/auth/test_mailbox.py | |
| FR-GML-03 | Covered | /account, auth/mailbox.py disconnect | tests/bot/test_account.py | |
| FR-GML-04 | Covered on send | auth/mailbox.py, orchestrator/sending.py | tests/orchestrator/test_sending.py | Reply-check side in Stage 8 |
| FR-DUP-01..03 | Covered | orchestrator/company.py, tools/data.py | tests/orchestrator/test_company.py | Warning on Select and typed names; Proceed anyway flags and links |
| FR-FIND-02..05 | Covered (sample results) | orchestrator/company.py, agents/samples.py | tests/orchestrator/test_company.py | Shown companies filtered in code; real search in Stage 6 |
| FR-NAV-01..05 | Covered | orchestrator/stages.py, projects.py, outreach.py, company.py | tests/orchestrator/test_navigation.py, test_stages.py | Company change also clears the portfolio selection |
| FR-MENU-03..05 | Covered | orchestrator/company.py, projects.py | tests/orchestrator/test_navigation.py, tests/bot/test_projects_flow.py | |
| FR-MENU-07 | Covered (text documents) | orchestrator/documents.py, tools/data.py document_counts, list_emails, send_record | tests/orchestrator/test_documents.py | Added by Keane 2026-12-16; files join it in Stage 7 |
| FR-STS-01..03, NFR-SEC-04 | Covered | orchestrator/projects.py, tools/data.py set_status, status_log (003) | tests/orchestrator/test_sending.py, tests/tools/test_flow_data.py | FR-STS-03 on reply arrival: Stage 8 |
| FR-RES, FR-MAT, FR-BRF-01/03, FR-PIT-01/02/04/05 | Flow covered (sample outputs) | orchestrator/outreach.py, agents/samples.py | tests/orchestrator/test_outreach.py | Real agents Stage 6; PDF and .pptx Stage 7 |
| FR-CON-01..04, 06 | Covered (sample contacts) | orchestrator/outreach.py | tests/orchestrator/test_outreach.py | Brought forward from Stage 8 (Keane). FR-CON-05 Add contact button not built yet (data.add_contact is) |
| FR-EML-01..07, FR-ACC-03 | Covered (sample drafts, real Gmail send) | orchestrator/outreach.py, sending.py, tools/data.py record_sent | tests/orchestrator/test_outreach.py, test_sending.py | Reply tracking itself is Stage 8 |
| FR-FUP-02..06, FR-GML-08, FR-TRK-03 (on send) | Covered (sample drafts, real send) | orchestrator/sending.py | tests/orchestrator/test_sending.py | Brought forward (Keane). Answer from the latest reply: Stage 8 |
| FR-GML-05 | Covered | tools/mail.py check_recipients (in backend and mailbox.send), config | tests/tools/test_gmail.py, tests/tools/test_mail.py, tests/test_config.py | Telegram message naming the address comes with Approve & Send |
| FR-GML-06 | Mail layer covered | tools/gmail.py, tools/data.py add_thread, record_seen | tests/tools/test_gmail.py, tests/tools/test_threads.py | Saving the thread on send and the notice: Stage 5/8 |
| FR-GML-07 | Mail layer covered | tools/mail.py watch_rules, tools/gmail.py check_replies, data.unlink_thread | tests/tools/test_gmail.py, tests/tools/test_threads.py | Notice and Not related button: Stage 8 |
| FR-GML-08 | Storage covered | tools/data.py followup_thread | tests/tools/test_threads.py | Sending follow-ups: Stage 8 |
| NFR-SEC-05 | Covered | config.py (repr hidden, secret_values), GmailBackend.__repr__ | tests/test_config.py, tests/tools/test_gmail.py | |
| TR-17 | Covered | tools/gmail.py | tests/tools/test_gmail.py | Read-only select and BODY.PEEK tested |
| TR-18 | Covered | tools/mail.py get_backend | tests/tools/test_mail.py | Outlook backend in Stage 12 |
| NFR-INT-01 | Mail layer covered | auth/mailbox.py, tools/gmail.py (MailMaybeSent) | tests/auth/test_mailbox.py, tests/tools/test_gmail.py | Draft kept: Stage 5/8 |

## Questions for Keane

- Stage 4: should separate emails from a company's subdomains count (e.g. news@mail.acme.com when you wrote to jane@acme.com)? Right now only the exact domain counts. Mail in Spam is never seen.

- Repo is public: old commit 27b5f79 still contains project.json (your name and a Windows path, no secrets). Keep it, or rewrite history and force-push?
- Approved deviations from the requirements: MAIL_PROVIDER switch with Gmail as test mailbox; optional model and timing settings; public repo; bot answers only in private chats; "/update status" alias; "mailbox" wording for /setup and /account (approved 2026-12-16). Requirement lines still to add.

## Notes for later stages

- Gmail setup lesson (2026-12-16): GMAIL_APP_PASSWORD must be the 16-letter app password (needs 2-Step Verification on), not the Gmail password. Gmail answered the wrong password by closing the connection, which looked like "unreachable". Consider a config check that it is 16 letters (offered, not built).
- Stage 5/8: catch auth.mailbox.LoginRejected and call bot.handlers.account.send_reconnect_notice when notify_owner is True; catch MailboxNotReady ("run /setup, then send"), RecipientNotAllowed (name the address), MailMaybeSent ("check Sent Mail before sending again") and keep the draft unsent. Save SentEmail.thread_id with data.add_thread(..., "sent"); if it is None, look it up later. SentEmail.refused lists addresses Gmail would not deliver to.
- TOKEN_ENCRYPTION_KEY is still required by config but only the optional Outlook mailbox (Stage 12) uses it.
- try_mail.py runs from the venv in WSL (scripts/ is not in the Docker image).
- Project owner kept (Keane, 2026-12-16): recorded from Telegram, ready for more users later. storage-sqlite skill now matches the schema.
- FR-NAV-03 (Keane, 2026-12-16): a new company is the only case where saved work is deleted. set_company already deletes later outputs, unsent drafts and contacts and clears To/CC. A portfolio change keeps old versions. Stage 7: also delete the project's brief and deck files on a company change. Rule updated in the requirements, workflow, checklist, CLAUDE.md and the storage-sqlite and file-outputs skills.
- Project names are capped at 100 characters (Keane approved 2026-12-16; not in the requirements yet).
- Stage 5 (2026-12-16): outputs are fixed samples from agents/samples.py, shaped like runtime/schemas; Stage 6 puts the real agents in bot_data["agents"] (bot/main.py) with the same async methods. A company whose name contains "low" shows the "No suitable portfolio" path.
- Stage 5: email drafts live in the email table only (versions per kind, based_on JSON says what each was made from); stage_output has no email_draft rows.
- Stage 5 (Keane): Approve & Send really sends through Gmail (GMAIL_TEST_RECIPIENTS guard applies), and the recipients step and follow-up menu came forward from Stage 8. Stage 8 still adds the 15-minute reply check, reply notices, the 7-day reminder job (with Skip, not Discard), "Answer from the latest reply", and the reply-check Reconnect.
- Stage 5: FR-CON-05 Add contact (name, role, email, LinkedIn) button is not built; Change To covers typing an address. Add it in Stage 6 with the Contact Finder.
- Stage 7 (Keane, 2026-12-16): FR-PIT-06 meeting notes PDF (agenda, talking points, what each slide covers), separate from the .pptx, with a Meeting notes PDF button at stage 6 and under Documents; also add the brief PDF and .pptx to Documents (FR-MENU-07). Checklist items added.
- Stage 5: sends save their record after Gmail accepts; if saving fails twice the bot says "sent but not saved, do not send again" (logged with the message ID).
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
- 2026-12-16 — Stage 4 — Gmail requirements and checklist approved; mail layer, Gmail SMTP + IMAP backend, migration 002, /setup, /account, guard, rejected-login pause, try_mail.py; 232 tests pass; code review and requirements check done, fixes applied — Keane fills .env, runs /setup and try_mail.py.
- 2026-12-16 — Stage 4 — Keane turned on 2-Step Verification, set the app password, and ran the live tests (send, check, reply across threads); all Stage 4 items ticked; stage-4 merged into main — next is Stage 5, in a fresh session.
- 2026-12-16 — Stage 5 — stage moves, all workflow buttons with sample outputs, real Gmail send, follow-ups, Back/Cancel/Reopen, Existing, /update_status; 355 tests pass; code review and requirements check done, fixes applied — Keane clicks through every path in Telegram ([Review]).
- 2026-12-16 — Stage 5 — Keane's click-through review passed; checklist ticked; stage-5 merged into main (710c6e2) — next is Stage 6 (agents), which needs Keane's runtime/ club details first.
