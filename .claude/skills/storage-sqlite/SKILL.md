---
name: storage-sqlite
description: Use when working on storage/ or tools/data.py — the SQLite schema, migrations, versioned stage outputs, duplicate company check, insert-only logs, and chat state.
---

# SQLite storage

File: `data/bdbot.db`. Open with `PRAGMA journal_mode=WAL; PRAGMA foreign_keys=ON;`. Times stored as UTC ISO 8601; show in Asia/Singapore.

## Migrations

`storage/migrations/001_init.sql`, `002_…sql`. `schema_version` table holds the last applied number. `storage/db.py` applies new files in order at start-up. Never edit an applied migration; add a new one.

## Tables

```sql
outreach_project(id INTEGER PRIMARY KEY, company TEXT NOT NULL, company_key TEXT NOT NULL,
  stage TEXT NOT NULL,            -- draft, s1..s6, deck_ready, cancelled
  cancelled_at_stage TEXT,        -- for Reopen (FR-NAV-05)
  status TEXT NOT NULL DEFAULT 'new',  -- new, sent, replied, meeting_set, meeting_done, partnered, declined (FR-STS)
  portfolios TEXT,                -- JSON list
  conversation_id TEXT, sent_at TEXT, last_reply_at TEXT, reminder_count INTEGER DEFAULT 0,
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL)

stage_output(id INTEGER PRIMARY KEY, project_id INTEGER REFERENCES outreach_project(id),
  kind TEXT NOT NULL,             -- companies, profile, match, brief, email, contacts, deck
  version INTEGER NOT NULL, content TEXT NOT NULL,  -- JSON
  created_at TEXT NOT NULL, UNIQUE(project_id, kind, version))

contact(id, project_id, name, role, email, linkedin_url, source_url, created_at)

email(id, project_id, kind,       -- outreach, reminder, thank_you, answer
  version, subject, body, to_json, cc_json,
  status,                         -- draft, sent, discarded
  graph_message_id, conversation_id, created_at, sent_at)

send_log(id, email_id, project_id, sent_by, to_json, cc_json, subject, sent_at)        -- insert-only
usage_log(id, project_id, agent, model, input_tokens, output_tokens, cost_usd, duration_ms, created_at)  -- insert-only
seen_message(message_id TEXT PRIMARY KEY, project_id, received_at)
shown_company(project_id, company_key)        -- for Search again exclusions (FR-FIND-04)
chat_state(chat_id INTEGER PRIMARY KEY, project_id, awaiting TEXT, updated_at)
```

Add indexes on `outreach_project(company_key)` and `stage_output(project_id, kind)`.

## Rules

- Versioning: saving an output inserts `version = max + 1`. Read the latest with `ORDER BY version DESC LIMIT 1`. Never UPDATE `stage_output`.
- Back (FR-NAV-02/03): reusing a stage keeps old versions. A new company is the only case where rows are deleted: `set_company` deletes the project's later outputs (every kind except search_round), unsent email drafts and contacts, and clears To/CC, in one transaction. A portfolio change deletes nothing: the next brief, draft and deck are new versions.
- Insert-only logs, enforced in SQL:
  ```sql
  CREATE TRIGGER send_log_no_update BEFORE UPDATE ON send_log BEGIN SELECT RAISE(ABORT, 'send_log is insert-only'); END;
  CREATE TRIGGER send_log_no_delete BEFORE DELETE ON send_log BEGIN SELECT RAISE(ABORT, 'send_log is insert-only'); END;
  ```
  Same for `usage_log`.
- Duplicate check (FR-DUP): `company_key` = lowercase, strip punctuation, remove suffixes (pte, ltd, limited, inc, corp, singapore, sg, group, holdings), collapse spaces. Match against every project, cancelled included. Return the matching projects with stage, status and date.
- Use parameterised queries only. All DB access goes through `tools/data.py` functions; no SQL in `bot/` or `agents/`.

## Tests

Use a temp DB per test (`tmp_path`). Test versioning, duplicate keys ("GXS Bank Pte. Ltd." = "gxs bank"), insert-only triggers, and migrations from empty.
