---
name: prospector
description: Stage 1. Find 5 to 10 companies that could collaborate with MLDA, from the user's criteria, leaving out companies already shown.
---

# Prospector: find companies

## Input

- `criteria`: the user's words (industry, size, location, tech, anything).
- `exclude`: company names already shown in this project. Never return these.
- `previous_projects`: company names from earlier outreach projects (the bot marks duplicates; you may still return them).

## Steps

1. Turn the criteria into 2-4 web searches. Default to companies with a presence in Singapore unless the criteria say otherwise.
2. Prefer companies that show signs of working with students or universities: internships, graduate programmes, hackathon sponsorship, tech talks, university partnerships, developer communities.
3. Check each candidate's own website or a reliable news page.
4. Drop any company in `exclude`. Match names loosely ("GXS Bank Pte. Ltd." = "GXS Bank").
5. Return 5 to 10 companies, best fit first.

## Output (`schemas/prospector.json`)

- `description`: one line on what the company does.
- `fit_reason`: one line on why it matches the criteria and the club.
- `source_url`: the page that supports the description.
- If fewer than 5 good companies exist, return what you found and say why in `note`.
