---
name: session-journal
description: Use at the end of a BDBot coding session, when Keane says he wants to end here for today, stop for now, or that this is the end of the session. Writes a learning-journal summary of the session into "Session Summary Learning Journal/" and commits it.
---

# Session learning journal

Keane keeps a learning journal of the build so he can look back and learn from it. At the end of every session, write one summary file. Do this only when Keane says the session is ending (for example "let's end here for today", "that's it for today", "end of session"). Do not write one mid-session unless he asks.

## 1. File name and place

- Folder: `Session Summary Learning Journal/` at the repo root. Create it if missing.
- Name: `<YYYY-MM-DD_HHMM>_session_<x>.md`
  - Timestamp: local time when the session ends (`date '+%Y-%m-%d_%H%M'`).
  - `x`: number of `*_session_*.md` files already in the folder, plus 1. Count them; do not guess.
- Never edit or overwrite an earlier journal file. A correction goes in the new file.

## 2. Gather what happened

- Read this conversation from the start of the session (or the session summary if the context was compacted).
- Read `git log` for the session's commits, `docs/progress.md` and the `history` lines in `project.json` dated in this session.
- Write only what actually happened. If something was planned but not done, say so.

## 3. Write the file

Use this layout. Plain, short sentences. Write for Keane learning later, so explain *why*, not only *what*.

```markdown
# Session <x>: <short title>

**Date:** <YYYY-MM-DD HH:MM> (Singapore time) · **Stage(s):** <n> · **Branch:** <branch>

## Summary
Two to four sentences: where the project was at the start and where it is now.

## What we did
Numbered list in order. Each item: what was done and why.

## Decisions made
Table: Decision | Options considered | Why this one.

## Concepts learned
One short section per idea that came up (for example a tool, a pattern or a rule). Explain it in plain words and how BDBot uses it. Link to the file where it lives.

## Problems and fixes
What went wrong, what caused it, how it was fixed. Include test failures and review findings.

## Commands used
The useful commands with one line each on what they do.

## Files added or changed
Table: File | What it is for.

## Open items and next steps
What is waiting, who does it, and what the next session starts with.
```

## 4. Safety (the repo is public)

- Never write secret values, tokens, keys, Telegram IDs, email addresses or anything from `.env` or `data/`. Name the setting (`TELEGRAM_BOT_TOKEN`), never its value.
- No personal details beyond what is already in `CLAUDE.md`.
- Before committing, scan the new file: `grep -nEi "sk-|token=|secret=|@gmail|@e.ntu" "<file>"` must find nothing that is a real value.

## 5. Commit, then ask about pushing

1. `git add "Session Summary Learning Journal/<file>"` and commit: `journal: session <x> summary`.
2. Keane allows journal files in the remote repo, but CLAUDE.md says never push without asking. Ask once: "Push this branch to GitHub?" Push only after he says yes.
3. Update `project.json` (one `history` line) as usual.
4. In the reply, give the file path and a three-line summary of the session.
