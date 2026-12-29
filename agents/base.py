"""Shared runner for the production agents (TR-02 to TR-05, NFR-MAINT-01, NFR-MAINT-02).

Every agent module calls AgentRunner.run(task_name, payload, ...). The task's skill,
tools, model and output schema come from runtime/agents.json (Keane's); no prompt
wording lives in Python. The provider sits behind the Backend protocol and is chosen
by MODEL_PROVIDER in config, so swapping it changes only this folder (NFR-MAINT-02).

The runner:
- checks the answer against runtime/schemas/ and the agent's own Python checks;
- asks once more with the problems listed, then raises AgentError;
- reports every call's model, tokens, cost, duration and stage to `on_usage`
  (the orchestrator saves it in usage_log: NFR-COST-01, NFR-MAINT-01).

Agents never touch Telegram or the database.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import shutil
import tempfile
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

import jsonschema

from config import Config

log = logging.getLogger(__name__)

RUNTIME_DIR = Path(__file__).resolve().parent.parent / "runtime"
TIMEOUT_SECONDS = 300  # a hung call must not block the bot for ever
MAX_ATTEMPTS = 2  # the first answer, then one retry with the problems listed

SEARCH_TOOL = "search_club_knowledge"
CONTEXT_FILE = "CLAUDE.md"  # the shared club context, always in the prompt (FR-KB-01)

Check = Callable[[Any], list[str]]  # returns problems; empty list = fine


class AgentError(Exception):
    """An AI call failed or its answer did not pass the checks (NFR-INT-02).

    `message` is safe to show in Telegram: it never holds secrets or raw output.
    """

    def __init__(self, agent: str, message: str):
        super().__init__(f"{agent}: {message}")
        self.agent = agent
        self.message = message


@dataclass(frozen=True)
class Task:
    name: str
    skill: str
    tools: tuple[str, ...]
    model_key: str  # "main" or "fast"
    schema_path: str | None
    knowledge: bool = False  # may use the club files (runtime/agents.json)


@dataclass(frozen=True)
class Usage:
    """Token use for one model in one call."""

    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float | None = None


@dataclass
class RawResult:
    """What a backend returns for one call."""

    output: Any  # dict for schema tasks, str for plain text
    usage: list[Usage] = field(default_factory=list)
    duration_ms: int | None = None
    error: str | None = None  # set when the service said the call failed
    status: int | None = None  # HTTP status of that failure, if known


Search = Callable[[str, str | None], Awaitable[list[dict]]]  # (query, portfolio)


class Backend(Protocol):
    provider: str

    async def call(
        self,
        task: Task,
        prompt: str,
        model: str,
        schema: dict | None,
        search: Search | None = None,
    ) -> RawResult: ...


class Knowledge(Protocol):
    """The club files, given by the orchestrator (tools/knowledge.py)."""

    async def ready(self) -> bool: ...

    async def files(self) -> set[str]: ...

    async def portfolio_descriptions(self) -> list[dict]: ...

    async def search_club_knowledge(
        self, query: str, portfolio: str | None = None
    ) -> list[dict]: ...


UsageSink = Callable[[dict], None]


def load_tasks(runtime_dir: Path = RUNTIME_DIR) -> dict[str, Task]:
    """The tasks in runtime/agents.json."""
    setup = json.loads((runtime_dir / "agents.json").read_text(encoding="utf-8"))
    raw = setup["tasks"]
    # TR-09: listed under later_tools, or among a task's own tools.
    searchers = set((setup.get("later_tools") or {}).get(SEARCH_TOOL) or ())
    return {
        name: Task(
            name=name,
            skill=spec["skill"],
            tools=tuple(t for t in spec.get("tools") or () if t != SEARCH_TOOL),
            model_key=spec["model"],
            schema_path=spec.get("schema"),
            knowledge=name in searchers or SEARCH_TOOL in (spec.get("tools") or ()),
        )
        for name, spec in raw.items()
    }


def load_schema(path: str | None, runtime_dir: Path = RUNTIME_DIR) -> dict | None:
    if not path:
        return None
    return json.loads((runtime_dir / path).read_text(encoding="utf-8"))


def schema_problems(schema: dict | None, output: Any) -> list[str]:
    """Where the output breaks its schema (at most 5, in plain words)."""
    if schema is None:
        return [] if isinstance(output, str) and output.strip() else ["the answer is empty"]
    validator = jsonschema.Draft202012Validator(schema)
    problems = []
    for err in sorted(validator.iter_errors(output), key=lambda e: list(e.path)):
        where = "/".join(str(p) for p in err.path) or "the answer"
        problems.append(f"{where}: {err.message[:200]}")
    return problems[:5]


def build_prompt(task: Task, payload: dict) -> str:
    """The task text: which skill and task, then the input. Wording lives in runtime/."""
    return (
        f"Use the {task.skill} skill. Task: {task.name}.\n"
        f"Input (JSON):\n{json.dumps(payload, ensure_ascii=False, indent=1)}"
    )


def cited_files(value: Any) -> set[str]:
    """Every club_sources file named anywhere in the input (e.g. the draft being revised)."""
    if isinstance(value, list):
        return set().union(*map(cited_files, value))
    if not isinstance(value, dict):
        return set()
    found = {str(c.get("file", "")).strip() for c in value.get("club_sources") or []}
    return (found - {""}).union(*map(cited_files, value.values()))


def source_problems(output: Any, allowed: set[str]) -> list[str]:
    """FR-KB-02, FR-KB-03: each cited source is the shared context, a club file, or a
    source already in the input."""
    if not isinstance(output, dict):
        return []
    named = {str(s.get("file", "")).strip() for s in output.get("club_sources") or []}
    # A note after the name is fine: "profile.md, Numbers" or "CLAUDE.md (key facts)".
    known = {
        f
        for f in named
        if any(f == a or f.startswith((f"{a} ", f"{a},", f"{a}:", f"{a}#")) for a in allowed)
    }
    wrong = sorted(named - known)
    return [
        f'club_sources: "{f}" is not a club file. Cite a real one or use a [placeholder]'
        for f in wrong
    ]


def retry_prompt(prompt: str, problems: list[str]) -> str:
    listed = "\n".join(f"- {p}" for p in problems)
    return f"{prompt}\n\nYour previous answer had these problems. Fix them:\n{listed}"


class AgentRunner:
    """Runs one task from runtime/agents.json with checks, one retry and usage logging."""

    def __init__(
        self,
        cfg: Config,
        backend: Backend,
        on_usage: UsageSink,
        runtime_dir: Path = RUNTIME_DIR,
        knowledge: Knowledge | None = None,
    ):
        self.cfg = cfg
        self.backend = backend
        self.knowledge = knowledge
        self.on_usage = on_usage
        self.runtime_dir = runtime_dir
        self.tasks = load_tasks(runtime_dir)

    @property
    def provider(self) -> str:
        return self.backend.provider

    def model_for(self, task: Task) -> str:
        models = {"main": self.cfg.model_main, "fast": self.cfg.model_fast}
        if task.model_key not in models:
            raise AgentError(task.skill, f"unknown model '{task.model_key}' in agents.json")
        return models[task.model_key]

    async def run(
        self,
        task_name: str,
        payload: dict,
        *,
        project_id: int | None,
        stage: str,
        check: Check | None = None,
    ) -> Any:
        """The checked answer: a dict for schema tasks, a str for plain text tasks."""
        task = self.tasks.get(task_name)
        if task is None:
            raise AgentError(task_name, "this task is not in runtime/agents.json")
        schema = load_schema(task.schema_path, self.runtime_dir)
        model = self.model_for(task)
        search, sources = None, {CONTEXT_FILE} | cited_files(payload)
        if self.knowledge is not None and task.knowledge:
            descriptions = await self.knowledge.portfolio_descriptions()  # FR-KB-01
            payload = {**payload, "portfolio_descriptions": descriptions}
            sources |= await self.knowledge.files()
            if await self.knowledge.ready():
                search = self.knowledge.search_club_knowledge  # FR-KB-02
        base = build_prompt(task, payload)
        prompt = base
        problems: list[str] = []
        for attempt in range(1, MAX_ATTEMPTS + 1):
            raw = await self._call(task, prompt, model, schema, search)
            self._log_usage(task, raw, model, project_id, stage)
            if raw.error:  # NFR-INT-02: the service failed; asking again rarely helps
                log.warning("%s failed: %s", task.name, raw.error)
                raise AgentError(task.skill, service_message(raw.status))
            output = _parse(raw.output, schema)
            problems = schema_problems(schema, output)
            if not problems:
                problems = source_problems(output, sources)
                problems += check(output) if check is not None else []
            if not problems:
                return output
            log.warning("%s answer %d had problems: %s", task.name, attempt, problems)
            prompt = retry_prompt(base, problems)
        raise AgentError(task.skill, "the answer did not pass the checks: " + "; ".join(problems))

    async def _call(
        self, task: Task, prompt: str, model: str, schema: dict | None, search: Search | None
    ) -> RawResult:
        try:
            return await asyncio.wait_for(
                self.backend.call(task, prompt, model, schema, search), timeout=TIMEOUT_SECONDS
            )
        except AgentError:
            raise
        except TimeoutError:
            raise AgentError(task.skill, "the AI service took too long to answer") from None
        except Exception as exc:  # noqa: BLE001 (network, CLI or API problems: all are AgentError)
            # The name only: a CLI error can carry its stderr, which must not reach the log.
            log.warning("%s call failed: %s", task.name, type(exc).__name__)
            raise AgentError(task.skill, "could not reach the AI service") from None

    def _log_usage(
        self, task: Task, raw: RawResult, model: str, project_id: int | None, stage: str
    ) -> None:
        rows = raw.usage or [Usage(model=model)]
        for i, u in enumerate(rows):
            record = {
                "agent": task.skill,
                "provider": self.provider,
                "model": u.model,
                "input_tokens": u.input_tokens,
                "output_tokens": u.output_tokens,
                "cost_usd": u.cost_usd,
                "duration_ms": raw.duration_ms if i == 0 else None,  # one call, one duration
                "project_id": project_id,
                "stage": stage,
            }
            try:
                self.on_usage(record)
            except Exception:  # a logging failure must not lose the answer
                log.exception("could not save usage for %s", task.name)


def _parse(output: Any, schema: dict | None) -> Any:
    """Schema tasks sometimes come back as JSON text; turn it into a dict."""
    if schema is not None and isinstance(output, str):
        text = output.strip()
        if text.startswith("```"):
            text = text.strip("`").removeprefix("json").strip()
        try:
            return json.loads(text)
        except ValueError:
            return output
    return output


# --- Claude Agent SDK backend (TR-02, TR-05) ---


class ClaudeSdkBackend:
    """Runs a task with the Claude Agent SDK.

    Each call runs in a fresh temporary copy of runtime/, so only Keane's runtime
    CLAUDE.md and skills can load, never the repo root's coding setup (which a run
    inside the repo would pick up from the parent folder).
    """

    provider = "claude"
    # Only Keane's setup is copied (a knowledge base added to runtime/ later stays out).
    COPY = ("CLAUDE.md", "agents.json", ".claude", "schemas")
    # The agent's CLI gets the API key but none of the bot's other secrets.
    HIDDEN_ENV = (
        "TELEGRAM_BOT_TOKEN",
        "TOKEN_ENCRYPTION_KEY",
        "GMAIL_APP_PASSWORD",
        "MS_CLIENT_ID",
        "MS_TENANT_ID",
        "VOYAGE_API_KEY",
    )

    def __init__(self, cfg: Config, runtime_dir: Path = RUNTIME_DIR):
        self.cfg = cfg
        self.runtime_dir = runtime_dir

    def options(
        self,
        task: Task,
        model: str,
        schema: dict | None,
        cwd: Path,
        search: Search | None = None,
    ) -> Any:
        from claude_agent_sdk import ClaudeAgentOptions

        return ClaudeAgentOptions(
            cwd=str(cwd),
            setting_sources=["project"],  # cwd's .claude/ and CLAUDE.md only
            skills=[task.skill],
            tools=[*task.tools, "Skill"],  # the only tools that exist for this call
            allowed_tools=[*task.tools, *([f"mcp__club__{SEARCH_TOOL}"] if search else [])],
            mcp_servers={"club": club_server(search)} if search else {},
            strict_mcp_config=True,  # only the server above, never one from a settings file
            disallowed_tools=["Bash", "Write", "Edit", "NotebookEdit"],
            permission_mode="dontAsk",
            model=model,
            max_turns=self.cfg.agent_max_turns,
            output_format=(
                {"type": "json_schema", "schema": cli_schema(schema)} if schema else None
            ),
            env={
                **{name: "" for name in self.HIDDEN_ENV},
                "ANTHROPIC_API_KEY": self.cfg.anthropic_api_key,
            },
        )

    async def call(
        self,
        task: Task,
        prompt: str,
        model: str,
        schema: dict | None,
        search: Search | None = None,
    ) -> RawResult:
        from claude_agent_sdk import ResultError, ResultMessage, query

        result = RawResult(output=None, error="no result message")
        with tempfile.TemporaryDirectory(prefix="bdbot-runtime-") as tmp:
            cwd = Path(tmp) / "runtime"
            cwd.mkdir()
            for name in self.COPY:
                src = self.runtime_dir / name
                if src.is_dir():
                    shutil.copytree(src, cwd / name)
                elif src.is_file():
                    shutil.copy2(src, cwd / name)
            options = self.options(task, model, schema, cwd, search)
            # Read the stream to its end and close it, so the CLI process always stops.
            async with contextlib.aclosing(query(prompt=prompt, options=options)) as stream:
                # After a failed result the SDK also raises ResultError; the result says why.
                with contextlib.suppress(ResultError):
                    async for msg in stream:
                        if isinstance(msg, ResultMessage):
                            result = result_from_message(msg, model, schema)
        return result


async def search_answer(search: Search, args: dict) -> dict:
    """The tool's answer for the agent. A failed search never stops the draft (FR-KB-03)."""
    try:
        hits = await search(str(args.get("query") or ""), args.get("portfolio") or None)
    except Exception as exc:  # noqa: BLE001 (network, key, index: all mean "no facts found")
        log.warning("club search failed: %s: %s", type(exc).__name__, exc)
        text = "The search failed. Use a [placeholder] for any club fact you do not have."
        return {"content": [{"type": "text", "text": text}], "is_error": True}
    log.info("club search: %d result(s)", len(hits))
    text = json.dumps(hits, ensure_ascii=False, indent=1) if hits else "Nothing found."
    return {"content": [{"type": "text", "text": text}]}


