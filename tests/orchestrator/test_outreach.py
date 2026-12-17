"""Stages 2-6 buttons: Continue, Approve, Edit, Understand, recipients, Refine,
Approve & Send, Now/Later, deck Approve/Edit.

FR-RES-01 to 03, FR-MAT-01 to 06, FR-BRF-01, 03, FR-CON-01 to 06, FR-EML-01 to 07,
FR-PIT-01, 02, 04, 05.
"""

from __future__ import annotations

from orchestrator.outreach import (
    ASK_DECK_EDIT,
    LATER_TEXT,
    NAME_SLIDES,
    NEED_TO,
    NO_SUITABLE,
    SELECT_ONE,
    named_slides,
)
from orchestrator.screens import CLOSED
from tools import data


async def test_research_profile_and_continue__FR_RES_01__FR_RES_03(bot, agents):
    p = await bot.to_research()
    for field in (
        "Industry:",
        "What they do:",
        "Products:",
        "Tech:",
        "Key projects:",
        "Student programmes: [not sure]",
    ):
        assert field in bot.text
    assert "Sources:" in bot.text and "Please check these key facts" in bot.text  # FR-RES-02
    assert bot.labels() == ["Continue", "Back", "Cancel"]
    assert p.stage == "research"  # nothing moves without Continue
    await bot.press("Continue")
    assert bot.project().stage == "match"


async def test_ranking_sorted_with_top_selected__FR_MAT_01__FR_MAT_02(bot):
    await bot.to_research()
    await bot.press("Continue")
    lines = [ln for ln in bot.text.splitlines() if "%" in ln and ":" in ln and "Selected" not in ln]
    scores = [int(ln.split("%")[0].split()[-1]) for ln in lines]
    assert len(scores) == 4 and scores == sorted(scores, reverse=True)
    assert lines[0].startswith("✅")
    assert len(bot.project().portfolios) == 1
    assert "Approve" in bot.labels() and "Edit" in bot.labels()


async def test_edit_portfolios_and_approve_none__FR_MAT_03__FR_MAT_04(bot):
    await bot.to_research()
    await bot.press("Continue")
    top = bot.project().portfolios[0]
    await bot.press("Edit")
    assert bot.screens[0].edit  # toggles edit the same message
    await bot.press(f"✅ {top}")
    assert bot.project().portfolios == []
    await bot.press("▫️ Podcast")
    await bot.press("▫️ Hackathons")
    assert bot.project().portfolios == ["Podcast", "Hackathons"]
    await bot.press("✅ Podcast")
    await bot.press("✅ Hackathons")
    await bot.press("Done")
    await bot.press("Approve")
    assert bot.screens[0].text == SELECT_ONE
    assert bot.project().stage == "match"


async def test_low_fit_suggests_cancel__FR_MAT_05(bot):
    await bot.to_research("Lowland Farms")
    await bot.press("Continue")
    assert NO_SUITABLE in bot.text
    assert bot.labels()[0] == "Cancel project (suggested)"
    await bot.press("Cancel project (suggested)")
    assert bot.project().stage == "cancelled"


async def test_ranking_question__FR_MAT_06(bot):
    await bot.to_research()
    await bot.press("Continue")
    await bot.type("Why not Projects?")
    assert bot.screens[0].text.startswith("Sample answer")
    assert bot.project().stage == "match"


async def test_brief_and_understand__FR_BRF_01__FR_BRF_03(bot):
    await bot.to_research()
    await bot.press("Continue")
    await bot.press("Approve")
    for section in (
        "Industry:",
        "What they do:",
        "How we align:",
        "Key projects:",
        "Suggested angle:",
    ):
        assert section in bot.text
    assert bot.project().stage == "brief"
    await bot.press("Understand")
    assert bot.project().stage == "email"


async def test_recipients_first_and_to_required__FR_CON_01__FR_CON_02(bot):
    await bot.to_research()
    await bot.press("Continue")
    await bot.press("Approve")
    await bot.press("Understand")
    assert "To: (none)" in bot.text
    assert bot.labels()[:6] == [
        "Change To", "Add CC", "Clear CC", "Find contacts", "Add contact", "Continue"
    ]
    await bot.press("Continue")
    assert bot.screens[0].text == NEED_TO
    await bot.press("Change To")
    await bot.type("not-an-address")
    assert "not-an-address is not an email address" in bot.text
    await bot.type("jane@acme.com")
    await bot.press("Add CC")
    await bot.type("tom@acme.com, sue@acme.com")
    assert bot.project().cc == ["tom@acme.com", "sue@acme.com"]
    await bot.press("Clear CC")
    assert bot.project().cc == [] and bot.project().to == ["jane@acme.com"]


