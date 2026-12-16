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


# --- FR-NAV-03: a new company deletes the old company's later outputs ---


def _fill(conn, pid):
    from tools.data import save_output

    for kind in ("search_round", "profile", "ranking", "brief", "email_draft", "deck"):
        save_output(conn, pid, kind, {"for": "old"})
    save_output(conn, pid, "brief", {"for": "old", "v": 2})
    conn.execute(
        "INSERT INTO email (project_id, kind, version, subject, body, created_at) "
        "VALUES (?, 'outreach', 1, 'S', 'B', 'now')",
        (pid,),
    )
    conn.execute(
        "INSERT INTO contact (project_id, name, source_url, created_at) "
        "VALUES (?, 'A', 'https://x.com', 'now')",
        (pid,),
    )
    conn.execute(
        "UPDATE outreach_project SET to_json = '[\"a@x.com\"]', cc_json = '[\"b@x.com\"]' "
        "WHERE id = ?",
        (pid,),
    )
    conn.commit()


def _kinds(conn, pid):
    rows = conn.execute(
        "SELECT kind FROM stage_output WHERE project_id = ? ORDER BY id", (pid,)
    ).fetchall()
    return [r[0] for r in rows]


def _count(conn, table, pid):
    return conn.execute(f"SELECT COUNT(*) FROM {table} WHERE project_id = ?", (pid,)).fetchone()[0]


def test_new_company_deletes_later_outputs__FR_NAV_03(conn):
    p = create_project(conn, "P", OWNER, "Keane")
    set_company(conn, p.id, "GXS Bank")
    _fill(conn, p.id)
    p = set_company(conn, p.id, "Equinix")
    assert _kinds(conn, p.id) == ["search_round"]  # stage 1 results kept
    assert _count(conn, "email", p.id) == 0
    assert _count(conn, "contact", p.id) == 0
    assert (p.company, p.to, p.cc) == ("Equinix", [], [])


def test_same_company_keeps_everything__FR_NAV_03(conn):
    p = create_project(conn, "P", OWNER, "Keane")
    set_company(conn, p.id, "GXS Bank")
    _fill(conn, p.id)
    p = set_company(conn, p.id, "GXS Bank Pte. Ltd.")  # same company, other spelling
    assert len(_kinds(conn, p.id)) == 7
    assert (_count(conn, "email", p.id), _count(conn, "contact", p.id)) == (1, 1)
    assert p.to == ["a@x.com"]


def test_first_company_deletes_nothing(conn):
    p = create_project(conn, "P", OWNER, "Keane")
    from tools.data import save_output

    save_output(conn, p.id, "search_round", {"companies": []})
    set_company(conn, p.id, "GXS Bank")
    assert _kinds(conn, p.id) == ["search_round"]


def test_new_company_leaves_other_projects_alone(conn):
    a = create_project(conn, "A", OWNER, "Keane")
    b = create_project(conn, "B", OWNER, "Keane")
    for pid in (a.id, b.id):
        set_company(conn, pid, "GXS Bank")
        _fill(conn, pid)
    set_company(conn, a.id, "Equinix")
    assert len(_kinds(conn, b.id)) == 7


def test_company_change_keeps_sent_emails__FR_NAV_03(conn):
    """Sent emails are never deleted. (Back is locked after sending anyway: FR-NAV-01.)"""
    p = create_project(conn, "P", OWNER, "Keane")
    set_company(conn, p.id, "GXS Bank")
    _fill(conn, p.id)
    conn.execute("UPDATE email SET status = 'sent' WHERE project_id = ?", (p.id,))
    conn.execute(
        "INSERT INTO email (project_id, kind, version, subject, body, created_at) "
        "VALUES (?, 'outreach', 2, 'S', 'B', 'now')",
        (p.id,),
    )
    conn.commit()
    p2 = set_company(conn, p.id, "Equinix")
    # The unsent draft is gone; the sent email stays.
    rows = conn.execute("SELECT status FROM email WHERE project_id = ?", (p.id,)).fetchall()
    assert [r[0] for r in rows] == ["sent"]
    assert p2.company == "Equinix"