def club_server(search: Search) -> Any:
    """search_club_knowledge(query, portfolio?) as an in-process tool (TR-09)."""
    from claude_agent_sdk import create_sdk_mcp_server, tool

    from agents.matcher import PORTFOLIOS  # here, because matcher imports this module

    @tool(
        SEARCH_TOOL,
        "Search the club's own files. Each result has its text and its source file.",
        {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "What to look for"},
                "portfolio": {
                    "type": "string",
                    "enum": list(PORTFOLIOS),
                    "description": "Optional: one portfolio's exact name",
                },
            },
            "required": ["query"],
        },
    )
    async def run(args: dict) -> dict:
        return await search_answer(search, args)

    return create_sdk_mcp_server("club", tools=[run])


def service_message(status: int | None) -> str:
    """What went wrong at the AI service, in plain words with what to do next (NFR-INT-02)."""
    if status in (401, 403):
        return (
            "the Claude API key was not accepted. Check ANTHROPIC_API_KEY in .env, "
            "then run: docker compose up -d"
        )
    if status in (429, 529):
        return "the AI service is busy or your usage limit is reached. Wait a few minutes"
    return "the AI service returned an error" + (f" ({status})" if status else "")


def cli_schema(schema: dict) -> dict:
    """The schema without "$schema": the agent CLI stops on the 2020-12 draft URL.
    The runner still checks the answer against the full schema."""
    return {key: value for key, value in schema.items() if key != "$schema"}


