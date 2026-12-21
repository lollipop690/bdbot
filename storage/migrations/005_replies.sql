-- 005: replies found by the 15-minute check, and reminders shown by the daily job (Stage 8).

-- One row per message from the company (FR-TRK-02). kind 'bounce': Gmail's own "could not
-- be delivered" message, which is not a reply. notified_at stays empty until Telegram has
-- taken the notice, so a notice is never lost.
CREATE TABLE reply (
    id          INTEGER PRIMARY KEY,
    project_id  INTEGER NOT NULL REFERENCES outreach_project(id),
    message_id  TEXT NOT NULL UNIQUE,
    thread_id   TEXT NOT NULL,
    kind        TEXT NOT NULL CHECK (kind IN ('reply', 'bounce')),
    same_thread INTEGER NOT NULL CHECK (same_thread IN (0, 1)),
    number      INTEGER NOT NULL,  -- Reply 1, 2, ... (0 for a bounce)
    sender      TEXT NOT NULL,
    subject     TEXT NOT NULL,
    body        TEXT NOT NULL,
    received_at TEXT NOT NULL,
    notified_at TEXT
);
CREATE INDEX idx_reply_project ON reply(project_id, received_at);

-- Reminder drafts the daily job has shown the owner (FR-FUP-01): shown once each.
CREATE TABLE reminder_notice (
    email_id INTEGER PRIMARY KEY REFERENCES email(id),
    shown_at TEXT NOT NULL
);
