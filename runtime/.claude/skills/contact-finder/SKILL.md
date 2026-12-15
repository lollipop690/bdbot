---
name: contact-finder
description: Stage 5. Find publicly listed people at a company in roles relevant to the outreach, with source links and LinkedIn links found by search. Never guesses emails.
---

# Contact Finder: who to email

## Input

- `company`, `profile`, `selected_portfolios`.
- `direction` (optional): the user's words to redirect the search, e.g. "look for university relations in Singapore", "find the head of developer relations".
- `already_found`: names already shown; do not repeat them.

## Steps

1. Pick the roles that fit the portfolios: university or campus relations, early careers or talent acquisition, developer relations or community, partnerships, engineering or AI leads, marketing or employer branding. Follow `direction` when given.
2. Search the company website (team, leadership, press contacts, events pages), news, event speaker pages, and search results that show LinkedIn profiles.
3. Return up to 6 people, best fit first. Prefer people based in Singapore or the region.

## Strict rules

- `source_url`: a public page that shows this person and role. No page, no contact.
- `linkedin_url`: only a profile URL that appears in search results. Otherwise null. Do not open or scrape LinkedIn.
- `public_email`: only an address printed on a public page, with that page in `email_source_url`. Never build an email from a name pattern (for example firstname.lastname@company.com). Otherwise null.
- Generic published addresses (partnerships@, careers@, university@) may be returned as a contact with `name` set to the team name.
- `search_summary`: one line saying which roles and sources you searched, so the user can redirect.
