---
name: agent-runner
description: Use when writing the Python code in agents/ that calls the bot's production Claude agents — the shared runner, loading production skills from runtime/, output checks, usage logging, the Anthropic SDK fallback, and fakes for tests.
---

# Code that runs the production agents

This skill is about the code only. The production agents' setup lives in `runtime/` and is owned by Keane (read `runtime/README.md`). You may read it; you may not edit it (blocked in settings). If something you need is missing there, stop and ask Keane; use a fixture in tests until then.

## Two separate Claude setups

| | Coding agent (you) | Production agents (the bot) |
|---|---|---|
| Folder | repo root `.claude/`, `CLAUDE.md` | `runtime/CLAUDE.md`, `runtime/agents.json`, `runtime/schemas/`, `runtime/.claude/skills/` (Keane) |
| Loaded by | Claude Code | the bot, through `agents/base.py` |

The bot must never load the root `.claude/` or `CLAUDE.md`. Point the SDK at `runtime/` and load only that folder's project settings.

## Shared runner: `agents/base.py`

Every agent module calls one function, so the SDK can be swapped (TR-16) and faked in tests. Check the current API at https://code.claude.com/docs/en/agent-sdk/python if something does not match.

```python
from claude_agent_sdk import query, ClaudeAgentOptions, ResultMessage

RUNTIME_DIR = Path(__file__).resolve().parent.parent / "runtime"

TASKS = json.loads((RUNTIME_DIR / "agents.json").read_text())["tasks"]

async def run_agent(task_name: str, payload: dict, *, project_id: int | None = None) -> dict:
    spec = TASKS[task_name]                       # skill, tools, model key, schema path
    schema = load_schema(spec["schema"])          # None for plain text tasks
    model = cfg.MODELS[spec["model"]]             # "main" -> MODEL_MAIN, "fast" -> MODEL_FAST
    tools = spec["tools"]
    name = spec["skill"]
    task = f"Use the {name} skill. Task: {task_name}.\nInput (JSON):\n{json.dumps(payload, ensure_ascii=False)}"
    options = ClaudeAgentOptions(
        cwd=str(RUNTIME_DIR),
        setting_sources=["project"],              # runtime/ only, never the repo root
        model=model,
        allowed_tools=[*tools, "Skill"],
        disallowed_tools=["Bash", "Write", "Edit"],
        permission_mode="dontAsk",
        max_turns=cfg.AGENT_MAX_TURNS,
        output_format={"type": "json_schema", "schema": schema} if schema else None,
    )
    async for msg in query(prompt=task, options=options):
        if isinstance(msg, ResultMessage):
            log_usage(project_id, name, model, msg)   # NFR-COST-01
            if msg.is_error:
                raise AgentError(name, msg.result)
            return msg.structured_output if schema else {"text": msg.result}
    raise AgentError(name, "no result")
```

- Each agent module (`prospector.py`, `researcher.py`, `matcher.py`, `contact_finder.py`, `writer.py`, `deck_builder.py`) only builds the input `payload` from project data (field names as in the skill's Input section), calls `run_agent(task_name, payload)`, checks the result and returns it. No prompt wording in Python.
- Task names, tools, model and schema come from `runtime/agents.json`; never hard-code them.
- Validate results against `runtime/schemas/*.json` with `jsonschema` as well, in case the SDK returns text.
- Log `ResultMessage.model_usage` (covers subagents), `total_cost_usd` and `duration_ms` to `usage_log`.
- On `AgentError` or a failed check, the orchestrator keeps the project at its stage and shows Retry (NFR-INT-02).

## Checks in Python

Check what the requirements fix, whatever the prompt says: 5-10 companies (FR-FIND-01), no company already shown (FR-FIND-04), 4 portfolio scores 0-100 and the 50% rule (FR-MAT), no email address on a contact without a source URL (FR-CON-05). One retry with the error text, then raise `AgentError`.

## Fallback (TR-16)

If the Agent SDK does not run on the Pi (arm64), reimplement `run_agent` with the `anthropic` SDK (Messages API, server web search tool, same logging). It must read the same `runtime/` files. Nothing outside `agents/base.py` changes.

## Tests

Patch `agents.base.run_agent` with a fake that returns `tests/fixtures/agents/<agent>.json`. Test that the root `.claude/` is never passed (`cwd` is `runtime/`, `setting_sources == ["project"]`), that every task in `agents.json` has an existing skill and a schema that parses, and that each fixture passes its schema. Real calls only through `scripts/try_agent.py <agent>`, which asks Keane first.
