# BDBot build progress

The coding agent updates this file at the end of every session. Keane ticks `[You]` items in `BDBot_build_checklist.md`.

## Stages

| Stage | Status | Last updated | Open items |
|---|---|---|---|
| 0 Accounts and prerequisites | Waiting for Keane | 2026-12-16 | Entra app, NTU approval check and NTU acceptable-use rules on hold (Gmail first) |
| 1 Project skeleton | Done | 2026-12-16 | Repo is public by choice (private-repo item unticked); Gmail values are placeholders until Stage 4 |
| 2 Bot layer | Done | 2026-12-16 | Merged into main and pushed |
| 3 Storage | Done | 2026-12-16 | Review passed; merged into main and pushed |
| 4 Registration and Gmail | Done | 2026-12-16 | Live tests passed; merged into main and pushed. Reconnect notice is wired in Stages 5/8 |
| 5 Orchestrator and flow | Done | 2026-12-16 | Review passed; merged into main and pushed |
| 6 Agents (Claude) | Done | 2026-12-21 | Live review passed (GetGo Technologies); merged into main and pushed. Open: TR-02 wording (Garena email question dropped 2026-12-27) |
| 7 Files | Done | 2026-12-21 | Review passed; merged into main and pushed |
| 8 Sending, tracking and follow-ups | Done | 2026-12-27 | Live test passed (real reply arrived in Telegram); merged into main and pushed |
| 9 Knowledge base | Done | 2027-01-01 | Review passed; merged into main locally, not pushed. Voyage key set, club profile indexed, live club search works |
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
- stage 6 — FR-GML-09 and NFR-MAINT-02 added to the requirements (Keane approved) — 1a94f38
- stage 6 — agents/base.py shared runner, migration 004 (usage_log.stage) — afb7967
- stage 6 — Prospector, Researcher, Matcher, Writer, Contact Finder, Deck Builder, ClaudeAgents, fixtures; typed deck slides — 766a85a
- stage 6 — log model, tokens, cost, duration and stage for every call (NFR-COST-01, NFR-MAINT-01) — afb7967, 6c212a5
- stage 6 — AI error keeps the stage, Retry (NFR-INT-02); real agents wired into the bot — 6c212a5
- stage 6 — HTML email with the sign-off added by code (FR-GML-09) — 4e99457, fad9183
- stage 6 — model provider set in config, only agents/ changes (NFR-MAINT-02) — afb7967
- stage 6 — Add contact button (FR-CON-05) — 3678653
- stage 6 — scripts/try_agent.py for the live [Review] — 3af4ca5
- stage 6 — review fixes — fd2b965
- stage 7 — brief PDF (FR-BRF-02, TR-15) — a4e5083, 232c62e
- stage 7 — pitch deck .pptx from the club template, text outline fallback (FR-PIT-03) — e57bf3e, 232c62e
- stage 7 — meeting notes PDF and its button (FR-PIT-06) — a4e5083, 232c62e
- stage 7 — files under Documents (FR-MENU-07); old files deleted on a company change (FR-NAV-03) — 232c62e
- stage 8 — recipients step, blocked send, send and log, sending-limit errors, follow-up menu: built in Stage 5, checked again — see stage 5
- stage 8 — reply check every 15 minutes with notices (FR-TRK-01 to 05) — 07fba03, 491728c, 72c1765
- stage 8 — daily reminder draft after 7 days, max 2 (FR-FUP-01, 02) — 491728c, 72c1765
- stage 8 — reply labels, Not related, answer from the latest reply (FR-GML-07, 08, FR-FUP-05) — 07fba03, 491728c, 72c1765
- stage 8 — tests with a fake mailbox and a short interval — 07fba03, 491728c, 72c1765
- stage 9 — LanceDB store, storage/vector.py — ae7845b
- stage 9 — scripts/reindex.py, Voyage embeddings, search_club_knowledge (tools/knowledge.py) — 42d8ab7
- stage 9 — portfolio descriptions from club_materials/, [to add] when empty (FR-KB-01 to 04) — 7918d66
- stage 9 — source file of each club fact saved and shown on drafts (FR-KB-02) — e2d1205
- stage 9 — review fixes — e4ecbb0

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
| FR-NAV-03 | Covered | tools/data.py set_company, tools/files.py delete_project_files, orchestrator/filing.py delete_files | tests/tools/test_duplicates.py, tests/orchestrator/test_filing.py | Files are deleted right after the database change; if that fails the bot names the folders |
| FR-ACC-03 | Storage side covered | send_log table (insert-only), tools/data.py log_send | tests/tools/test_logs.py | Called on send in Stage 8 |
| FR-GML-01 | Covered (live-tested) | auth/mailbox.py connect, tools/gmail.py verify_login, bot/handlers/account.py | tests/auth/test_mailbox.py, tests/bot/test_account.py, tests/tools/test_gmail.py | |
| FR-GML-02 | Covered | bot/handlers/account.py REJECTED | tests/bot/test_account.py, tests/auth/test_mailbox.py | |
| FR-GML-03 | Covered | /account, auth/mailbox.py disconnect | tests/bot/test_account.py | |
| FR-GML-04 | Covered on send | auth/mailbox.py, orchestrator/sending.py | tests/orchestrator/test_sending.py | Reply-check side in Stage 8 |
| FR-DUP-01..03 | Covered | orchestrator/company.py, tools/data.py | tests/orchestrator/test_company.py | Warning on Select and typed names; Proceed anyway flags and links |
| FR-FIND-02..05 | Covered (sample results) | orchestrator/company.py, agents/samples.py | tests/orchestrator/test_company.py | Shown companies filtered in code; real search in Stage 6 |
| FR-NAV-01..05 | Covered | orchestrator/stages.py, projects.py, outreach.py, company.py | tests/orchestrator/test_navigation.py, test_stages.py | Company change also clears the portfolio selection |
| FR-MENU-03..05 | Covered | orchestrator/company.py, projects.py | tests/orchestrator/test_navigation.py, tests/bot/test_projects_flow.py | |
| FR-MENU-07 | Covered | orchestrator/documents.py, orchestrator/filing.py | tests/orchestrator/test_documents.py, test_filing.py | Files are built on first request, so earlier projects have them too |
| FR-STS-01..03, NFR-SEC-04 | Covered | orchestrator/projects.py, tools/data.py set_status, status_log (003) | tests/orchestrator/test_sending.py, tests/tools/test_flow_data.py | FR-STS-03 on reply arrival: Stage 8 |
| FR-RES, FR-MAT, FR-BRF-01/03, FR-PIT-01/02/04/05 | Covered (real agents, run live) | agents/researcher.py, matcher.py, writer.py, deck_builder.py; orchestrator/outreach.py | tests/agents/test_agents.py, tests/orchestrator/test_outreach.py | PDF and .pptx Stage 7. FR-MAT-06 changed to 2-4 sentences (Keane, 2026-12-17), matching the matcher skill; code trims to 4 |
| FR-FIND-01, 04 | Covered (real agent) | agents/prospector.py, orchestrator/company.py | tests/agents/test_agents.py, tests/orchestrator/test_company.py | |
| TR-03, TR-04, TR-05 | Covered | agents/base.py (tools, model and skill from runtime/agents.json; runs in a copy of runtime/ only), agents/team.py | tests/agents/test_base.py | TR-02: the stage machine is Python (orchestrator/), not an SDK Orchestrator agent: wording to decide with Keane |
| NFR-COST-01, NFR-MAINT-01 | Covered (logging) | agents/base.py _log_usage, orchestrator/ai.py, tools/data.py log_usage, migration 004 | tests/agents/test_base.py, tests/orchestrator/test_ai.py, tests/tools/test_logs.py | Per-project and per-month totals can be read from usage_log; no report screen (not required) |
| NFR-MAINT-02 | Covered | config.py MODEL_PROVIDER, agents/base.py BACKENDS, make_backend | tests/agents/test_base.py | Added 2026-12-17. Only the claude backend exists; Anthropic SDK fallback (TR-16) if the Pi needs it |
| NFR-INT-02 | Covered (bot paths) | orchestrator/flow.py ai_failed, outreach.check_move | tests/orchestrator/test_ai_errors.py | Stage 8 jobs (reminders) must catch AgentError too |
| FR-GML-09 | Covered | tools/signoff.py, tools/gmail.py _build, orchestrator/sending.py, agents/writer.py end_at_closing, closing_check | tests/tools/test_signoff.py, tests/orchestrator/test_sending.py, tests/agents/test_agents.py | Added 2026-12-17. Outlook backend (Stage 12) must build the same HTML |
| NFR-QUAL-01 | Relies on the skills | runtime/CLAUDE.md rule 2; placeholders list in the brief, email and deck schemas | tests/agents (fixtures) | No code check for invented club facts; check in the [Review] run |
| NFR-PRIV-01, 03 | Covered | agents/contact_finder.py clean_contact, tools/data.py add_contact | tests/agents/test_agents.py | Agent avoiding LinkedIn pages is checked in the live run |
| FR-CON-01..06 | Covered (real Contact Finder) | orchestrator/outreach.py (find_contacts, on_add_contact_text), agents/contact_finder.py | tests/orchestrator/test_outreach.py, tests/agents/test_agents.py | Add contact (FR-CON-05) built in Stage 6: one line "name, role, email, LinkedIn" |
| FR-EML-01..07, FR-ACC-03 | Covered (sample drafts, real Gmail send) | orchestrator/outreach.py, sending.py, tools/data.py record_sent | tests/orchestrator/test_outreach.py, test_sending.py | Reply tracking itself is Stage 8 |
| FR-FUP-02..06, FR-GML-08, FR-TRK-03 (on send) | Covered (sample drafts, real send) | orchestrator/sending.py | tests/orchestrator/test_sending.py | Brought forward (Keane). Answer from the latest reply: Stage 8 |
| FR-GML-05 | Covered | tools/mail.py check_recipients (in backend and mailbox.send), config | tests/tools/test_gmail.py, tests/tools/test_mail.py, tests/test_config.py | Telegram message naming the address comes with Approve & Send |
| FR-GML-06 | Mail layer covered | tools/gmail.py, tools/data.py add_thread, record_seen | tests/tools/test_gmail.py, tests/tools/test_threads.py | Saving the thread on send and the notice: Stage 5/8 |
| FR-GML-07 | Mail layer covered | tools/mail.py watch_rules, tools/gmail.py check_replies, data.unlink_thread | tests/tools/test_gmail.py, tests/tools/test_threads.py | Notice and Not related button: Stage 8 |
| FR-GML-08 | Storage covered | tools/data.py followup_thread | tests/tools/test_threads.py | Sending follow-ups: Stage 8 |
| FR-TRK-01..05, FR-GML-04, 06, 07 (reply side), FR-STS-03 | Covered | orchestrator/tracking.py, scheduler/reply_check.py, scheduler/jobs.py, tools/gmail.py, tools/reply_text.py, reply table (005) | tests/scheduler/test_reply_check.py, test_real_queue.py, tests/tools/test_gmail.py, test_reply_text.py | No AI in the check. Thread state uses the time the bot found the reply |
| FR-FUP-01, 02, 05, NFR-INT-02 (jobs) | Covered | orchestrator/reminders.py, scheduler/reminders.py, orchestrator/sending.py | tests/scheduler/test_reminders.py, test_reply_check.py | |
| NFR-SEC-05 | Covered | config.py (repr hidden, secret_values), GmailBackend.__repr__ | tests/test_config.py, tests/tools/test_gmail.py | |
| TR-17 | Covered | tools/gmail.py | tests/tools/test_gmail.py | Read-only select and BODY.PEEK tested |
| TR-18 | Covered | tools/mail.py get_backend | tests/tools/test_mail.py | Outlook backend in Stage 12 |
| NFR-INT-01 | Mail layer covered | auth/mailbox.py, tools/gmail.py (MailMaybeSent) | tests/auth/test_mailbox.py, tests/tools/test_gmail.py | Draft kept: Stage 5/8 |
| FR-BRF-02, TR-15 | Covered | tools/files.py brief_pdf, save_once; orchestrator/filing.py; bot/handlers/common.py send_file | tests/tools/test_files.py, tests/orchestrator/test_filing.py, tests/bot/test_send_file.py | Always one page: long text is shortened in code, with a line saying so |
| FR-PIT-03 | Covered | tools/deck.py, orchestrator/filing.py | tests/tools/test_deck.py, tests/orchestrator/test_filing.py | Look in PowerPoint and on the phone is Keane's [Review] |
| FR-PIT-06 | Covered | tools/files.py meeting_notes_pdf | tests/tools/test_files.py, tests/orchestrator/test_filing.py | |
| NFR-LOC-01 | Covered | orchestrator/screens.py when, day | tests/orchestrator/test_screens.py | |
| FR-KB-01, 04 | Covered | agents/base.py run, tools/knowledge.py, scripts/reindex.py | tests/agents/test_club_search.py, tests/tools/test_knowledge.py | Core context is runtime/CLAUDE.md. Descriptions are read straight from the .md/.txt files, no index needed |
| FR-KB-02 | Covered | agents/base.py source_problems, orchestrator/outreach.py with_sources, screens.py club_facts | tests/orchestrator/test_club_sources.py, tests/agents/test_club_search.py | Emails keep sources in email.based_on; shown in Telegram only |
| FR-KB-03 | Relies on the prompt, source names checked in code | runtime/CLAUDE.md rule 2, agents/base.py source_problems | tests/agents/test_club_search.py | Check a missing figure in the [Review] run |
| TR-09 | Covered | storage/vector.py, tools/embeddings.py, tools/knowledge.py | tests/storage/test_vector.py, tests/tools/test_embeddings.py, tests/tools/test_knowledge.py | Short portfolio sections stay under 500 tokens so their tag is exact |

