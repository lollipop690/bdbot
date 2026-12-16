-- 001: first schema (TR-08, Data requirements and state rules).
-- Never edit this file once applied; add 002_....sql instead.
-- Times are UTC ISO 8601 text. JSON lists are stored as text.

-- user: Telegram user ID and name. Only allowlisted IDs reach the bot (FR-ACC-01).
CREATE TABLE user (
    telegram_id INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    created_at  TEXT NOT NULL
);

-- outreach_project: one company per project; never deleted. Name and company are not unique
-- (FR-MENU-02). stage: draft, find, research, match, brief, email, pitch, deck_ready, cancelled.
-- thread_state is set by the bot; status only by /update_status (FR-STS-01, FR-STS-03).
CREATE TABLE outreach_project (
    id                 INTEGER PRIMARY KEY,
    name               TEXT NOT NULL,
    owner_id           INTEGER NOT NULL REFERENCES user(telegram_id),
    company            TEXT,                         -- empty until chosen
    company_key        TEXT,                         -- normalised company, for FR-DUP-01
    is_duplicate       INTEGER NOT NULL DEFAULT 0 CHECK (is_duplicate IN (0, 1)),  -- FR-DUP-03
    stage              TEXT NOT NULL DEFAULT 'draft' CHECK (stage IN (
        'draft', 'find', 'research', 'match', 'brief', 'email', 'pitch', 'deck_ready', 'cancelled')),
    cancelled_at_stage TEXT CHECK (cancelled_at_stage IN (           -- for Reopen (FR-NAV-04, 05)
        'draft', 'find', 'research', 'match', 'brief', 'email', 'pitch', 'deck_ready')),
    thread_state       TEXT NOT NULL DEFAULT 'none'
        CHECK (thread_state IN ('none', 'awaiting_reply', 'replied')),
    status             TEXT NOT NULL DEFAULT 'none'
        CHECK (status IN ('none', 'meeting_set', 'meeting_done', 'partnered', 'declined')),
    portfolios         TEXT NOT NULL DEFAULT '[]',   -- JSON list, 1-4 when chosen
    to_json            TEXT NOT NULL DEFAULT '[]',
    cc_json            TEXT NOT NULL DEFAULT '[]',
    conversation_id    TEXT,                         -- mail thread ID
    last_email_at      TEXT,
    reminder_count     INTEGER NOT NULL DEFAULT 0 CHECK (reminder_count BETWEEN 0 AND 2),
    created_at         TEXT NOT NULL,
    updated_at         TEXT NOT NULL
);
CREATE INDEX idx_project_company_key ON outreach_project(company_key);
CREATE INDEX idx_project_owner ON outreach_project(owner_id, id);
CREATE TRIGGER outreach_project_no_delete BEFORE DELETE ON outreach_project
BEGIN SELECT RAISE(ABORT, 'projects are never deleted'); END;

-- FR-DUP-03: a project that proceeded with a duplicate company links to the earlier projects.
CREATE TABLE duplicate_link (
    project_id        INTEGER NOT NULL REFERENCES outreach_project(id),
    linked_project_id INTEGER NOT NULL REFERENCES outreach_project(id),
    PRIMARY KEY (project_id, linked_project_id)
);

-- stage_output: every version kept, never overwritten (FR-EML-04).
-- kind: search_round, profile, ranking, brief, email_draft, deck (checked in tools/data.py).
CREATE TABLE stage_output (
    id         INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES outreach_project(id),
    kind       TEXT NOT NULL,
    version    INTEGER NOT NULL CHECK (version >= 1),
    content    TEXT NOT NULL,                        -- JSON
    created_at TEXT NOT NULL,
    UNIQUE (project_id, kind, version)
);
CREATE INDEX idx_output_project_kind ON stage_output(project_id, kind);
CREATE TRIGGER stage_output_no_update BEFORE UPDATE ON stage_output
BEGIN SELECT RAISE(ABORT, 'stage_output versions are never overwritten'); END;