async def test_draft_shows_to_cc_subject__FR_EML_01__FR_EML_03(bot):
    p = await bot.to_email_draft()
    text = bot.text
    assert text.index("To: jane@acme.com") < text.index("CC: (none)") < text.index("Subject:")
    assert p.portfolios[0] in text  # leads with the top portfolio
    assert "[your name]" in text  # placeholders for unknown facts
    assert bot.labels()[:3] == ["Approve & Send", "Refine", "Edit To / CC"]


async def test_refine_keeps_every_version__FR_EML_04(bot):
    p = await bot.to_email_draft()
    await bot.press("Refine")
    await bot.type("shorter")
    assert "version 2" in bot.text and "Sample revision for: shorter" in bot.text
    versions = [e.version for e in [data.latest_email(bot.conn, p.id, "outreach")]]
    assert versions == [2]
    assert data.get_email(bot.conn, 1).body != data.get_email(bot.conn, 2).body


async def test_edit_to_cc_returns_to_draft__FR_EML_05(bot, agents):
    await bot.to_email_draft()
    await bot.press("Edit To / CC")
    await bot.press("Add CC")
    await bot.type("tom@acme.com")
    calls = len(agents.calls)
    await bot.press("Continue")
    assert "CC: tom@acme.com" in bot.text
    assert len(agents.calls) == calls  # same draft reused, no new AI call


async def test_find_contacts_public_only__FR_CON_03__FR_CON_05__FR_CON_06(bot):
    await bot.to_research()
    await bot.press("Continue")
    await bot.press("Approve")
    await bot.press("Understand")
    await bot.press("Find contacts")
    assert bot.text.count("Source: https://") == 3
    assert "LinkedIn: https://www.linkedin.com/in/" in bot.text
    assert bot.text.count("Email: (not published") == 2  # never guessed
    await bot.press("To: Alex Tan")
    p = bot.project()
    assert p.to == ["partnerships@acme-robotics.example.com"]
    await bot.press("Continue")
    assert "Hi Alex," in bot.text  # FR-EML-02


async def test_redirect_contact_search__FR_CON_04(bot):
    await bot.to_research()
    await bot.press("Continue")
    await bot.press("Approve")
    await bot.press("Understand")
    await bot.press("Find contacts")
    await bot.press("Other roles")
    await bot.type("head of partnerships")
    assert "Sample search for head of partnerships" in bot.text


async def test_send_then_draft_slides_now__FR_EML_06__FR_EML_07__FR_ACC_03(bot, mail):
    p = await bot.to_sent()
    assert len(mail.sent) == 1 and mail.sent[0].to == ["jane@acme.com"]
    assert bot.said == ["Sending…"]
    assert "To: jane@acme.com" in bot.text and "Sent by Keane on" in bot.text
    assert bot.labels() == ["Now", "Later"]
    assert (p.stage, p.thread_state, p.conversation_id) == ("pitch", "awaiting_reply", "T1")
    log = bot.conn.execute("SELECT * FROM send_log").fetchall()
    assert len(log) == 1 and log[0]["sent_by"] == 111
    await bot.press("Now")
    assert "Stage 6: Pitch deck (version 1)" in bot.text
    for part in ("Slide 1:", "Agenda:", "Talking points:"):  # FR-PIT-01
        assert part in bot.text


async def test_nothing_sent_without_the_button__FR_EML_06(bot, mail):
    await bot.to_email_draft()
    await bot.press("Refine")
    await bot.type("shorter")
    assert mail.sent == []


async def test_later_then_resume_runs_stage_6__FR_PIT_05(bot):
    p = await bot.to_sent()
    await bot.press("Later")
    assert bot.text == LATER_TEXT
    await bot.press_data("open", p.id)
    await bot.press("Resume")
    assert "Stage 6: Pitch deck" in bot.text


async def test_deck_edit_changes_named_slides_only__FR_PIT_02__FR_PIT_04(bot):
    p = await bot.to_sent()
    await bot.press("Now")
    before = data.latest_output(bot.conn, p.id, "deck").content["slides"]
    await bot.press("Edit")
    assert bot.text == ASK_DECK_EDIT
    await bot.type("add dates please")
    assert bot.text == NAME_SLIDES
    await bot.type("Slide 4: add dates")
    after = data.latest_output(bot.conn, p.id, "deck")
    assert after.version == 2
    changed = [a["number"] for a, b in zip(after.content["slides"], before, strict=True) if a != b]
    assert changed == [4]
    await bot.press("Approve")
    assert "Deck version 2 saved" in bot.text
    assert bot.project().stage == "deck_ready"