## Questions for Keane

- Stage 9: runtime/CLAUDE.md also has the four portfolio descriptions, so agents get them twice (there and from club_materials/). Keep that table, or shorten it?
- Stage 9: Voyage AI token use goes to the bot log only, not usage_log. Should NFR-COST-01 cover it?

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
- Stage 6 (2026-12-17): agents run through agents/base.py AgentRunner in a temp copy of runtime/ (CLAUDE.md, agents.json, .claude/, schemas/ only), so the repo-root CLAUDE.md never loads, on the laptop too. The agent CLI gets ANTHROPIC_API_KEY; the bot's other secrets are blanked.
- Stage 6: Writer output is cut after the closing line ("Best regards,") and must contain one; the sign-off from templates/email signoffs/ is added on send (FR-GML-09). The HTML file's image paths (email_signoff_images/...) are read from the same folder.
- Stage 7: the deck is typed slides (runtime/schemas/deck.json); orchestrator/outreach.slide_lines shows them as text. Fill the club template from these types.
- Stage 8: reminder jobs call agents outside flow.py, so catch agents.base.AgentError there (NFR-INT-02).
- Stage 7 (Keane, 2026-12-16): FR-PIT-06 meeting notes PDF (agenda, talking points, what each slide covers), separate from the .pptx, with a Meeting notes PDF button at stage 6 and under Documents; also add the brief PDF and .pptx to Documents (FR-MENU-07). Checklist items added.
- Stage 5: sends save their record after Gmail accepts; if saving fails twice the bot says "sent but not saved, do not send again" (logged with the message ID).
- SQLite calls run on the event loop (fast at this size). Use asyncio.to_thread for heavy reads in the reply check (Stage 8).
- Old buttons: Stage 2 menu buttons work from any old /start message. When real flows arrive, reject a press if the project is no longer at that stage ("This step is closed.").
- Bot listens only to messages and button presses (allowed_updates); add types here if a later stage needs them.

