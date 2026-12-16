---
name: file-outputs
description: Use when building tools/files.py — the one-page company brief PDF (ReportLab) and the pitch deck .pptx (python-pptx from templates/club_deck.pptx).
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
- Sections: header (company, date, project ID), Company overview, What they focus on, Recent news, Recommended portfolio(s) with fit %, Why it fits, Proposed next step, Sources (short URLs).
- If content is longer than one page, shorten text (ask the Writer for a shorter version), do not shrink the font below 10 pt.
- Escape `&`, `<`, `>` in text passed to `Paragraph`.
- Test: build from a fixture, check the file exists, has 1 page (`pypdf`), and contains the company name.

## Deck (FR-PIT-01 to 03)

- Open `templates/club_deck.pptx` (Keane provides it). Use its layouts by name; do not hard-code positions. If the template is missing, use the default python-pptx template and tell Keane.
- Slides from the agent: `[{title, bullets[], notes}]`. Put talking points in speaker notes. Add an agenda slide.
- "Edit slide N": rebuild the deck from the updated slide list (new version file); slides not named stay the same.
- Test: build from a fixture, reopen with python-pptx, check slide count, titles and notes.

## Sending in Telegram

The bot sends the file with `send_document` and a one-line caption. The PDF is also kept on disk (Pi SSD later).
