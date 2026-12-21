# BDBot v4.1 requirements (personal proof of concept)

15 Dec 2026 · Draft for team review

BDBot v4 removes the lead role and lead approval: the member who runs a project reviews, approves and sends every email. Version 4.1 is a proof of concept for personal use, deployed on a Raspberry Pi at home, and designed so that it can later scale to the whole team. This document holds 9 business, 77 functional, 26 non-functional and 16 technical requirements. All earlier open questions are now settled as requirements (FR-ACC-04, 07, FR-FIND-05, FR-MAT-05, FR-BRF-02, FR-TRK-01, 04, FR-FUP-01, 02, FR-KB-01, 04, NFR-SCAL-02, NFR-COST-01, NFR-COMP-02, NFR-INT-03, TR-05, TR-16). It also describes the technical architecture of the Telegram bot and the external tools it needs.

## Document info

| Item | Value |
| --- | --- |
| Product | BDBot: Telegram AI agent for MLDA (NTU) business development |
| Version | v4.1 (no lead approval; personal proof of concept on Raspberry Pi) |
| Sources | BDBot\_v4.pdf, BDBot v4 MVP page, BDBot v4 outreach workflow whiteboard, BDBot v3 requirements |
| Status | Draft for team review |

**Changes from v3:** the lead role, lead approval of outreach emails and lead rejection with reasons are removed (v3 BR-07, FR-ACC-02, FR-APR-01 to 04). All members have the same rights. Every send is logged with the member's name instead. All other v3 requirements are unchanged; business requirements are renumbered BR-01 to BR-09.

**Gmail mailbox (Dec 2026):** until NTU Outlook is approved, the bot uses the owner's personal Gmail through SMTP and IMAP with an app password, and it may be used for live outreach (FR-GML-01 to 09, NFR-SEC-05, TR-17, TR-18). The Outlook requirements (FR-ACC-04 to 07, TR-06, TR-07, NFR-SEC-03) are optional (checklist Stage 12), not removed. Where other requirements say "Outlook", read "the connected mailbox". Companies see the owner's personal address, not an NTU one.

## Business context

**Problem.** MLDA business development members spend hours finding companies, researching them, matching club portfolios, writing emails and building pitch decks by hand. Work is not tracked in one place, so two members can contact the same company.

**Business objectives** (see NFR-SCAL-02):

- Reduce the manual work from company idea to sent outreach email (no fixed time target).
- Record every outreach in one tracker, so no company is contacted twice without a warning.
- Give every member the same quality of brief, email and pitch deck.
- Let members send without waiting for anyone else's approval.
- No limit on the number of outreaches per month.
- Prove the concept for personal use first, then show it to the team as the base for a larger implementation.

**In scope:** Telegram bot; outreach projects; stages 1-6 (find, research, match, brief, email, pitch deck); contact finding; email sending and reply tracking through the owner's school Outlook (Microsoft 365); follow-up emails; project status tracking; club knowledge base (RAG); send log; local test, then team rollout.

**Out of scope:** lead roles and approval steps; sending messages on LinkedIn; scraping LinkedIn or guessing email addresses; meeting scheduling; sponsorship contracts and payments; a web dashboard (the MVP page is a prototype only); exco review of the send log.

**Stakeholders**

| Stakeholder | Need |
| --- | --- |
| Owner (Keane) | Personal outreach tool now; runs and maintains the bot on his Raspberry Pi |
| BD members and exco (later) | A proof of concept they can review before a team-wide implementation |
| Partner companies | Relevant, accurate, polite contact through public channels |

**Actors**

| Actor | Description |
| --- | --- |
| Owner | Keane: the only allowlisted Telegram user in the proof of concept; runs projects, sends emails and maintains the bot |
| Other Telegram users | Anyone else who finds the bot; always refused |
| Company contact | External person who receives emails and replies |
| BDBot | The Telegram bot and its agents |
| Outlook (school Microsoft 365) | The owner's NTU Outlook mailbox, used to send email and detect replies through Microsoft Graph |

**Assumptions:** the owner's school Outlook account (Microsoft 365), connected during bot registration, sends all email; the bot is for personal use and the owner maintains it; members use Telegram; research comes from web search and Claude's knowledge and must be checked by the member; the 4 portfolios are Projects, Podcast, Hackathons and Learning workshops; members are trusted to send in the club's name.

**Constraints:** Singapore PDPA; LinkedIn terms of use; NTU IT acceptable-use rules for the school Outlook account; student budget for API costs; local test before team use; Telegram bot API limits (inline buttons, commands are one word).

## Business requirements

| ID | Requirement |
| --- | --- |
| BR-01 | The business needs members to find suitable companies without manual searching, so that outreach covers more relevant companies. |
| BR-02 | The business needs every outreach to be stored as one project, so that the club has one record of all company contacts. |
| BR-03 | The business needs warnings when a company was contacted before, so that the club does not approach a company twice without knowing. |
| BR-04 | The business needs research and portfolio matching done by the bot, so that members pitch the collaboration types that fit each company. |
| BR-05 | The business needs consistent briefs, emails and pitch decks, so that every company receives the same quality of material. |
| BR-06 | The business needs the member to review and approve every email, and every send to be logged with the member's name, so that nothing is sent without review and each send is accountable. |
| BR-07 | The business needs replies detected and follow-ups drafted, so that no company reply or follow-up is missed. |
| BR-08 | The business needs contact details collected only from public sources, so that the club complies with PDPA and site terms. |
| BR-09 | The business needs the bot to know the club's portfolios and past work, so that drafts state accurate club facts. |

## Functional requirements

All requirements use "shall" and Must / Should / Could priority. Acceptance criteria are written as Given / When / Then; at least one per feature covers a failure case.

### Access and send log (ACC)

FR-ACC-04 to 07 (Outlook sign-in) are optional while the Gmail mailbox is used; see Gmail mailbox (GML) below.