- Stage 7: each deck is about 16 MB, because the club template's fonts and pictures are 16 MB. Watch the space on the Pi's SD card.
- Stage 7: deck text is shrunk to fit using estimated font widths (tools/deck.py _WIDTHS); adjust them if the [Review] shows text too big or too small. The template's 10 slides must keep their order and [bracket] texts.
- Stage 7: PDFs use Helvetica, so Chinese characters show as "?".
- Stage 9: agents.json needs no edit: tasks under later_tools get the search tool once an index and a key exist.
- Stage 9: Voyage's lowest limit is about 3 requests a minute; a search waits 25 s once, then the agent uses a placeholder. The bot image grew from 851 MB to 1.55 GB (LanceDB): watch the Pi's space, and test LanceDB on arm64 in Stage 11.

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
- 2026-12-21 — Stage 6 — Keane tested one company (GetGo Technologies) with the real agents and it works; 448 tests pass; checklist ticked; stage-6 merged into main — next is Stage 7 (files).
- 2026-12-21 — Stage 7 — brief PDF, pitch deck .pptx, meeting notes PDF, files in Documents; 491 tests pass; code review and requirements check done, fixes applied — Keane opens the files on the phone and laptop ([Review]).
- 2026-12-21 — Stage 7 — Keane's review passed; checklist ticked; stage-7 merged into main — next is Stage 8 (sending, tracking and follow-ups), in a fresh session.
- 2026-12-21 — Stage 8 — built and reviewed on stage-8 (554 tests pass) — waiting for Keane's live test.

- 2026-12-29 — Stage 9 — built on stage-9 with LanceDB and Voyage AI (605 tests pass; code review and requirements check done, fixes applied); no live Voyage or Claude call made — Keane adds VOYAGE_API_KEY, rebuilds, re-indexes and does the [Review].
- 2026-12-30 — Stage 9 — Keane added the Voyage key; image built, club_materials/ indexed live (6 chunks from 1 file) — Keane starts the bot and does the [Review] (paid Claude calls).
- 2026-12-30 — Stage 9 — live club search checked, bot running with the key; checkpoint saved — Keane does the [Review] later: club facts and their files, a missing fact stays a [placeholder], logs show "club search".
- 2027-01-01 — Stage 9 — Keane confirmed the review; log shows a Voyage call and "club search: 3 result(s)"; 605 tests pass; checklist ticked; stage-9 merged into main (not pushed) — next is Stage 10 (end-to-end test), in a fresh session.
