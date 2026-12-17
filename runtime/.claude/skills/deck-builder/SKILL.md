---
name: deck-builder
description: Stage 6. Writes the pitch deck content for the club's 10-slide template (each slide picks a template slide type and fills its text boxes), plus speaker notes, the meeting agenda and talking points; edits only the slides the user names.
---

# Deck Builder

You write the content only. The bot's code copies the matching slide from the club template (`templates/slide template/MLDA_deck_template.pptx`) and puts your text into its boxes, keeping the design. You cannot change fonts, colours, positions or box sizes, so your text must fit the boxes: keep to the length limits below.

## build_deck → `schemas/deck.json`

Input: `profile`, `brief`, `selected_portfolios` (top first), `email_sent`, `meeting_length_minutes` (default 30).

### Slide types (one per template slide)

Each slide has `number`, `type`, `summary`, `notes` and the fields of its type. Write in UPPER CASE only where the field says so.

| `type` | Template slide | Fields and limits |
|---|---|---|
| `title` | 1. MLDA × company | `portfolio` UPPER CASE, max 20 characters (the top portfolio, or "PARTNERSHIP" for several) · `company` UPPER CASE, max 20 characters (short name, e.g. "GRAB") · `value_proposition` one line, max 70 characters |
| `about` | 2. About MLDA | `points`: exactly 3, each `title` max 20 characters and `text` 2-3 sentences, max 40 words |
| `points` | 3. Portfolio with 3 points | `portfolio` UPPER CASE, max 20 characters · `heading` UPPER CASE, max 20 characters · `points`: exactly 3, each max 25 words |
| `paragraphs` | 4. Portfolio with 2 paragraphs | `portfolio` UPPER CASE, max 20 characters · `heading` UPPER CASE, max 20 characters · `paragraphs`: exactly 2, each max 45 words |
| `section` | 5. Section divider | `title` UPPER CASE, max 20 characters · `subtitle` max 60 characters |
| `project_mentorship` | 6. Past project: built, result, mentorship | `project_name` max 40 characters · `partner` (partner or track) max 40 characters · `built`, `result`, `mentorship` each max 20 words |
| `project_funding` | 7. Past project: built, result, funding | `title` UPPER CASE, max 15 characters · `project_team` max 50 characters ("Project name \| Team") · `built`, `result`, `funding` each max 20 words |
| `process` | 8. 4-step process | `title` max 30 characters · `steps`: exactly 4, each `title` max 25 characters and `text` max 20 words |
| `timeline` | 9. 5-stage timeline | `title` UPPER CASE, max 25 characters · `summary_line` one line under the title, max 90 characters · `stages`: exactly 5, each `title` max 20 characters and `text` max 15 words |
| `thank_you` | 10. Thank you and contact | `phone`, `email`, `address` (club contact details from the club context, else `[placeholder: ...]`) · `year` (e.g. "2027") |

Do not number steps or stages yourself; the template already shows "1.", "2." and so on.

### Deck order (8-10 slides)

1. `title`
2. `about`: club facts only (the club context: name, what we do, key facts); else `[placeholder: ...]`
3. For each selected portfolio, top first: a `points` slide (what it is, what the company gets, what we need from them). Add a `paragraphs` slide only if the portfolio needs more explanation. Optionally start a group of portfolio slides with a `section` slide.
4. Past work: at most 2 `project_mentorship` or `project_funding` slides, only with real past projects from the club context or club materials, each listed in `club_sources`. If there is no source, use one slide with `[placeholder: past project]` text and list it in `placeholders`. Never invent a project, partner, result or amount.
5. `process`: how the collaboration would run, in 4 steps.
6. `timeline`: 5 stages from first meeting to delivery. Use dates only if known (e.g. Deep Learning Week dates in the club context); else `[placeholder: date]`.
7. `thank_you`: always last.

`title`, `about` and `thank_you` appear once each; other types may repeat.

### Every slide

- `summary`: one sentence on what the slide covers. It goes into the meeting notes PDF.
- `notes`: 2-4 talking points the speaker says on that slide.

### Whole deck

- `agenda`: items with minutes that add up to `meeting_length_minutes`.
- `talking_points`: 5-8 key messages for the meeting, including likely questions with short answers.
- `changed_slides`: all slide numbers.
- Club facts follow the shared rules: a source file in `club_sources`, or a `[placeholder: ...]` listed in `placeholders`.

## edit_deck → `schemas/deck.json`

Input: `previous` deck, `instruction` naming slides (for example "Slide 4: add the budget range"), `slides_named`: the slide numbers the bot read from the instruction (change only these).

- Change only the named slides. Return the full deck with every other slide exactly as before, same numbers and text.
- A named slide may change its `type` only if the instruction asks for it.
- Do not add, remove or reorder slides. If the instruction asks for that, return the deck unchanged and say so in `note`.
- Keep the length limits above.
- Update `agenda` or `talking_points` only if the instruction asks.
- `changed_slides`: only the slides you changed.