| ID | Requirement | Priority | Acceptance criteria | Traces |
| --- | --- | --- | --- | --- |
| FR-ACC-01 | The system shall accept messages only from Telegram user IDs on the allowlist; in the proof of concept the allowlist holds only the owner's (Keane's) Telegram user ID. | Must | Given any other Telegram user, when they send /start or any message, then the bot replies "access not allowed", runs no AI step, sends no email and stores nothing. | BR-02 |
| FR-ACC-02 | The system shall give every allowlisted user the same rights (open any project and send its emails); in the proof of concept this is only the owner. Adding users later means adding their IDs to the allowlist and restarting the bot. | Must | Given the owner's ID only, when a second ID is added and the bot restarts, then that user can use /start. | BR-02, BR-06 |
| FR-ACC-03 | The system shall log every sent email with project, member, To, CC and time, and show the sender on the project. | Must | When the owner sends an email, then the project shows "sent by Keane" with the date and time. | BR-06 |
| FR-ACC-04 | The system shall run bot registration inside Telegram with /setup: the bot sends a Microsoft sign-in link and a one-time device code in the chat, the owner signs in to the school Outlook account on any device, and the bot confirms the connected address in the chat. Sending is blocked until this is done. | Must | Given /setup, when the owner completes Microsoft sign-in, then the bot replies "Outlook connected: <address>"; if the code expires (about 15 minutes), the bot offers a new code. | BR-06 |
| FR-ACC-05 | The system shall show the connected Outlook address and connection state on /account, with Reconnect and Disconnect buttons. | Should | When Disconnect is pressed, then the stored token is deleted and sending is blocked until /setup is run again. | BR-06 |
| FR-ACC-06 | The system shall message the owner in Telegram when the Outlook sign-in expires or is revoked, with a Reconnect button that restarts the device code sign-in. | Must | Given the token is revoked, when the next reply check runs, then the owner gets a Reconnect message and no email is lost from the drafts. | BR-06, BR-07 |
| FR-ACC-07 | The system shall show a clear message in Telegram when Microsoft refuses the Outlook sign-in because the NTU tenant needs admin approval, and keep sending blocked until the sign-in succeeds. The owner requests approval from NTU IT before setup if needed. | Must | Given NTU requires admin consent, when /setup finishes sign-in, then the bot replies "NTU admin approval needed for Mail.Send and Mail.Read" and no account is connected. | BR-06 |

### Gmail mailbox (GML)

The bot uses the owner's Gmail through SMTP and IMAP with an app password until NTU Outlook is approved. It may be used for live outreach.

