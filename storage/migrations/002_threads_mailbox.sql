-- 002: several mail threads per project, and the mailbox connection state.

-- A project can have several threads (FR-GML-07): the thread of the outreach email
-- ('sent') and separate emails from the company ('linked'). Not related sets unlinked = 1;
-- rows are kept so that thread is never reported again.
CREATE TABLE project_thread (
    project_id INTEGER NOT NULL REFERENCES outreach_project(id),
    thread_id  TEXT NOT NULL,
    added_how  TEXT NOT NULL CHECK (added_how IN ('sent', 'linked')),
    added_at   TEXT NOT NULL,
    unlinked   INTEGER NOT NULL DEFAULT 0 CHECK (unlinked IN (0, 1)),
    PRIMARY KEY (project_id, thread_id)
);

-- Which thread each reported reply came in, for follow-ups (FR-GML-08).
ALTER TABLE seen_message ADD COLUMN thread_id TEXT;
CREATE INDEX idx_seen_project ON seen_message(project_id, received_at);

-- The connected mailbox (one row). state: connected, disconnected (by Disconnect),
-- rejected (login refused: Reconnect needed, FR-GML-04). No secrets are stored here.
CREATE TABLE mailbox (
    id         INTEGER PRIMARY KEY CHECK (id = 1),
    provider   TEXT NOT NULL,
    address    TEXT NOT NULL,
    state      TEXT NOT NULL CHECK (state IN ('connected', 'disconnected', 'rejected')),
    checked_at TEXT NOT NULL,
    notified   INTEGER NOT NULL DEFAULT 0 CHECK (notified IN (0, 1))  -- Reconnect message sent
);
