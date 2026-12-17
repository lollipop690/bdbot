---
name: testing
description: Use when writing or running BDBot tests — pytest layout, fakes for Claude agents, mocks for Microsoft Graph and Telegram, fixtures, and the rule of no network or paid calls.
---

# Testing

## Setup

`requirements-dev.txt`: `pytest`, `pytest-asyncio`, `responses`, `freezegun`, `pypdf`, `ruff`.
`pytest.ini` / `pyproject.toml`: `asyncio_mode = auto`, `testpaths = tests`, marker `live`.

## Rules

- No network, no real Telegram, no real Graph, no paid Claude calls in `pytest`. A test that needs any of these gets `@pytest.mark.live` and is skipped unless `BDBOT_LIVE=1` (Keane runs those).
- Each test uses its own temp DB (`tmp_path`) and temp `data/` folder.
- Test the orchestrator directly; it holds the logic. Keep handler tests few and simple.

## Fakes and mocks

- Claude, agent code: `FakeBackend(*answers)` from `tests/agents/test_base.py` stands in for the provider behind `AgentRunner`; it returns answers in order and records prompts. Fixtures per task are in `tests/fixtures/agents/<task>.json` and must pass their `runtime/schemas/` schema.
- Claude, orchestrator and flow: the `agents` fixture is `SampleAgents` (counted calls) from `agents/samples.py`; make a method raise `agents.base.AgentError` to test the AI error path (NFR-INT-02).
- Graph: `responses` library, fixtures in `tests/fixtures/graph/` (create message, send 202, conversation messages, 401, 429, consent error).
- Telegram: build `Update`/`CallbackQuery` objects with `MagicMock`/`AsyncMock`; assert on `reply_text` / `edit_message_text` calls and keyboard labels.
- Time: `freezegun` for the 7-day reminder and 15-minute checks.

## What every stage must test

- The happy path of each [Agent] item.
- At least one failure per requirement that has one (allowlist refusal, duplicate warning, Outlook not connected, AI error, expired sign-in, sending limit).
- Requirement ID in the test name or docstring, e.g. `test_dup_warning_on_select__FR_DUP_01`.

## Run

```bash
pytest -q                 # all offline tests
pytest -q -k FR_DUP       # one requirement
BDBOT_LIVE=1 pytest -m live   # Keane only
ruff check .
```
