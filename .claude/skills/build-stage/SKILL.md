---
name: build-stage
description: Use when Keane asks to build, continue or finish a stage of the BDBot build checklist (e.g. "/build-stage 3", "do stage 5"). Runs one stage, does only [Agent] items, stops at [Review].
---

# Build one checklist stage

Argument: the stage number ($ARGUMENTS). If none is given, take the first stage in `docs/progress.md` that is not done.

## 1. Load context

1. Read `project.json` (decisions, preferences, open items), then `docs/progress.md` and the stage section in `docs/BDBot_build_checklist.md`.
2. For every requirement ID in the stage, read its row in `docs/BDBot_v4_requirements.md` (requirement + acceptance criteria).
3. Read the matching paths in `docs/BDBot_v4.1_MVP_workflow.md` for anything user-facing.
4. Load the skills for the areas you touch (`telegram-bot`, `agent-runner`, `outlook-graph`, `storage-sqlite`, `file-outputs`, `testing`).

## 2. Check prerequisites

- List the `[You]` items in this stage and earlier stages that this stage needs. Ask Keane to confirm each is done. Do not continue past an item that needs a secret, sign-in or file you do not have; build what you can with fakes and say what is waiting.

## 3. Plan

Post a short plan: one line per `[Agent]` item, the files you will change, and the tests you will add. Then start (no need to wait unless an item is unclear).

## 4. Build each [Agent] item

For each item, in order:
1. Write the code. Add `# <REQ-ID>` comments where a requirement is implemented.
2. Write or update tests (see `testing` skill). No network, no paid calls, no real email.
3. Run `pytest -q`. Fix until green.
4. Commit: `stage <n>: <item>`.
5. Tick the item in `docs/progress.md` (not in the checklist file).

## 5. Check

- Run the `code-reviewer` subagent on the stage's changes. Fix every "Must fix" item.
- Run the `requirements-checker` subagent for the stage. Fix gaps or list them.

## 6. Hand off

Stop at the first `[Review]` or `[You]` item. Reply to Keane with:
- What was built (files, one line each).
- Test result (`N passed`).
- Exactly what Keane must do or check, as numbered steps with commands.
- Anything not done and why.

Update `docs/progress.md`: stage status, date, open items. Update `project.json` with any decisions, preferences or open items from the session, and one `history` line. Do not start the next stage in the same session.
