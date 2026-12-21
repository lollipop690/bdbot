---
name: file-outputs
description: Use when building tools/files.py — the one-page company brief PDF (ReportLab), the pitch deck .pptx (python-pptx from Keane's club template in templates/slide template/) and the meeting notes PDF.
---

# Brief PDF and pitch deck

Both builders take plain dicts from the Writer / Deck Builder agents and return a file path. They are sync; call them with `asyncio.to_thread`.

## File names and folders

- `data/briefs/<project_id>/<company-slug>_brief_v<version>.pdf`
- `data/decks/<project_id>/<company-slug>_deck_v<version>.pptx`
- Slug: lowercase, letters/digits/hyphens only. Never overwrite; a new version is a new file.
- Only exception (FR-NAV-03): when the project's company changes, delete that project's brief and deck files along with its saved outputs.

## Brief PDF (FR-BRF-01, 02, TR-15)

- ReportLab Platypus, A4, margins 18 mm, body 10.5-11 pt, one page.
- Input: the Writer's brief (`runtime/schemas/brief.json`): company, industry, what_they_do, alignment[{portfolio, how}] (top first), key_projects, suggested_angle, sources, placeholders. Fit % comes from the saved ranking.
- Sections (FR-BRF-01): header (company, date, project ID), Industry, What they do, How we align (one line per selected portfolio with fit %), Key projects, Suggested angle, Sources (short URLs).
- If content is longer than one page, the code shortens it (fewer sources, then fewer words) and says so on the page; no extra Claude call. Do not shrink the font below 10 pt.
- Escape `&`, `<`, `>` in text passed to `Paragraph`.
- Test: build from a fixture, check the file exists, has 1 page (`pypdf`), and contains the company name.

## Deck (FR-PIT-01 to 03)

- Template: `templates/slide template/MLDA_deck_template.pptx` (Keane's, 10 slides on Blank layouts with [bracket] text boxes). One template slide per slide type, in this order: 1 `title`, 2 `about`, 3 `points`, 4 `paragraphs`, 5 `section`, 6 `project_mentorship`, 7 `project_funding`, 8 `process`, 9 `timeline`, 10 `thank_you`.
- Slides from the Deck Builder: typed slides (`runtime/schemas/deck.json`; see the deck-builder skill in `runtime/`). Approach: for each slide, copy the template slide of its `type` (keeping design, images and positions), then replace the text in its boxes with the slide's fields; delete the unused template slides. Do not hard-code positions; find boxes by their [bracket] text. If the template is missing, say so in Telegram; do not build a plain deck.
- Text too big for its box is shrunk in code (`fit_text`); if the .pptx cannot be built, a text outline file is sent instead.
- `notes` go into the speaker notes. Agenda and talking points go into the meeting notes PDF (FR-PIT-06), not into slides.
- "Edit": rebuild from the updated slide list as a new version file; slides not named stay the same (FR-PIT-02).
- Test: build from `tests/fixtures/agents/build_deck.json`, reopen with python-pptx, check slide count, that each slide's text is in it, no [bracket] text is left, and the notes.

## Meeting notes PDF (FR-PIT-06)

- `data/decks/<project_id>/<company-slug>_meeting_notes_v<version>.pdf`, ReportLab, same style as the brief.
- Sections: agenda (items and minutes), talking points, then each slide's number, type and `summary`.

## Sending in Telegram

The bot sends the file with `send_document` and a one-line caption. The PDF is also kept on disk (Pi SSD later).
