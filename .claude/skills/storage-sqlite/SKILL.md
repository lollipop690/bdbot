---
name: storage-sqlite
description: Use when working on storage/ or tools/data.py — the SQLite schema, migrations, versioned stage outputs, duplicate company check, insert-only logs, and chat state.
---

# SQLite storage

File: `data/bdbot.db`. Open with `PRAGMA journal_mode=WAL; PRAGMA foreign_keys=ON;`. Times stored as UTC ISO 8601; show in Asia/Singapore.

## Migrations

`storage/migrations/001_init.sql`, `002_…sql`. `schema_version` table holds the last applied number. `storage/db.py` applies new files in order at start-up. Never edit an applied migration; add a new one.

## Tables

The source is `storage/migrations/001_init.sql`; this is a summary. It follows the Data requirements in `docs/BDBot_v4_requirements.md`.

```sql
user(telegram_id INTEGER PRIMARY KEY, name, created_at)   -- recorded from Telegram; kept for more users later

outreach_project(id, name NOT NULL,          -- user-typed, not unique (FR-MENU-02); max 100 chars
  owner_id REFERENCES user,                  -- shown in lists and duplicate warnings (FR-MENU-04, FR-DUP-01)
  company, company_key,                      -- empty until chosen
  is_duplicate 0/1,                          -- FR-DUP-03; links in duplicate_link
  stage CHECK (draft, find, research, match, brief, email, pitch, deck_ready, cancelled),
  cancelled_at_stage,                        -- for Reopen (FR-NAV-05)
  thread_state CHECK (none, awaiting_reply, replied),                         -- bot only (FR-TRK-03)
  status CHECK (none, meeting_set, meeting_done, partnered, declined),        -- /update_status only
  portfolios, to_json, cc_json,              -- JSON lists
  conversation_id, last_email_at, reminder_count CHECK 0..2, created_at, updated_at)
  -- never deleted (trigger)

duplicate_link(project_id, linked_project_id)

stage_output(id, project_id, kind, version, content JSON, created_at, UNIQUE(project_id, kind, version))
  -- kind: search_round, profile, ranking, brief, email_draft, deck; UPDATE blocked (trigger)

contact(id, project_id, name, role, email, linkedin_url CHECK linkedin.com/in, source_url, created_at)

email(id, project_id, kind CHECK (outreach, reminder, thank_you, answer), version,
  to_json, cc_json, subject, body, status CHECK (draft, sent, discarded),
  mail_message_id, conversation_id, created_at, sent_at, UNIQUE(project_id, kind, version))
  -- sent rows cannot be updated or deleted (triggers)

send_log(id, email_id, project_id, sent_by REFERENCES user, to_json, cc_json, subject, sent_at)  -- insert-only
usage_log(id, project_id, agent, provider, model, input_tokens, output_tokens, cost_usd, duration_ms, created_at, stage)  -- insert-only; stage added in 004 (NFR-MAINT-01)
seen_message(message_id PRIMARY KEY, project_id, received_at)
shown_company(project_id, company_key)        -- for Search again exclusions (FR-FIND-04)
chat_state(chat_id PRIMARY KEY, project_id, awaiting, updated_at)
```

Indexes: `outreach_project(company_key)`, `outreach_project(owner_id, id)`, `stage_output(project_id, kind)`, `contact(project_id)`, `email(project_id, kind)`.

## Rules

- Versioning: saving an output inserts `version = max + 1`. Read the latest with `ORDER BY version DESC LIMIT 1`. Never UPDATE `stage_output`.
- Back (FR-NAV-02/03): reusing a stage keeps old versions. A new company is the only case where rows are deleted: `set_company` deletes the project's later outputs (every kind except search_round), unsent email drafts and contacts, and clears To/CC, in one transaction. A portfolio change deletes nothing: the next brief, draft and deck are new versions.
- Insert-only logs, enforced in SQL:
  ```sql
  CREATE TRIGGER send_log_no_update BEFORE UPDATE ON send_log BEGIN SELECT RAISE(ABORT, 'send_log is insert-only'); END;
  CREATE TRIGGER send_log_no_delete BEFORE DELETE ON send_log BEGIN SELECT RAISE(ABORT, 'send_log is insert-only'); END;
  ```
  Same for `usage_log`.
- Duplicate check (FR-DUP): `company_key` = lowercase, strip punctuation, collapse spaces, then drop suffix words from the end only (pte, ltd, limited, inc, corp, singapore, sg, group, holdings), so "Singapore Airlines" stays whole. Match against every project, cancelled included. Return the matching projects with stage, status and date.
- Use parameterised queries only. All DB access goes through `tools/data.py` functions; no SQL in `bot/` or `agents/`.

## Tests

Use a temp DB per test (`tmp_path`). Test versioning, duplicate keys ("GXS Bank Pte. Ltd." = "gxs bank"), insert-only triggers, and migrations from empty.
