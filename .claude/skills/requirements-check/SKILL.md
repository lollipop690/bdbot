---
name: requirements-check
description: Use when checking that code covers the requirements for a stage or a requirement ID (BR/FR/NFR/TR), or when updating the coverage table in docs/progress.md.
---

# Requirements coverage check

1. Collect the IDs: from the stage section of `docs/BDBot_build_checklist.md`, or the IDs Keane names.
2. For each ID, read its requirement and acceptance criteria in `docs/BDBot_v4_requirements.md`.
3. Find the code: `grep -rn "<ID>" --include=*.py .` (code comments) and the tests (`tests/`, test names contain the ID with `_` for `-`).
4. Mark each ID:
   - **Covered**: code + a test for each acceptance criterion (or a listed manual `[You]` test for things like real email).
   - **Partial**: code exists but a criterion or failure case has no test.
   - **Missing**: no code.
   - **Differs**: code does something the requirement or `docs/BDBot_v4.1_MVP_workflow.md` does not say. Quote both.
5. Update the "Requirement coverage" table in `docs/progress.md`: `ID | status | code file | test | note`.
6. Report Partial, Missing and Differs items first, with the smallest fix for each.

Do not change the requirements document. If a requirement looks wrong, list it under "Questions for Keane" in `docs/progress.md`.
