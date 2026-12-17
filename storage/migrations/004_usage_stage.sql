-- 004: the stage of each AI call (NFR-MAINT-01: project, stage, model, tokens, duration).
-- Older rows keep NULL. usage_log stays insert-only (its triggers are unchanged).
ALTER TABLE usage_log ADD COLUMN stage TEXT;
