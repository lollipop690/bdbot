-- 003: flow state for the stage buttons (Stage 5) and the status log.

-- A choice waiting for a button or text, as JSON: e.g. the company before a duplicate
-- warning, or the email a Refine comment is for. Cleared when the step ends.
ALTER TABLE chat_state ADD COLUMN pending TEXT;

-- What a draft was made from, as JSON (e.g. {"brief": 2, "to_name": "Jamie"} or
-- {"input": "<their question>"}), so Back reuses it or makes a new version (FR-NAV-02, 03).
ALTER TABLE email ADD COLUMN based_on TEXT;

-- NFR-SEC-04: every status change, with member and time; insert-only.
CREATE TABLE status_log (
    id         INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES outreach_project(id),
    changed_by INTEGER NOT NULL REFERENCES user(telegram_id),
    old_status TEXT NOT NULL,
    new_status TEXT NOT NULL,
    changed_at TEXT NOT NULL
);
CREATE TRIGGER status_log_no_update BEFORE UPDATE ON status_log
BEGIN SELECT RAISE(ABORT, 'status_log is insert-only'); END;
CREATE TRIGGER status_log_no_delete BEFORE DELETE ON status_log
BEGIN SELECT RAISE(ABORT, 'status_log is insert-only'); END;
