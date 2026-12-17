"""Builds the production agents and saves their token use (NFR-COST-01, NFR-MAINT-01).

The provider comes from MODEL_PROVIDER (NFR-MAINT-02); only agents/ knows how it is
called. Agents never touch the database: they report usage here and this saves it.
"""

from __future__ import annotations

import sqlite3

from agents.base import AgentRunner, make_backend
from agents.team import ClaudeAgents
from config import Config
from tools import data


def make_agents(cfg: Config, conn: sqlite3.Connection) -> ClaudeAgents:
    def save_usage(record: dict) -> None:
        data.log_usage(conn, **record)

    return ClaudeAgents(AgentRunner(cfg, make_backend(cfg), save_usage))