def result_from_message(msg: Any, model: str, schema: dict | None) -> RawResult:
    """Turn the SDK's ResultMessage into a RawResult (model_usage covers subagents)."""
    usage = [
        Usage(
            model=name,
            input_tokens=int(u.get("inputTokens", 0))
            + int(u.get("cacheReadInputTokens", 0))
            + int(u.get("cacheCreationInputTokens", 0)),
            output_tokens=int(u.get("outputTokens", 0)),
            cost_usd=u.get("costUSD"),
        )
        for name, u in (msg.model_usage or {}).items()
    ]
    if not usage:
        total = msg.usage or {}
        usage = [
            Usage(
                model=model,
                input_tokens=int(total.get("input_tokens", 0)),
                output_tokens=int(total.get("output_tokens", 0)),
                cost_usd=msg.total_cost_usd,
            )
        ]
    if msg.is_error:
        status = getattr(msg, "api_error_status", None)
        detail = f"API error {status}" if status else msg.subtype or "error"
        return RawResult(
            output=None, usage=usage, duration_ms=msg.duration_ms, error=detail, status=status
        )
    output = msg.structured_output if schema is not None else msg.result
    if schema is not None and output is None:
        output = msg.result  # JSON as text; parsed by the runner
    return RawResult(output=output, usage=usage, duration_ms=msg.duration_ms)


BACKENDS: dict[str, Callable[[Config], Backend]] = {"claude": ClaudeSdkBackend}


def make_backend(cfg: Config) -> Backend:
    """The backend for MODEL_PROVIDER (NFR-MAINT-02)."""
    try:
        return BACKENDS[cfg.model_provider](cfg)
    except KeyError:
        raise AgentError("runner", f"no backend for MODEL_PROVIDER={cfg.model_provider}") from None
