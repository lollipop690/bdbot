"""Live agent test for Keane (Stage 6 [Review]): runs the REAL production agents.

Every run makes paid Claude calls with the ANTHROPIC_API_KEY in .env. It shows what
it will run and asks first. Never run by pytest.

    python scripts/try_agent.py find "<criteria>"
        Prospector only: 5-10 companies for the criteria.

    python scripts/try_agent.py company "<company name>" [website]
        Researcher, Matcher, Writer (brief and outreach email), Contact Finder and
        Deck Builder for one company, in order: 6 calls. The top-scoring portfolio is
        selected, as in the bot.

Each answer is printed as JSON, followed by the tokens, cost and time per call.
Nothing is saved in the bot's database; no email is sent. Read the answers, then
change the skills in runtime/ if needed.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agents.base import AgentError, AgentRunner, make_backend
from agents.team import ClaudeAgents
from config import Config, ConfigError, load_config

USAGE = __doc__


def show(title: str, value) -> None:
    print(f"\n=== {title} ===")
    print(value if isinstance(value, str) else json.dumps(value, indent=2, ensure_ascii=False))


async def run_find(agents: ClaudeAgents, criteria: str) -> None:
    show("Prospector", await agents.find_companies(0, criteria, []))


async def run_company(agents: ClaudeAgents, company: str, website: str | None) -> None:
    profile = await agents.research_company(0, company, website, None)
    show("Researcher", profile)
    ranking = await agents.match_portfolios(0, profile)
    show("Matcher", ranking)
    top = max(ranking["scores"], key=lambda s: s["score"])["portfolio"]
    brief = await agents.write_brief(0, profile, ranking, [top])
    show(f"Writer: brief ({top})", brief)
    contacts = await agents.find_contacts(0, company, None, profile, [top], [])
    show("Contact Finder", contacts)
    email = await agents.write_outreach(0, profile, brief, [top], None, [], ranking)
    show("Writer: outreach email", email)
    deck = await agents.build_deck(0, profile, brief, [top], email)
    show("Deck Builder", deck)


def plan(args: list[str]) -> tuple[str, int] | None:
    """What will run and how many paid calls, or None if the arguments are wrong."""
    if len(args) == 2 and args[0] == "find":
        return f'Prospector for "{args[1]}"', 1
    if len(args) in (2, 3) and args[0] == "company":
        return f'all six agents for "{args[1]}"', 6
    return None


def main(argv: list[str], ask=input, cfg: Config | None = None, backend=None) -> int:
    what = plan(argv)
    if what is None:
        print(USAGE)
        return 2
    try:
        cfg = cfg or load_config()
    except ConfigError as err:
        print(f"Settings problem: {err}")
        return 1
    label, calls = what
    print(f"This runs {label}: {calls} paid Claude call(s) or more (one retry each if an")
    print(f"answer fails its checks). Models: {cfg.model_main} and {cfg.model_fast}.")
    if ask("Type yes to go on: ").strip().lower() != "yes":
        print("Stopped. Nothing was run.")
        return 1

    usage: list[dict] = []
    runner = AgentRunner(cfg, backend or make_backend(cfg), usage.append)
    agents = ClaudeAgents(runner)
    try:
        if argv[0] == "find":
            asyncio.run(run_find(agents, argv[1]))
        else:
            asyncio.run(run_company(agents, argv[1], argv[2] if len(argv) > 2 else None))
    except AgentError as err:
        print(f"\nThe {err.agent} agent failed: {err.message}")
        return 1
    finally:
        print("\n=== Usage ===")
        for u in usage:
            cost = f"${u['cost_usd']:.4f}" if u["cost_usd"] is not None else "?"
            secs = f"{u['duration_ms'] / 1000:.0f}s" if u["duration_ms"] else ""
            print(
                f"{u['agent']:15} {u['model']:22} in {u['input_tokens']:>7} "
                f"out {u['output_tokens']:>6} {cost:>9} {secs}"
            )
        total = sum(u["cost_usd"] or 0 for u in usage)
        print(f"Total: ${total:.4f} over {len(usage)} model use(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
