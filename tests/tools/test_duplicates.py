"""Duplicate company check (FR-DUP-01, FR-DUP-03)."""

from __future__ import annotations

import pytest

from tools.data import (
    company_key,
    create_project,
    find_duplicates,
    linked_projects,
    set_company,
)

OWNER = 111


@pytest.mark.parametrize(
    ("raw", "key"),
    [
        ("GXS Bank Pte. Ltd.", "gxs bank"),
        ("gxs bank", "gxs bank"),
        ("  GXS   BANK  ", "gxs bank"),
        ("DBS Group Holdings Ltd", "dbs"),
        ("Equinix, Inc.", "equinix"),
        ("Grab Holdings Inc", "grab"),
        ("Singapore Airlines", "singapore airlines"),  # suffixes dropped from the end only
        ("Sea (SG) Limited", "sea"),
        ("Group", "group"),  # a name made only of a suffix is kept
        ("Société Générale", "société générale"),
    ],
)
def test_company_key__FR_DUP_01(raw, key):
    assert company_key(raw) == key


def test_dup_found_across_spellings__FR_DUP_01(conn):
    old = create_project(conn, "GXS 2025", OWNER, "Keane")
    set_company(conn, old.id, "GXS Bank Pte. Ltd.")
    new = create_project(conn, "Fintech", OWNER, "Keane")
    dups = find_duplicates(conn, "gxs bank", exclude_project_id=new.id)
    assert [(d.name, d.owner_name, d.status) for d in dups] == [("GXS 2025", "Keane", "none")]


def test_dup_includes_cancelled__FR_DUP_01(conn):
    old = create_project(conn, "GXS 2025", OWNER, "Keane")
    set_company(conn, old.id, "GXS Bank")
    conn.execute(
        "UPDATE outreach_project SET stage = 'cancelled', cancelled_at_stage = 'match' "
        "WHERE id = ?",
        (old.id,),
    )
    conn.commit()
    dups = find_duplicates(conn, "GXS Bank")
    assert [(d.name, d.stage) for d in dups] == [("GXS 2025", "cancelled")]


def test_no_dup_for_new_company__FR_DUP_01(conn):
    p = create_project(conn, "GXS 2025", OWNER, "Keane")
    set_company(conn, p.id, "GXS Bank")
    assert find_duplicates(conn, "Equinix") == []
    assert find_duplicates(conn, "...") == []


def test_dup_excludes_current_project(conn):
    p = create_project(conn, "GXS 2025", OWNER, "Keane")
    set_company(conn, p.id, "GXS Bank")
    assert find_duplicates(conn, "GXS Bank", exclude_project_id=p.id) == []


def test_project_without_company_never_matches(conn):
    create_project(conn, "Empty", OWNER, "Keane")
    assert find_duplicates(conn, "Empty") == []


def test_proceed_anyway_flags_and_links__FR_DUP_03(conn):
    a = create_project(conn, "GXS 2025", OWNER, "Keane")
    set_company(conn, a.id, "GXS Bank")
    b = create_project(conn, "Fintech", OWNER, "Keane")
    dups = find_duplicates(conn, "GXS Bank", exclude_project_id=b.id)
    b = set_company(conn, b.id, "GXS Bank", duplicate_of=[d.id for d in dups])
    assert b.is_duplicate is True
    assert [p.name for p in linked_projects(conn, b.id)] == ["GXS 2025"]


def test_new_company_clears_duplicate_flag(conn):
    a = create_project(conn, "A", OWNER, "Keane")
    set_company(conn, a.id, "GXS Bank")
    b = create_project(conn, "B", OWNER, "Keane")
    set_company(conn, b.id, "GXS Bank", duplicate_of=[a.id])
    b = set_company(conn, b.id, "Equinix")
    assert b.is_duplicate is False
    assert linked_projects(conn, b.id) == []


def test_set_company_on_missing_project(conn):
    with pytest.raises(LookupError):
        set_company(conn, 999, "GXS Bank")
