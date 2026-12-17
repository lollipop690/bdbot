---
name: agent-runner
description: Use when writing the Python code in agents/ that calls the bot's production Claude agents — the shared runner, loading production skills from runtime/, output checks, usage logging, the provider switch and Anthropic SDK fallback, and fakes for tests.
---

# Code that runs the production agents

This skill is about the code only. The production agents' setup lives in `runtime/` and is owned by Keane (read `runtime/README.md`). You may read it; you may not edit it (blocked in settings). If something you need is missing there, stop and ask Keane; use a fixture in tests until then.

## Two separate Claude setups

| | Coding agent (you) | Production agents (the bot) |
|---|---|---|
| Folder | repo root `.claude/`, `CLAUDE.md` | `runtime/CLAUDE.md`, `runtime/agents.json`, `runtime/schemas/`, `runtime/.claude/skills/` (Keane) |
| Loaded by | Claude Code | the bot, through `agents/base.py` |

The bot must never load the root `.claude/` or `CLAUDE.md`.

## What exists (built in Stage 6)

| File | Job |
|---|---|
| `agents/base.py` | `AgentRunner`, `Backend` protocol, `ClaudeSdkBackend`, `make_backend` (by `MODEL_PROVIDER`, NFR-MAINT-02), `AgentError`, `load_tasks`, `load_schema` |
| `agents/<agent>.py` | `prospector`, `researcher`, `matcher`, `writer`, `contact_finder`, `deck_builder`: build the payload, call the runner, Python checks |
| `agents/team.py` | `ClaudeAgents`: the methods the orchestrator calls; same signatures as `agents/samples.py` `SampleAgents` (a test checks this) |
| `orchestrator/ai.py` | `make_agents(cfg, conn)`: builds `ClaudeAgents` and saves each usage record with `data.log_usage` |
| `scripts/try_agent.py` | Keane's live run (paid; asks first) |

## AgentRunner.run(task_name, payload, *, project_id, stage, check=None)

- Task name, skill, tools, model key (`main` → `MODEL_MAIN`, `fast` → `MODEL_FAST`) and schema come from `runtime/agents.json`; never hard-code them.
- Prompt: `Use the <skill> skill. Task: <task>.\nInput (JSON):\n<payload>`. No other prompt wording in Python; payload field names follow the skill's Input section.
- The answer is checked against `runtime/schemas/*.json` (jsonschema) and then `check(output) -> list[str]` (problems). With problems it asks once more with the list appended, then raises `AgentError`. A service error (`is_error`) is not retried.
- Every call (retries too) reports a usage record per model to `on_usage`: agent, provider, model, tokens, cost, duration, project_id, stage (NFR-COST-01, NFR-MAINT-01). Agents never touch the DB or Telegram.
- `AgentError.message` is fixed text, safe for Telegram. Logs get the exception type only (CLI stderr may hold secrets).
- Timeout: `TIMEOUT_SECONDS` (300).

## ClaudeSdkBackend

- Each call runs in a fresh temp copy of `runtime/` with only `CLAUDE.md`, `agents.json`, `.claude/`, `schemas/` (so neither the repo root nor a later knowledge-base folder is loaded or copied).
- Options: `cwd=<copy>`, `setting_sources=["project"]`, `skills=[skill]`, `tools=[*task.tools, "Skill"]`, `allowed_tools=task.tools`, `disallowed_tools=[Bash, Write, Edit, NotebookEdit]`, `permission_mode="dontAsk"`, `max_turns=AGENT_MAX_TURNS`, `output_format={"type": "json_schema", ...}` for schema tasks.
- `env`: `ANTHROPIC_API_KEY` plus the bot's other secrets set to `""` (the CLI inherits the process environment).
- Read the `query()` stream to its end inside `contextlib.aclosing`, so the CLI process always stops.
- `result_from_message`: `model_usage` (camelCase keys, covers subagents) → `Usage` rows; `structured_output` for schema tasks, `result` for text.
- Check the installed SDK (`.venv`, claude-agent-sdk 0.2.x) or https://code.claude.com/docs/en/agent-sdk/python if an option does not match.

## Checks in Python (whatever the prompt says)

| Agent | Check or clean-up |
|---|---|
| Prospector | 5-10 companies, or fewer with a `note` (FR-FIND-01); shown names dropped by loose match (FR-FIND-04) |
| Matcher | all four portfolios exactly once (FR-MAT-01); ranking answers trimmed to 3 sentences (FR-MAT-06) |
| Writer | brief alignment covers the selected portfolios, sorted top first (FR-BRF-01); email names the top portfolio by key word (FR-EML-01); every email has a closing line and is cut after it (FR-GML-09: the sign-off is added by code on send) |
| Contact Finder | no source URL → dropped; email only with `email_source_url` (FR-CON-06); LinkedIn only `linkedin.com/in/...` (FR-CON-05); `already_found` names dropped |
| Deck Builder | numbered 1..n, title first, thank_you last, title/about/thank_you once, agenda minutes = meeting length (FR-PIT-01); edit keeps the same slide numbers (FR-PIT-02) |

On `AgentError` the orchestrator keeps the project at its stage and shows the error with Retry (`orchestrator/flow.py ai_failed`, NFR-INT-02). Code that calls agents outside `flow.py` (Stage 8 jobs) must catch `AgentError` too.

## Swapping the provider (NFR-MAINT-02, TR-16)

Add a backend class with `provider` and `async call(task, prompt, model, schema) -> RawResult` to `BACKENDS` in `agents/base.py`, and its name to `MODEL_PROVIDERS` in `config.py`. If the Agent SDK does not run on the Pi (arm64), the fallback is an `anthropic` SDK backend (Messages API, server web search tool) reading the same `runtime/` files. Nothing outside `agents/` changes.

## Tests

- `tests/agents/test_base.py`: `FakeBackend(*answers)` returns answers in order and records prompts; `make_cfg()` builds a Config. Covers retry, errors, usage records, SDK options, the runtime copy.
- `tests/agents/test_agents.py`: one fixture per task in `tests/fixtures/agents/<task>.json` (`ranking_question.txt` for plain text), each validated against its schema; one test per Python check.
- Orchestrator tests use `SampleAgents` (`tests/orchestrator/conftest.py`); `test_ai_errors.py` makes methods raise `AgentError`.
- When Keane changes a schema in `runtime/`, update the matching fixture, sample output and check.
- Real calls only through `scripts/try_agent.py`, which asks Keane first.