| ID | Requirement | Priority | Acceptance criteria | Traces |
| --- | --- | --- | --- | --- |
| FR-GML-01 | The system shall check the Gmail login on /setup with the app password from .env, logging in to the sending (SMTP) and reading (IMAP) servers without sending anything, and confirm the address. Sending is blocked until this succeeds. | Must | Given a valid app password, when /setup is sent, then the bot replies "Gmail connected: <address>". | BR-06 |
| FR-GML-02 | The system shall say in plain words when Gmail rejects the login on /setup, with the steps to fix it (new app password, update .env, restart), and never show the password. | Must | Given a wrong app password, when /setup is sent, then the bot says Gmail rejected it and lists the fix steps. | BR-06 |
| FR-GML-03 | The system shall show the Gmail address and connection state on /account, with Reconnect (test the login again) and Disconnect (stop using the mailbox until /setup is run again). Revoking the app password is done in the Google account. | Should | When Disconnect is pressed, then sending and reply checks stop until /setup succeeds. | BR-06 |
| FR-GML-04 | The system shall message the owner with a Reconnect button when Gmail rejects the login during a send or a reply check, pause sending and reply checks, and keep every draft. | Must | Given the app password was deleted, when the next reply check runs, then the owner gets a Reconnect message and no draft is lost. | BR-06, BR-07 |
| FR-GML-05 | The system shall send only to the addresses in GMAIL\_TEST\_RECIPIENTS while that setting is not empty, and refuse any other To or CC address; when it is empty, any address may be used after Approve & Send. | Must | Given the list is set and To is not on it, when Approve & Send is pressed, then nothing is sent and the bot names that address. | BR-06 |
| FR-GML-06 | The system shall send and read mail through send\_email, check\_replies and get\_thread: send\_email returns Gmail's thread ID, saved as the project's first thread; follow-ups are sent in a chosen thread with reply headers; check\_replies looks for new messages in each of the project's threads and reports each one once, labelled "In the same thread". | Must | Given a sent email, when a reply arrives in its thread, then the next check reports it once, labelled "In the same thread". | BR-06, BR-07 |
| FR-GML-07 | The system shall also find new mail outside the project's threads, sent since the first send, from the company's email domain (the domain of the project's To and CC addresses); for public domains (gmail.com, outlook.com, hotmail.com, yahoo.com, icloud.com and similar) only the exact To and CC addresses count. Such a thread is linked to the project by itself and reported once as "Separate email (new thread)", with a Not related button that unlinks it and stops further reports. | Must | Given To is jane@acme.com, when tom@acme.com sends a new email, then the owner gets a notice labelled "Separate email (new thread)" and the thread is tracked from then on. | BR-07 |
| FR-GML-08 | The system shall send a follow-up that answers the company (an answer or a thank-you) in the thread of the company's latest reply, whichever thread that is, and a reminder in the thread of the club's last email; the same follow-up is never sent into more than one thread. | Must | Given the company last replied in their new thread, when the owner sends an answer, then it goes into that thread only; given the company then replies in the original thread, when the next answer is sent, then it goes into the original thread. | BR-06, BR-07 |
| FR-GML-09 | The system shall send every email as HTML with a plain-text copy. The AI writes the body up to the closing line ("Best regards,"); the code then adds the owner's sign-off from templates/email signoffs/email_signoff.html, with its images embedded in the email, and the same sign-off as plain text in the plain-text copy. The AI never writes or changes the sign-off. If the sign-off file is missing, the email is sent as plain text without it and the owner is told. | Must | Given a draft, when Approve & Send is pressed, then the company receives the body followed by the sign-off with the MLDA logo shown, and a plain-text copy with the same text. | BR-06 |

### Start menu and projects (MENU)

| ID | Requirement | Priority | Acceptance criteria | Traces |
| --- | --- | --- | --- | --- |
| FR-MENU-01 | The system shall show New outreach project and Existing outreach project on /start. | Must | When a user sends /start or presses Menu, then both buttons are shown. | BR-02 |
| FR-MENU-02 | The system shall create a project from a user-typed name, without checking names for duplicates. | Must | Given the name "AI Infra Q1" exists, when a user creates it again, then a second project is created. | BR-02 |
| FR-MENU-03 | The system shall let the user start a new project with Find a company (stage 1) or I have a company (stage 2). | Must | When the user picks I have a company, then the bot asks for the company name. | BR-01 |
| FR-MENU-04 | The system shall list projects with name, company, stage, thread state, status and owner. | Must | When the user picks Existing, then up to 8 latest projects are listed with those fields. | BR-02 |
| FR-MENU-05 | The system shall offer Resume, Reopen (cancelled projects) and Send follow-up (after the outreach email is sent) on an opened project. | Must | Given a project at stage 4, when opened, then Resume continues at stage 4 with saved outputs. | BR-02 |
| FR-MENU-06 | The system shall list the user's projects with stage and status on /status. | Should | Given no projects, when /status is sent, then the bot says there are none. | BR-02 |
| FR-MENU-07 | The system shall offer Documents on an opened project, listing everything saved (search results, company profile, ranking, brief, outreach and follow-up emails with their state, deck with agenda and talking points, and from Stage 7 the brief PDF, deck .pptx and meeting notes PDF); it shows the latest version and lists older versions on request, read-only. | Must | Given brief v1 and v2, when Documents > Brief is pressed, then v2 is shown and Older versions lists v1 and v2; viewing never changes the project's stage. | BR-02, BR-05 |

### Duplicate check (DUP)

| ID | Requirement | Priority | Acceptance criteria | Traces |
| --- | --- | --- | --- | --- |
| FR-DUP-01 | The system shall check every selected or typed company against all earlier projects, cancelled ones included. | Must | Given "GXS 2025" (cancelled) holds GXS Bank, when a user types GXS Bank, then a warning lists "GXS 2025" with owner and status. | BR-03 |
| FR-DUP-02 | The system shall offer Proceed anyway and Choose another on a duplicate warning. | Must | When the user picks Choose another, then they return to the company list (stage 1) or name entry (stage 2). | BR-03 |
| FR-DUP-03 | The system shall flag a project that proceeds with a duplicate company and link it to the earlier projects. | Must | When the user picks Proceed anyway, then the project shows a duplicate flag and the linked project names. | BR-03 |

### Stage 1: Find (FIND)

| ID | Requirement | Priority | Acceptance criteria | Traces |
| --- | --- | --- | --- | --- |
| FR-FIND-01 | The system shall return 5 to 10 companies with a one-line description and a fit reason for the user's criteria. | Must | When the user types "AI infrastructure in Singapore", then 5-10 companies are listed with Select buttons. | BR-01 |
| FR-FIND-02 | The system shall mark companies found in earlier projects in the results list. | Must | Given Equinix is in "DC Outreach", when it appears in results, then it carries a warning with that project. | BR-03 |
| FR-FIND-03 | The system shall offer Search again with optional new criteria. | Must | When the user presses Search again and Same criteria, then new results are shown. | BR-01 |
| FR-FIND-04 | The system shall leave out companies already shown in the same project from later search rounds. | Must | Given Company A was shown in round 1, when round 2 runs, then Company A is not listed. | BR-01 |
| FR-FIND-05 | The system shall not limit the number of search rounds per project. | Should | Given 8 rounds done, when results show, then Search again is still offered. | BR-01 |

### Stage 2: Research (RES)

| ID | Requirement | Priority | Acceptance criteria | Traces |
| --- | --- | --- | --- | --- |
| FR-RES-01 | The system shall produce a company profile: industry, what they do, products, tech, key projects, student programmes. | Must | When stage 2 runs, then all six fields are shown; unknown facts show "\[not sure\]". | BR-04 |
| FR-RES-02 | The system shall state the source of research and ask the user to check key facts. | Must | When the profile is shown, then a source note is shown under it. | BR-04 |
| FR-RES-03 | The system shall move to stage 3 only after the user presses Continue. | Must | Given the profile is shown, when no button is pressed, then stage 3 does not start. | BR-04 |

### Stage 3: Match (MAT)

| ID | Requirement | Priority | Acceptance criteria | Traces |
| --- | --- | --- | --- | --- |
| FR-MAT-01 | The system shall score each of the 4 portfolios 0-100% against the profile, with one reason each, sorted high to low. | Must | When stage 3 runs, then Projects, Podcast, Hackathons and Learning workshops each show a score and reason. | BR-04 |
| FR-MAT-02 | The system shall pre-select the top-ranked portfolio. | Must | When the ranking shows, then the top one is marked selected. | BR-04 |
| FR-MAT-03 | The system shall let the user add or remove portfolios, so that one or more are selected. | Must | When the user adds Podcast to Hackathons, then both are selected. | BR-04 |
| FR-MAT-04 | The system shall block Approve when no portfolio is selected. | Must | Given none selected, when Approve is pressed, then the bot asks to select at least one. | BR-04 |
| FR-MAT-05 | The system shall show "No suitable portfolio" and suggest Cancel when no score reaches the minimum of 50%. | Must | Given all scores below 50%, when the ranking shows, then the warning is shown. | BR-04 |
| FR-MAT-06 | The system shall answer free-text questions about the ranking. | Should | When the user asks "Why not Projects?", then the bot answers in 2 to 4 sentences. | BR-04 |

### Stage 4: Brief (BRF)

| ID | Requirement | Priority | Acceptance criteria | Traces |
| --- | --- | --- | --- | --- |
| FR-BRF-01 | The system shall produce a one-page brief: industry, what they do, how we align with each selected portfolio, key projects, suggested angle. | Must | When stage 4 runs, then the brief shows all five sections. | BR-05 |
| FR-BRF-02 | The system shall produce the brief as a downloadable PDF, send it in Telegram and save it on the local machine (Raspberry Pi) under data/briefs/. | Must | When stage 4 completes, then the PDF is in the chat and in data/briefs/; if saving fails, the bot says so. | BR-05 |
| FR-BRF-03 | The system shall move to stage 5 only after the user presses Understand. | Must | Given the brief is shown, when no button is pressed, then stage 5 does not start. | BR-05 |

### Contacts and recipients (CON)

| ID | Requirement | Priority | Acceptance criteria | Traces |
| --- | --- | --- | --- | --- |
| FR-CON-01 | The system shall show To and CC before the first stage 5 draft, with Change To, Add CC, Clear CC, Find contacts and Continue. | Must | When stage 5 starts with no To, then the recipients step is shown first. | BR-06 |
| FR-CON-02 | The system shall reject addresses that are not in email format and block Continue without a To address. | Must | Given To is empty, when Continue is pressed, then the bot asks for a To address. | BR-06 |
| FR-CON-03 | The system shall find publicly listed people in relevant roles, each with role, reason, source link and LinkedIn link when found by search. | Must | When Find contacts runs, then each result shows a source link. MVP: roles with LinkedIn and web search links only. | BR-08 |
| FR-CON-04 | The system shall let the user redirect the contact search in plain words. | Must | When the user types "head of partnerships", then a new result list for that role is shown. | BR-08 |
| FR-CON-05 | The system shall let the user add a contact (name, role, email, LinkedIn) and set it as To or CC. | Must | Given a LinkedIn URL not under linkedin.com/in, when added, then the link is dropped. | BR-08 |
| FR-CON-06 | The system shall never show a guessed email address. | Must | Given no published email, when a contact is shown, then the email field is empty. | BR-08 |

### Stage 5: Email (EML)

| ID | Requirement | Priority | Acceptance criteria | Traces |
| --- | --- | --- | --- | --- |
| FR-EML-01 | The system shall draft the outreach email from the profile, selected portfolios and brief, leading with the top portfolio. | Must | When the draft shows, then it names the selected portfolios and uses \[placeholders\] for unknown facts. | BR-05 |
| FR-EML-02 | The system shall greet the To contact by name when a saved contact matches the To address. | Should | Given To matches Jamie Tan, when drafted, then the email opens "Hi Jamie". | BR-05 |
| FR-EML-03 | The system shall show To, CC, subject and body on every draft. | Must | When any draft shows, then To and CC lines are above the subject. | BR-06 |
| FR-EML-04 | The system shall revise the draft from a user comment and keep every version. | Must | When Refine "shorter" is sent, then draft v2 is shown and v1 is kept. | BR-05 |
| FR-EML-05 | The system shall let the user edit To and CC on any draft before sending. | Must | When Edit To / CC is pressed, then the recipients step shows and returns to the draft. | BR-06 |
| FR-EML-06 | The system shall send an email only when the member presses Approve & Send, with no other approval step. | Must | Given no button press, when time passes, then nothing is sent; when pressed, it is sent at once. | BR-06 |
| FR-EML-07 | The system shall save the Outlook conversation ID and start reply tracking when the outreach email is sent, then ask Draft slides now? (Now / Later). | Must | When sent, then the bot confirms To/CC and shows Now and Later. | BR-07 |

### Stage 6: Pitch (PIT)

| ID | Requirement | Priority | Acceptance criteria | Traces |
| --- | --- | --- | --- | --- |
| FR-PIT-01 | The system shall produce only a .pptx deck from the club template, a meeting agenda and talking points. | Must | When stage 6 runs, then the three outputs are shown. | BR-05 |
| FR-PIT-02 | The system shall change only the slides the user names on Edit. | Must | Given "Slide 4: add dates", when applied, then other slides are unchanged. | BR-05 |
| FR-PIT-03 | The system shall let the user download the deck as .pptx, falling back to a text outline. | Should | Given the .pptx library fails, when Download is pressed, then an outline file is offered. | BR-05 |
| FR-PIT-04 | The system shall save the deck on Approve and keep the project open. | Must | When Approve is pressed, then the project stays listed and trackable. | BR-02 |
| FR-PIT-05 | The system shall let the user start stage 6 later from Existing. | Must | Given Later was chosen, when the project is resumed, then stage 6 runs. | BR-05 |
| FR-PIT-06 | The system shall let the user download a meeting notes PDF, separate from the .pptx, with the meeting agenda, the talking points and what each slide covers, from stage 6 and from Documents; it is saved under data/decks/<project>/ with the deck version it was made from. | Must | When Meeting notes PDF is pressed at stage 6, then the PDF arrives in the chat with the agenda, talking points and one section per slide; if building it fails, the bot says so. | BR-05 |

### Reply tracking (TRK)

| ID | Requirement | Priority | Acceptance criteria | Traces |
| --- | --- | --- | --- | --- |
| FR-TRK-01 | The system shall check each project's Outlook conversation for replies every 15 minutes. | Must | Given a reply arrives, when the next check runs, then the owner is messaged. | BR-07 |
| FR-TRK-02 | The system shall message the owner on every reply with a summary, View reply, Answer their query and Open project. | Must | Given a second reply after the club answered, when detected, then a "Reply 2" message is sent. | BR-07 |
| FR-TRK-03 | The system shall set the thread state to replied or awaiting reply by itself. | Must | When the club sends an answer, then the thread state becomes awaiting reply. | BR-07 |
| FR-TRK-04 | The system shall keep tracking replies on cancelled projects and offer Reopen project. | Must | Given a cancelled project, when a reply arrives, then the owner gets the reply with Reopen. | BR-07 |
| FR-TRK-05 | The system shall continue tracking after every answer, with no end point. | Must | Given 3 answers sent, when a 4th reply arrives, then it is reported. | BR-07 |

### Follow-up emails (FUP)

| ID | Requirement | Priority | Acceptance criteria | Traces |
| --- | --- | --- | --- | --- |
| FR-FUP-01 | The system shall draft a reminder when 7 days pass after the club's last email with no reply. | Must | Given 7 days and no reply, when checked, then a reminder draft is sent to the owner. | BR-07 |
| FR-FUP-02 | The system shall allow at most 2 reminders per project. | Must | Given 2 reminders sent, when a third is requested, then the bot refuses and suggests /update\_status. | BR-07 |
| FR-FUP-03 | The system shall offer Reminder, Thank you and Answer a query from Send follow-up. | Must | When Send follow-up is pressed, then the three types are shown. | BR-07 |
| FR-FUP-04 | The system shall draft a thank-you from a user-typed reason and offer one when status is set to meeting done. | Should | When status becomes meeting done, then Draft thank-you is offered. | BR-07 |
| FR-FUP-05 | The system shall draft an answer from the company's latest reply or a pasted question, using the whole thread. | Must | When Answer their query is pressed, then the draft addresses the reply's question. | BR-07 |
| FR-FUP-06 | The system shall ask Re-draft or No, back to menu after a follow-up draft is discarded or skipped. | Must | When Re-draft is pressed, then a new draft is made from the same input. | BR-07 |

### Status, navigation and cancel (STS, NAV)

| ID | Requirement | Priority | Acceptance criteria | Traces |
| --- | --- | --- | --- | --- |
| FR-STS-01 | The system shall change project status (meeting set, meeting done, partnered, declined) only through /update\_status (or /update status). | Must | When a user opens a project, then no Update status button is shown. | BR-02 |
| FR-STS-02 | The system shall ask which project to update when none is open. | Must | Given no open project, when /update\_status is sent, then a project list is shown. | BR-02 |
| FR-STS-03 | The system shall never overwrite a user-set status with the thread state. | Must | Given status meeting set, when a reply arrives, then status stays meeting set. | BR-02 |
| FR-NAV-01 | The system shall offer Back (and /back) on stages 2-5 until the outreach email is sent. | Must | Given the email is sent, when /back is sent, then the bot says earlier stages are locked. | BR-04 |
| FR-NAV-02 | The system shall reuse saved outputs when going back or resuming. | Must | When the user goes back to stage 3, then the saved ranking is shown without a new AI call. | BR-04 |
| FR-NAV-03 | The system shall delete all later outputs (profile, ranking, brief, unsent email drafts, deck, contacts) and clear To and CC when the company changes; this is the only case where saved outputs are removed. When portfolios change, the old brief, draft and deck are kept as earlier versions and new versions are made. | Must | Given a new company at stage 1, when stage 2 runs, then a new profile is made and the old company's outputs are gone. Given new portfolios, when stage 4 runs, then brief v2 is made and v1 is kept. | BR-04 |
| FR-NAV-04 | The system shall offer Cancel at every stage and save the stage the project was at. | Must | When Cancel is pressed at stage 3, then the project is cancelled and kept. | BR-02 |
| FR-NAV-05 | The system shall reopen a cancelled project at its saved stage with its saved outputs. | Must | When Reopen is pressed, then the project resumes at stage 3 with the saved ranking. | BR-02 |

### Knowledge base (KB)

| ID | Requirement | Priority | Acceptance criteria | Traces |
| --- | --- | --- | --- | --- |
| FR-KB-01 | The system shall always load the core club context (club profile, tone guide, templates) and take the 4 portfolio descriptions from the knowledge base. | Must | When any agent runs, then the core context is in its prompt. | BR-09 |
| FR-KB-02 | The system shall search club materials (RAG) and cite the source file for each club fact used. | Should | When a draft states a past result, then its source file is recorded. | BR-09 |
| FR-KB-03 | The system shall not state a club fact that has no source; it uses a \[placeholder\] instead. | Must | Given no attendance figure, when drafting, then "\[attendance\]" is used. | BR-09 |
| FR-KB-04 | The system shall work before any knowledge base materials are added (drafts use [placeholders] for portfolio details) and shall let the owner, who maintains the bot, add materials later by placing files in club_materials/ and running a re-index. | Must | Given an empty club_materials/, when stage 3 runs, then the ranking still shows and portfolio details are marked [to add]. | BR-09 |

## Data requirements and state rules

Six records hold all data; a project is never deleted.

| Record | Key fields (required unless marked) | Rules |
| --- | --- | --- |
| user | Telegram user ID, name | Only allowlisted IDs can use the bot; no roles |
| outreach\_project | id, name, owner, company (empty until chosen), duplicate flag, linked project names, current stage, stage before cancel, thread state, project status, selected portfolios (1-4), To, CC (optional), Outlook conversation ID, last email date, reminder count (0-2), created date | Company not unique; name not unique |
| stage\_output | project id, type (search round, profile, ranking, brief, email draft, deck), version, content, created date | Every version kept, never overwritten. Only exception: a changed company deletes the later unsent outputs (FR-NAV-03). A portfolio change keeps old versions |
| contact | project id, name, role, email (only if published), LinkedIn URL (linkedin.com/in only, optional), source URL, date found | Deleted on request (PDPA) |
| email | project id, type (outreach, reminder, thank you, answer), version, To, CC, subject, body, sent flag | Sent emails cannot be edited |
| send\_log | email id, project id, sent by (member), To, CC, sent time | Written on every send; never edited |
| project\_thread | project id, thread id, how added (sent or linked), date added, unlinked flag | A project can have several threads (FR-GML-07); the first is the thread of the outreach email |
| reply | project id, message id, thread id, type (reply or delivery problem), same thread flag, number, sender, subject, body, received time, found time, notified time | Saved once per message by the reply check; the owner is told once |

**Stage state:** draft → 1 Find → 2 Research → 3 Match → 4 Brief → 5 Email → 6 Pitch → deck ready. Back moves to any earlier stage among 1-4 until the outreach email is sent. Any stage → cancelled; cancelled → Reopen returns to the saved stage.

**Thread state (set by the bot):** none → awaiting reply (email sent) → replied (reply detected) → awaiting reply (club answers), repeating.

**Project status (set only by /update\_status):** none, meeting set, meeting done, partnered, declined. Cancelled is set only by Cancel and cleared by Reopen.

## Non-functional requirements

Targets are set for the personal proof of concept and can be tightened for a team implementation.

| ID | Requirement | Priority |
| --- | --- | --- |
| NFR-PERF-01 | The bot shall acknowledge every button press or command within 2 seconds (a "Working…" message counts). | Must |
| NFR-PERF-02 | 95% of AI stage outputs (search, profile, ranking, brief, email) shall arrive within 60 seconds; the deck within 120 seconds. | Should |
| NFR-SCAL-01 | The proof of concept shall serve 1 user; the design shall allow more allowlisted users and a move from SQLite to PostgreSQL without changing the agents. | Should |
| NFR-SCAL-02 | The system shall not limit the number of projects, search rounds or emails per month, and shall set no target time per outreach. | Must |
| NFR-AVAIL-01 | The bot shall restart by itself after a crash or a Raspberry Pi power cut (Docker restart policy: unless-stopped); no uptime target for the proof of concept. | Must |
| NFR-AVAIL-02 | The database shall be backed up daily; data loss after a failure shall be at most 24 hours (RPO). | Must |
| NFR-SEC-01 | Secrets (Anthropic key, Telegram token, Microsoft app client ID and token cache, embeddings key) shall be kept in environment variables, never in the code repository. | Must |
| NFR-SEC-02 | Only allowlisted Telegram user IDs shall reach any function; the allowlist check shall run on the server. | Must |
| NFR-SEC-03 | Microsoft Graph access shall use delegated permissions only: Mail.Send, Mail.Read and offline_access; the token cache shall be stored encrypted on the Raspberry Pi. | Must |
| NFR-SEC-04 | Every sent email and status change shall be logged with member and time, and the log shall not be editable from the bot. | Must |
| NFR-SEC-05 | The Gmail app password shall exist only in .env: never logged, stored in the database or sent to Telegram; connections to Gmail shall always be encrypted. NFR-SEC-03 (Outlook) is optional until Outlook is set up. | Must |
| NFR-PRIV-01 | Contact data shall come only from public sources, with the source URL stored (PDPA). | Must |
| NFR-PRIV-02 | A contact shall be deleted within 7 days of a deletion request. | Must |
| NFR-PRIV-03 | The system shall not scrape LinkedIn or generate email addresses from name patterns. | Must |
| NFR-USE-01 | Every stage shall be completed with buttons; free text only for names, criteria, comments and addresses. | Must |
| NFR-USE-02 | Every error message shall state what went wrong and what to do next. | Must |
| NFR-COMP-01 | The bot shall work in Telegram on iOS, Android, desktop and web clients. | Must |
| NFR-COMP-02 | Automated sending from the school Outlook account shall follow NTU IT acceptable-use rules; the owner confirms these rules before first use. | Must |
| NFR-LOC-01 | The bot shall use English, Singapore time (UTC+8) and DD MMM YYYY dates. | Must |
| NFR-COST-01 | AI token use shall be logged per project and per month; there is no cost cap. | Should |
| NFR-MAINT-01 | Each agent call shall be logged with project, stage, model, tokens and duration. | Must |
| NFR-MAINT-02 | The AI model provider shall be chosen in config (MODEL_PROVIDER, default claude); changing the provider shall change only the code in agents/, not the orchestrator, bot or storage. | Should |
| NFR-INT-01 | When Outlook (Microsoft Graph) is unavailable or the sign-in has expired, send shall fail with a clear message and the draft shall stay unsent. | Must |
| NFR-INT-02 | When the AI service fails, the bot shall show the error and keep the project at its current stage. | Must |
| NFR-INT-03 | When Outlook returns a sending limit or throttling error, the bot shall keep the email unsent, tell the owner and let them retry later. | Must |
| NFR-QUAL-01 | Drafts shall use \[placeholders\] for any club figure, date or name not found in the club context or sources. | Must |
| NFR-DATA-01 | Data (SQLite, briefs, decks, vector store) shall be kept on a USB SSD rather than the SD card, with a daily backup to a second device. | Should |

## Technical requirements

BDBot runs as one Python service: a Telegram layer, an Orchestrator agent with six subagents (Claude Agent SDK), tools over MCP, SQLite and a local vector store. v4 has no approval routing between users.

| ID | Requirement |
| --- | --- |
| TR-01 | The bot shall use python-telegram-bot with long polling for local test and webhooks for team rollout. |
| TR-02 | An Orchestrator agent (Claude Agent SDK) shall run the stage state machine and call one subagent per step. |
| TR-03 | Subagents shall be Prospector (stage 1), Researcher (2), Matcher (3), Writer (4, 5, follow-ups), Contact Finder (5) and Deck Builder (6), each with only the tools it needs. |
| TR-04 | Models: Sonnet for research and writing, Haiku for routing, short questions and reminders (model IDs set in config). |
| TR-05 | Web research and contact finding shall use only the Claude Agent SDK's built-in WebSearch and WebFetch. |
| TR-06 | Email shall use the Microsoft Graph API (Outlook, delegated access, MSAL for Python) through tools send\_email, check\_replies and get\_thread; send\_email runs only on the member's Approve & Send, stores the message's conversation ID and writes a send\_log row. |
| TR-07 | check\_replies shall run every 15 minutes and look for new messages in each saved conversation ID; Graph change notifications (which need a public HTTPS endpoint) can replace it in a team deployment. |
| TR-08 | Storage shall be SQLite with the records in Data requirements; every stage output versioned. |
| TR-09 | Club knowledge shall use a club\_materials/ folder, chunks of 500-800 tokens tagged by portfolio, partner, date and type, Voyage AI or local embeddings, and Chroma or LanceDB, exposed as search\_club\_knowledge(query, portfolio?). |
| TR-10 | The deck shall be built with a pptx Skill (python-pptx) from the club template, editing only named slides. |
| TR-11 | Telegram output tools: send\_message, send\_file, show\_buttons (inline buttons per stage). |
| TR-12 | Each Telegram chat ID shall map to an SDK session ID; sessions end at Later, deck approval or cancel and restart from saved records. |
| TR-13 | The proof of concept shall run on a Raspberry Pi at home (Pi 4 or 5, 64-bit Raspberry Pi OS, 4 GB RAM or more recommended) with Docker Compose using arm64 images and a .env file; Telegram long polling, so no public URL or port forwarding is needed. Team rollout later moves the same container to a VPS or Cloud Run with a webhook. |
| TR-14 | Commands registered in Telegram: /setup (bot registration and Outlook sign-in), /account, /start, /status, /update\_status, /back, /cancel. All setup and use happen in Telegram; there is no separate web page. |
| TR-15 | Generated files (brief PDFs, decks) shall be stored on the Raspberry Pi under data/briefs/ and data/decks/, one folder per project. |
| TR-16 | Before setup, the owner shall confirm that the Claude Agent SDK and its bundled CLI run on arm64 Linux on the Raspberry Pi. If they do not, the agents shall run on the Anthropic Python SDK (`anthropic`) with the same tools called from the bot's own code. |
| TR-17 | Gmail shall use SMTP (smtp.gmail.com:465) and IMAP (imap.gmail.com:993), both encrypted, through Python's smtplib, imaplib and email modules (no new packages); thread IDs come from Gmail's IMAP extension (X-GM-THRID); reading never marks mail as read; the blocking calls run outside the bot's event loop (asyncio.to\_thread). TR-06 and TR-07 (Microsoft Graph) are optional; TR-07's 15-minute check applies to Gmail. |
| TR-18 | Mail shall go through one mail layer with send\_email, check\_replies and get\_thread; MAIL\_PROVIDER in .env picks the backend (gmail now, outlook later), so adding Outlook changes only the mail layer and /setup. |

The BDBot v4 MVP page (browser prototype) covers the stage flow, duplicate check, contacts, follow-ups and tracking with simulated email and replies; it has no live web search, Outlook or Telegram connection. The flowchart is on the BDBot v4 outreach workflow whiteboard.

## Technical architecture

BDBot is one Python service (bot, agents and scheduler) that talks to Telegram, the Claude API and the school Outlook (Microsoft Graph), and keeps its data in SQLite and a local vector store.

```mermaid
flowchart LR
    M["Member<br/>(Telegram app)"] -->|"/setup, commands, buttons, text"| TG["Telegram Bot API"]
    M -.->|"signs in with device code"| MSL["Microsoft sign-in<br/>(microsoft.com/devicelogin)"]
    TG -->|"long polling (local) / webhook (deployed)"| BOT

    subgraph SVC["Raspberry Pi at home: BDBot service (Docker container)"]
        BOT["Bot layer<br/>python-telegram-bot<br/>allowlist check, buttons, files"]
        AUTH["Registration<br/>/setup, /account<br/>MSAL device code flow,<br/>encrypted token cache"]
        BOT --> AUTH
        ORCH["Orchestrator agent<br/>Claude Agent SDK<br/>stage state machine"]
        SCH["Scheduler<br/>JobQueue: reply check every 15 min,<br/>7-day reminders"]
        subgraph AG["Subagents"]
            PR["Prospector (stage 1)"]
            RE["Researcher (stage 2)"]
            MA["Matcher (stage 3)"]
            CF["Contact Finder (stage 5)"]
            WR["Writer (4, 5, follow-ups)"]
            DK["Deck Builder (stage 6)"]
        end
        subgraph TL["Tools (MCP / custom)"]
            WS["web_search / web_fetch"]
            GM["send_email, check_replies, get_thread"]
            DBT["project_db (read/write)"]
            KB["search_club_knowledge"]
            PX["pptx skill (python-pptx)"]
            TO["send_message, send_file, show_buttons"]
        end
        BOT --> ORCH
        ORCH --> AG
        AG --> TL
        SCH --> GM
        SCH --> BOT
    end

    ORCH -->|"prompts, tool calls"| CL["Anthropic API<br/>(Claude Sonnet / Haiku)"]
    WS --> WEB["Claude built-in<br/>WebSearch / WebFetch"]
    GM --> GML["Microsoft Graph API<br/>(school Outlook, delegated OAuth)"]
    AUTH -->|"device code, token"| MSL
    AUTH -.->|"access token"| GM
    DBT --> DB[("SQLite<br/>projects, outputs,<br/>contacts, emails, send log")]
    KB --> VS[("Vector store<br/>Chroma / LanceDB")]
    VS --- EMB["Embeddings<br/>(Voyage AI or local model)"]
    KB --- CM["club_materials/<br/>portfolio descriptions, decks, reports"]
    PX --- OUTF[("data/briefs, data/decks<br/>(PDF briefs, .pptx decks)")]
    PX --- TPL["Club deck template (.pptx)"]
```

**How one request flows**

1. The member presses a button or sends a command in Telegram.
2. The bot layer checks the Telegram user ID against the allowlist and loads the project from SQLite.
3. The Orchestrator reads the project's current stage and calls one subagent (for example the Matcher at stage 3).
4. The subagent calls the Claude API and its tools (web search, club knowledge, database) and returns a structured result.
5. The Orchestrator saves the result as a new stage output version and sends it to Telegram with the stage buttons.
6. Nothing moves to the next stage, and no email is sent, until the member presses the matching button.

**Registration flow (all in Telegram)**

1. The owner starts a chat with the bot and sends /setup. The bot checks the Telegram user ID against `ALLOWLIST_TELEGRAM_IDS` (proof of concept: only the owner's Telegram user ID).
2. The bot asks Microsoft for a device code (MSAL device code flow) and sends the sign-in link (microsoft.com/devicelogin) and the code in the chat.
3. The owner opens the link on a phone or laptop, enters the code and signs in to the school Outlook account; Microsoft shows the permissions (Mail.Send, Mail.Read, offline_access).
4. The bot receives the token, stores it encrypted on the Raspberry Pi and replies "Outlook connected: <address>". The owner can now use /start.
5. Later, /account shows the connected address; if the sign-in expires, the bot sends a Reconnect message in Telegram.

**Background jobs (scheduler)**

- Every 15 minutes: `check_replies` reads each open Outlook conversation; on a new reply it sets the thread state to replied and messages the project owner.
- Daily: finds projects where the club sent the last email 7 or more days ago with no reply, and fewer than 2 reminders; the Writer drafts a reminder and the bot sends it to the owner for approval.
- In a team deployment with a public HTTPS URL, Graph change notifications can replace the 15-minute check.

**Deployment**

| Environment | Setup |
| --- | --- |
| Proof of concept (now) | Raspberry Pi at home: Docker Compose, one `bdbot` container (arm64), `restart: unless-stopped`, `.env` for secrets, volumes on a USB SSD for `data/` (SQLite, vector store, briefs, decks) and `club_materials/`; Telegram long polling, so no public URL or port forwarding is needed; daily backup to a second device |
| Team implementation (later) | Same container on a VPS or Google Cloud Run; Telegram webhook over HTTPS; more users on the allowlist; PostgreSQL in place of SQLite if needed; Graph change notifications in place of the 15-minute check; a shared club mailbox if the team needs one |

## External tools and services required

| Tool / service | Used for | Required? | What you need to set up |
| --- | --- | --- | --- |
| Telegram Bot API | Chat interface, buttons, files, commands | Required | Create the bot with @BotFather; bot token; register commands /start, /status, /update_status, /back, /cancel |
| Anthropic API (Claude) | All agent reasoning and writing (Sonnet, Haiku) | Required | API key; usage-based billing; set a monthly spend limit |
| Claude Agent SDK (Python) | Orchestrator, subagents, tool calls, sessions, skills | Required | `pip install claude-agent-sdk` |
| python-telegram-bot | Bot layer and JobQueue scheduler | Required | `pip install python-telegram-bot[job-queue]` |
| Microsoft Graph API (school Outlook) | Send emails, read conversations, detect replies | Required | App registration in Microsoft Entra ID (client ID, tenant ID, public client with device code flow); delegated Mail.Send, Mail.Read, offline_access; the school tenant may need NTU IT admin approval (FR-ACC-07); the account is connected during bot registration (/setup) |
| Web search | Company search, research, contact finding | Required | Claude Agent SDK built-in WebSearch and WebFetch; no extra key |
| SQLite | Projects, stage outputs, contacts, emails, send log | Required | Included with Python; file on a mounted volume; daily backup |
| python-pptx | Build and edit the pitch deck from the club template | Required | `pip install python-pptx`; club `.pptx` template |
| Docker / Docker Compose | Run the service locally and in deployment | Required | Docker Desktop or Docker Engine |
| Embeddings (Voyage AI or local sentence-transformers) | Turn club materials into vectors for RAG | Optional (needed only if materials exceed about 50 pages) | Voyage AI API key, or a local model download |
| Chroma or LanceDB | Vector store for club materials | Optional (with RAG) | `pip install chromadb` or `lancedb`; local folder |
| Raspberry Pi (Pi 4 or 5, 4 GB+ RAM, USB SSD) | Hosting for the proof of concept | Required now | 64-bit Raspberry Pi OS, Docker, home internet; Pi stays powered on |
| Hosting (VPS or Google Cloud Run) | Team implementation | Later | Server or Cloud Run service; HTTPS URL for the Telegram webhook |
| Graph change notifications | Replace the 15-minute reply check | Optional (team deployment) | Public HTTPS endpoint and a Graph subscription on the mailbox |
| PDF generation (e.g. ReportLab or WeasyPrint) | Brief as a downloadable PDF | Required | `pip install reportlab` (or `weasyprint`); files saved under `data/briefs/` |
| LinkedIn | Contact profiles | Links only | None: the bot only links to public profiles found by search; no LinkedIn API or scraping |

**Python packages (summary):** `claude-agent-sdk`, `python-telegram-bot[job-queue]`, `msal`, `requests` (or `msgraph-sdk`), `python-pptx`, `reportlab`, `chromadb` or `lancedb` (optional), `voyageai` or `sentence-transformers` (optional), `python-dotenv`.

**Secrets in `.env`:** `TELEGRAM_BOT_TOKEN`, `ANTHROPIC_API_KEY`, `MS_CLIENT_ID`, `MS_TENANT_ID`, encrypted MSAL token cache file, `VOYAGE_API_KEY` (if used), `ALLOWLIST_TELEGRAM_IDS` (proof of concept: only the owner's Telegram user ID).

## Traceability matrix

Every BR links to at least one FR; every FR links to a BR.

| BR | FR | NFR |
| --- | --- | --- |
| BR-01 Find companies | FR-MENU-03, FR-FIND-01, 03, 04, 05 | NFR-PERF-02 |
| BR-02 One record per outreach | FR-ACC-01, 02, FR-MENU-01, 02, 04, 05, 06, 07, FR-PIT-04, FR-STS-01, 02, 03, FR-NAV-04, 05 | NFR-AVAIL-01, 02, NFR-DATA-01 |
| BR-03 Duplicate warning | FR-DUP-01, 02, 03, FR-FIND-02 | - |
| BR-04 Research and matching | FR-RES-01, 02, 03, FR-MAT-01 to 06, FR-NAV-01, 02, 03 | NFR-PERF-02, NFR-INT-02 |
| BR-05 Consistent material | FR-BRF-01, 02, 03, FR-EML-01, 02, 04, FR-PIT-01, 02, 03, 05, 06 | NFR-QUAL-01 |
| BR-06 Member approves; sends logged | FR-ACC-02, 03, 04, 05, 06, 07, FR-GML-01 to 06, 08, 09, FR-CON-01, 02, FR-EML-03, 05, 06 | NFR-SEC-02, 03, 04, 05, NFR-INT-01 |
| BR-07 Replies and follow-ups | FR-EML-07, FR-GML-04, 06, 07, 08, FR-TRK-01 to 05, FR-FUP-01 to 06 | NFR-INT-01 |
| BR-08 Public contacts only | FR-CON-03 to 06 | NFR-PRIV-01, 02, 03 |
| BR-09 Club knowledge | FR-KB-01 to 04 | NFR-QUAL-01 |

## Glossary

| Term | Meaning |
| --- | --- |
| Outreach project | One run of the workflow for one company, kept as a tracker |
| Portfolio | A type of collaboration the club offers: Projects, Podcast, Hackathons, Learning workshops |
| Thread state | Bot-set state of the email thread: awaiting reply or replied |
| Project status | User-set status through /update\_status |
| Send log | Record of every sent email: who sent it, to whom, when |
| Reminder | Follow-up sent after 7 days with no reply |
| RAG | Retrieval of club materials to ground drafts in sources |
| MCP | Model Context Protocol: how agents call tools such as Outlook or web search |