def test_named_slides():
    assert named_slides("Slide 4: add dates", 6) == [4]
    assert named_slides("slides 2 and 3, slide 9", 6) == [2, 3]
    assert named_slides("make it nicer", 6) == []


async def test_old_continue_button_is_closed(bot):
    await bot.to_research()
    old = bot.find("Continue")
    await bot.press("Continue")
    await bot.press_data(old.action, *old.args)
    assert bot.text == CLOSED
    assert bot.project().stage == "match"


async def test_old_send_button_after_send_is_closed(bot, mail):
    await bot.to_email_draft()
    old = bot.find("Approve & Send")
    await bot.press("Approve & Send")
    await bot.press_data(old.action, *old.args)
    assert bot.text == CLOSED
    assert len(mail.sent) == 1


async def test_refine_of_an_old_version_is_closed(bot):
    await bot.to_email_draft()
    old = bot.find("Refine")
    await bot.press("Refine")
    await bot.type("shorter")
    await bot.press_data(old.action, *old.args)
    assert bot.text == CLOSED


def test_every_typed_slide_shows_its_text__FR_PIT_01():
    from orchestrator.outreach import SLIDE_LABELS, slide_lines

    samples = {
        "title": {"portfolio": "HACKATHONS", "company": "ACME", "value_proposition": "VP"},
        "about": {"points": [{"title": "T", "text": "about text"}]},
        "points": {"portfolio": "P", "heading": "H", "points": ["pt"]},
        "paragraphs": {"portfolio": "P", "heading": "H", "paragraphs": ["para"]},
        "section": {"title": "SEC", "subtitle": "sub"},
        "project_mentorship": {"project_name": "N", "partner": "X", "built": "b",
                               "result": "r", "mentorship": "m"},
        "project_funding": {"title": "F", "project_team": "N | T", "built": "b",
                            "result": "r", "funding": "f"},
        "process": {"title": "How", "steps": [{"title": "Meet", "text": "step"}]},
        "timeline": {"title": "TL", "summary_line": "line", "stages": [{"title": "S", "text": "st"}]},
        "thank_you": {"phone": "123", "email": "e@x.com", "address": "addr", "year": "2027"},
    }
    assert set(samples) == set(SLIDE_LABELS)
    for kind, fields in samples.items():
        text = "\n".join(slide_lines({"number": 1, "type": kind, "notes": "say this", **fields}))
        assert text.startswith(f"Slide 1: {SLIDE_LABELS[kind]}")
        assert "Notes: say this" in text
        assert len(text.splitlines()) >= 3, kind


async def _to_recipients(bot):
    await bot.to_research()
    await bot.press("Continue")
    await bot.press("Approve")
    await bot.press("Understand")


async def test_add_contact_then_set_as_to__FR_CON_05(bot):
    await _to_recipients(bot)
    await bot.press("Add contact")
    await bot.type("Jamie Tan, Head of Partnerships, jamie@acme.com, linkedin.com/in/jamietan")
    assert "Contact saved: Jamie Tan, Head of Partnerships, jamie@acme.com" in bot.text
    assert "LinkedIn: https://linkedin.com/in/jamietan" in bot.text
    await bot.press("To: Jamie")
    assert bot.project().to == ["jamie@acme.com"]
    c = data.list_contacts(bot.conn, bot.project().id)[0]
    assert c.source_url == "added by Keane"


async def test_added_contact_drops_non_profile_linkedin__FR_CON_05(bot):
    await _to_recipients(bot)
    await bot.press("Add contact")
    await bot.type("Sam Lee, sam@acme.com, https://www.linkedin.com/company/acme")
    assert "LinkedIn link was left out" in bot.text
    assert data.list_contacts(bot.conn, bot.project().id)[0].linkedin_url is None
    await bot.press("CC: Sam")
    assert bot.project().cc == ["sam@acme.com"]


async def test_add_contact_needs_name_and_email(bot):
    from orchestrator.outreach import CONTACT_NEEDS, parse_contact

    await _to_recipients(bot)
    await bot.press("Add contact")
    await bot.type("Jamie Tan")
    assert CONTACT_NEEDS in bot.text
    await bot.type("Jamie Tan, jamie@acme.com")  # still waiting: second try works
    assert "Contact saved" in bot.text
    assert parse_contact("jamie@acme.com, Jamie") is None
    assert parse_contact("A, a@x.com, b@x.com") is None
