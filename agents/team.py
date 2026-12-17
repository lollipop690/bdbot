"""ClaudeAgents: the production agents behind the same methods as SampleAgents.

The orchestrator calls these; each method hands over to one agent module, which
builds the input, runs the task through the shared runner and checks the answer.
"""

from __future__ import annotations

from collections.abc import Iterable

from agents import contact_finder, deck_builder, matcher, prospector, researcher, writer
from agents.base import AgentRunner


class ClaudeAgents:
    def __init__(self, runner: AgentRunner):
        self.runner = runner

    @property
    def provider(self) -> str:
        return self.runner.provider

    async def find_companies(
        self,
        project_id: int,
        criteria: str,
        exclude: list[str],
        previous_projects: Iterable[str] = (),
    ) -> dict:
        return await prospector.find_companies(
            self.runner, project_id, criteria, exclude, previous_projects
        )

    async def research_company(
        self,
        project_id: int,
        company: str,
        website: str | None = None,
        criteria: str | None = None,
    ) -> dict:
        return await researcher.research_company(
            self.runner, project_id, company, website, criteria
        )

    async def match_portfolios(self, project_id: int, profile: dict) -> dict:
        return await matcher.match_portfolios(self.runner, project_id, profile)

    async def ranking_question(
        self, project_id: int, question: str, ranking: dict, profile: dict | None = None
    ) -> str:
        return await matcher.ranking_question(self.runner, project_id, question, ranking, profile)

    async def write_brief(
        self, project_id: int, profile: dict, ranking: dict, portfolios: list[str]
    ) -> dict:
        return await writer.write_brief(self.runner, project_id, profile, ranking, portfolios)

    async def find_contacts(
        self,
        project_id: int,
        company: str,
        focus: str | None,
        profile: dict | None = None,
        portfolios: Iterable[str] = (),
        already_found: Iterable[str] = (),
    ) -> dict:
        return await contact_finder.find_contacts(
            self.runner, project_id, company, focus, profile, portfolios, already_found
        )

    async def write_outreach(
        self,
        project_id: int,
        profile: dict,
        brief: dict,
        portfolios: list[str],
        to_name: str | None,
        cc: Iterable[str] = (),
        ranking: dict | None = None,
    ) -> dict:
        return await writer.write_outreach(
            self.runner, project_id, profile, brief, portfolios, to_name, cc, ranking
        )

    async def revise_email(self, project_id: int, email: dict, comment: str) -> dict:
        return await writer.revise_email(self.runner, project_id, email, comment)

    async def write_reminder(
        self,
        project_id: int,
        company: str,
        original: dict,
        number: int,
        thread: list[dict] | None = None,
    ) -> dict:
        return await writer.write_reminder(
            self.runner, project_id, company, original, number, thread
        )

    async def write_thank_you(
        self, project_id: int, company: str, reason: str, thread: list[dict] | None = None
    ) -> dict:
        return await writer.write_thank_you(self.runner, project_id, company, reason, thread)

    async def write_answer(
        self, project_id: int, company: str, question: str, thread: list[dict] | None = None
    ) -> dict:
        return await writer.write_answer(self.runner, project_id, company, question, thread)

    async def build_deck(
        self,
        project_id: int,
        profile: dict,
        brief: dict,
        portfolios: list[str],
        email_sent: dict | None = None,
    ) -> dict:
        return await deck_builder.build_deck(
            self.runner, project_id, profile, brief, portfolios, email_sent
        )

    async def edit_deck(self, project_id: int, deck: dict, request: str, slides: list[int]) -> dict:
        return await deck_builder.edit_deck(self.runner, project_id, deck, request, slides)
