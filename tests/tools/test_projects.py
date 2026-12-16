"""Create, get and list projects (FR-MENU-02, FR-MENU-04, FR-MENU-06)."""

from __future__ import annotations

import pytest

from tools.data import create_project, ensure_user, get_project, list_projects

OWNER, OTHER = 111, 222


def test_create_project_defaults__FR_MENU_02(conn):
    p = create_project(conn, "  AI   Infra Q1 ", OWNER, "Keane")
    assert p.name == "AI Infra Q1"
    assert (p.owner_id, p.owner_name) == (OWNER, "Keane")
    assert p.company is None and p.company_key is None
    assert (p.stage, p.thread_state, p.status) == ("draft", "none", "none")
    assert p.is_duplicate is False
    assert (p.portfolios, p.to, p.cc, p.reminder_count) == ([], [], [], 0)
    assert p.created_at.endswith("+00:00")
    assert get_project(conn, p.id) == p


def test_same_name_makes_second_project__FR_MENU_02(conn):
    a = create_project(conn, "AI Infra Q1", OWNER, "Keane")
    b = create_project(conn, "AI Infra Q1", OWNER, "Keane")
    assert a.id != b.id
    assert len(list_projects(conn)) == 2


def test_empty_name_rejected(conn):
    with pytest.raises(ValueError):
        create_project(conn, "   ", OWNER, "Keane")


def test_get_missing_project(conn):
    assert get_project(conn, 42) is None


def test_list_newest_first_with_limit__FR_MENU_04(conn):
    for i in range(10):
        create_project(conn, f"P{i}", OWNER, "Keane")
    names = [p.name for p in list_projects(conn, limit=8)]
    assert names == [f"P{i}" for i in range(9, 1, -1)]


def test_list_by_owner__FR_MENU_06(conn):
    create_project(conn, "Mine", OWNER, "Keane")
    create_project(conn, "Theirs", OTHER, "Sam")
    assert [p.name for p in list_projects(conn, owner_id=OWNER)] == ["Mine"]
    assert {p.owner_name for p in list_projects(conn)} == {"Keane", "Sam"}


def test_list_empty__FR_MENU_06(conn):
    assert list_projects(conn, owner_id=OWNER) == []


def test_user_name_updates(conn):
    create_project(conn, "P", OWNER, "Keane")
    ensure_user(conn, OWNER, "Keane L")
    assert list_projects(conn)[0].owner_name == "Keane L"