-- contact: public sources only (FR-CON-05); deleted on request (PDPA).
CREATE TABLE contact (
    id           INTEGER PRIMARY KEY,
    project_id   INTEGER NOT NULL REFERENCES outreach_project(id),
    name         TEXT NOT NULL,
    role         TEXT,
    email        TEXT,                               -- only if published
    linkedin_url TEXT CHECK (linkedin_url IS NULL OR linkedin_url LIKE 'https://%linkedin.com/in/%'),
    source_url   TEXT NOT NULL,
    created_at   TEXT NOT NULL
);
CREATE INDEX idx_contact_project ON contact(project_id);

-- email: kind outreach, reminder, thank_you, answer. Sent emails cannot be edited.
CREATE TABLE email (
    id              INTEGER PRIMARY KEY,
    project_id      INTEGER NOT NULL REFERENCES outreach_project(id),
    kind            TEXT NOT NULL CHECK (kind IN ('outreach', 'reminder', 'thank_you', 'answer')),
    version         INTEGER NOT NULL CHECK (version >= 1),
    to_json         TEXT NOT NULL DEFAULT '[]',
    cc_json         TEXT NOT NULL DEFAULT '[]',
    subject         TEXT NOT NULL,
    body            TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'sent', 'discarded')),
    mail_message_id TEXT,
    conversation_id TEXT,
    created_at      TEXT NOT NULL,
    sent_at         TEXT,
    UNIQUE (project_id, kind, version)
);
CREATE INDEX idx_email_project ON email(project_id, kind);
CREATE TRIGGER email_sent_no_update BEFORE UPDATE ON email WHEN OLD.status = 'sent'
BEGIN SELECT RAISE(ABORT, 'sent emails cannot be edited'); END;
CREATE TRIGGER email_sent_no_delete BEFORE DELETE ON email WHEN OLD.status = 'sent'
BEGIN SELECT RAISE(ABORT, 'sent emails cannot be deleted'); END;

-- send_log: written on every send; insert-only (FR-ACC-03, data rules).
CREATE TABLE send_log (
    id         INTEGER PRIMARY KEY,
    email_id   INTEGER NOT NULL REFERENCES email(id),
    project_id INTEGER NOT NULL REFERENCES outreach_project(id),
    sent_by    INTEGER NOT NULL REFERENCES user(telegram_id),
    to_json    TEXT NOT NULL,
    cc_json    TEXT NOT NULL DEFAULT '[]',
    subject    TEXT NOT NULL,
    sent_at    TEXT NOT NULL
);
CREATE TRIGGER send_log_no_update BEFORE UPDATE ON send_log
BEGIN SELECT RAISE(ABORT, 'send_log is insert-only'); END;
CREATE TRIGGER send_log_no_delete BEFORE DELETE ON send_log
BEGIN SELECT RAISE(ABORT, 'send_log is insert-only'); END;

-- usage_log: one row per AI call; insert-only. provider and model: the model is swappable.
CREATE TABLE usage_log (
    id            INTEGER PRIMARY KEY,
    project_id    INTEGER REFERENCES outreach_project(id),
    agent         TEXT NOT NULL,
    provider      TEXT NOT NULL,
    model         TEXT NOT NULL,
    input_tokens  INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0,
    cost_usd      REAL,
    duration_ms   INTEGER,
    created_at    TEXT NOT NULL
);
CREATE TRIGGER usage_log_no_update BEFORE UPDATE ON usage_log
BEGIN SELECT RAISE(ABORT, 'usage_log is insert-only'); END;
CREATE TRIGGER usage_log_no_delete BEFORE DELETE ON usage_log
BEGIN SELECT RAISE(ABORT, 'usage_log is insert-only'); END;

-- Replies already handled, so each one is reported once (FR-TRK-02).
CREATE TABLE seen_message (
    message_id  TEXT PRIMARY KEY,
    project_id  INTEGER NOT NULL REFERENCES outreach_project(id),
    received_at TEXT NOT NULL
);

-- Companies already shown in a project, left out of later search rounds (FR-FIND-04).
CREATE TABLE shown_company (
    project_id  INTEGER NOT NULL REFERENCES outreach_project(id),
    company_key TEXT NOT NULL,
    PRIMARY KEY (project_id, company_key)
);

-- Per-chat flow state (open project, awaited text), so it survives restarts.
CREATE TABLE chat_state (
    chat_id    INTEGER PRIMARY KEY,
    project_id INTEGER REFERENCES outreach_project(id),
    awaiting   TEXT,
    updated_at TEXT NOT NULL
);
