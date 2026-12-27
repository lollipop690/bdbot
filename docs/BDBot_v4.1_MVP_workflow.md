# BDBot v4.1 MVP: outreach workflow

15 Dec 2026 · Matches the BDBot v4.1 MVP page, the v4.1 requirements and the "BDBot v4.1 MVP outreach workflow" whiteboard.

## Summary

- BDBot is a personal proof of concept on a Raspberry Pi. Only the owner (Keane) is on the allowlist; anyone else is refused.
- `/setup` connects the owner's school Outlook inside Telegram. Sending is blocked until it is connected.
- One outreach project = one company, tracked from first search to partnership. Projects are never closed.
- The owner approves and sends every email from the school Outlook; each send is logged with name and time. There is no lead approval.
- The bot checks each Outlook conversation every 15 minutes and messages the owner on every reply.
- Follow-ups go in the same conversation: a reminder after 7 days with no reply (up to 2), a thank-you, or an answer to a query.
- Project status changes only with `/update_status`. Cancel is available at every stage, and every project counts in the duplicate check.

**Legend:** blue = bot step · yellow = user decision · green = deck saved or Outlook connected · gray = paused, cancelled or returned · white with dashed border = go to another section.

## Flowchart

```mermaid
flowchart TD
    subgraph REG["Registration and account (all in Telegram)"]
        e124(["/setup (owner only; others refused)"])
        e125("Bot sends Microsoft sign-in link and device code in the chat")
        e126{"Signed in to school Outlook within 15 min?"}
        e128(["Outlook connected; token stored encrypted on the Pi"])
        e127("Code expired: offer a new code")
        e129("/account: shows the connected address, with Reconnect and Disconnect")
        e130("Sign-in expired or revoked: bot sends a Reconnect message; sending and reply checks pause; drafts are kept")
    end
    subgraph S01["Start menu and company selection (stages 0-1)"]
        e7(["/start (allowlist: owner only)"])
        e8{"New or existing project?"}
        e9("Enter project name")
        e10{"Find a company or have one?"}
        e11("Stage 1: Show 5-10 companies (contacted ones marked)")
        e12{"Select or Search again?"}
        e13("Optional new criteria; shown companies left out; no round limit")
        e15("Enter company name")
        e16{"Company in an earlier project?"}
        e20{"Proceed anyway or choose another?"}
        e21("Flag duplicate; link earlier projects")
        e19("Choose another: back to company list or name entry")
        e17("Link company to project")
    end
    subgraph SB["B: Stages 2-5"]
        e22("Stage 2: Research company profile")
        e23("Stage 3: Rank the 4 portfolios; top one pre-selected")
        e24{"Any portfolio above 50%?"}
        e30("No suitable portfolio: bot suggests Cancel")
        e31(["Cancelled (kept; reopen from A)"])
        e25{"Approve selection or Edit?"}
        e32("Add or remove portfolios (one or more)")
        e26("Stage 4: One-page brief as PDF (saved on the Pi)")
        e27("Stage 5: Find contacts, set To and CC, then draft email")
        e28{"Approve & Send, Refine or edit To / CC?"}
        e33("Revise draft with owner comment")
        e118{"Outlook connected?"}
        e120("Not connected: draft kept; run /setup, then send")
        e35("Send from school Outlook (log: owner, time)")
        e95{"Draft slides now?"}
        e36("Later: paused. Resume from A")
    end
    subgraph SA["A: Existing project"]
        e37("List outreach projects")
        e38{"Resume, reopen or follow up?"}
        e41("Resume at current stage, or reopen a cancelled project where it stopped")
        e39("Send a follow-up in the same thread: reminder, thank you or answer a query. Discard: re-draft or back to menu")
        e114("/update_status (only by command): meeting set, meeting done, partnered, declined")
    end
    subgraph SC["C: Stage 6, reply tracking and follow-ups"]
        e44("Stage 6: Build deck, agenda, talking points")
        e45{"Approve or Edit?"}
        e46("Change named slides only")
        e47(["Deck saved; project stays open for tracking"])
        e102("Bot checks each Outlook conversation for replies every 15 min (paused if sign-in expired)")
        e103{"Reply received?"}
        e104("Message owner (thread: replied). After answering, tracking goes on for every new reply")
        e109{"7 days since last email?"}
        e110("Bot drafts a reminder: Approve & Send, Refine or Skip (max 2). Skip: re-draft or menu")
    end

    e124 --> e125
    e125 --> e126
    e126 -->|"Yes"| e128
    e126 -->|"No"| e127
    e127 -.->|"New code"| e125

    e7 --> e8
    e8 -->|"New"| e9
    e8 -->|"Existing"| e37
    e9 --> e10
    e10 -->|"Find one"| e11
    e10 -->|"Have one"| e15
    e11 --> e12
    e12 -->|"Search again"| e13
    e13 --> e11
    e12 -->|"Select"| e16
    e15 --> e16
    e16 -->|"No"| e17
    e16 -->|"Yes"| e20
    e20 -->|"Proceed"| e21
    e21 --> e17
    e20 -->|"Choose another"| e19
    e19 -.-> e15
    e17 --> e22

    e22 -->|"Continue"| e23
    e23 --> e24
    e24 -->|"No"| e30
    e30 --> e31
    e24 -->|"Yes"| e25
    e25 -->|"Edit"| e32
    e32 --> e23
    e25 -->|"Approve (1+ selected)"| e26
    e26 -->|"Understand"| e27
    e27 --> e28
    e28 -->|"Refine"| e33
    e33 --> e27
    e28 -->|"Approve & Send"| e118
    e118 -->|"Yes"| e35
    e118 -->|"No"| e120
    e120 -.->|"after /setup"| e118
    e35 --> e95
    e95 -->|"Later"| e36
    e95 -->|"Now"| e44
    e36 -.-> e37
    e31 -.->|"Reopen"| e37

    e37 --> e38
    e38 -->|"Follow up"| e39
    e38 -->|"Resume / reopen"| e41
    e41 -.->|"stage 6"| e44

    e44 --> e45
    e45 -->|"Edit"| e46
    e46 --> e44
    e45 -->|"Approve"| e47
    e47 --> e102
    e102 --> e103
    e103 -->|"Yes"| e104
    e103 -->|"No"| e109
    e109 -->|"Yes"| e110
    e110 -->|"Sent or skipped"| e102
    e109 -->|"No: check again"| e102

    classDef bot fill:#DCEBFA,stroke:#2A6BB0,color:#13263A
    classDef decision fill:#FFF1C2,stroke:#C99A06,color:#3A2E00
    classDef endnode fill:#DFF3E0,stroke:#3C8D47,color:#173B1C
    classDef paused fill:#ECEFF2,stroke:#8A96A3,color:#2B333B
    class e124,e125,e129,e7,e9,e11,e13,e15,e17,e21,e22,e23,e26,e27,e32,e33,e35,e37,e39,e41,e114,e44,e46,e102,e104,e110 bot
    class e126,e8,e10,e12,e16,e20,e24,e25,e28,e118,e95,e38,e45,e103,e109 decision
    class e128,e47 endnode
    class e127,e130,e19,e30,e31,e120,e36 paused
```

## Steps by section

### Registration and account (all in Telegram)

The bot uses the owner's Gmail (SMTP and IMAP with an app password in `.env`) until NTU Outlook is approved; the Outlook steps (Microsoft sign-in link and device code) are optional, checklist Stage 12.

1. The owner sends `/setup`. Any other Telegram user is refused.
2. The bot checks the Gmail login without sending anything.
   - **Works:** "Gmail connected: <address>", with whether test mode is on.
   - **Rejected:** the bot lists the fix (new app password, update `.env`, restart) and asks for `/setup` again. Sending stays blocked.
3. `/account` shows the connected address, its state and test mode, with Reconnect and Disconnect.
4. If Gmail rejects the login later, the bot sends a Reconnect message; sending and reply checks pause and drafts are kept.

### Start menu and company selection (stages 0-1)

1. `/start` (owner only) → **New or existing project?**
   - **Existing** → go to A.
   - **New** → enter a project name → **Find a company or have one?**
2. **Find one** → Stage 1 shows 5-10 companies; companies in earlier projects are marked → **Select or Search again?**
   - **Search again:** optional new criteria; companies already shown are left out; no limit on rounds.
   - **Select** → duplicate check (step 4).
3. **Have one** → enter the company name → duplicate check (step 4).
4. **Company in an earlier project?**
   - **No** → link the company to the project → go to B.
   - **Yes** → **Proceed anyway or choose another?** Proceed flags the project as a duplicate and links the earlier projects; Choose another returns to the list or name entry.

### B: Stages 2-5

1. **Stage 2:** research the company profile → Continue.
2. **Stage 3:** rank the 4 portfolios by fit score; the top one is pre-selected.
   - No portfolio reaches 50% → "No suitable portfolio"; Cancel is suggested.
   - **Approve selection or Edit?** Edit adds or removes portfolios (one or more) and returns to the ranking.
3. **Stage 4:** one-page brief as a PDF (saved on the Pi) → Understand.
4. **Stage 5:** find contacts, set To and CC, then draft the email.
   - **Refine:** revise with the owner's comment, as many times as needed.
   - **Approve & Send** → **Outlook connected?**
     - **No:** the draft is kept; run `/setup`, then send.
     - **Yes:** send from the school Outlook; the send is logged with owner and time.
5. **Draft slides now?** Now → go to C. Later → the project pauses; resume from A.

Rules for B:

- **Back** (stages 2-5, until the email is sent; also `/back`): return to any earlier stage, 1 to 4. Saved outputs are reused. A new company deletes everything saved after it (the only time saved work is removed); new portfolios make new versions of the brief, email draft and deck and keep the old ones.
- **Find contacts** (Contact Finder agent): web search for publicly listed people in relevant roles, each with a source link and LinkedIn link. The owner can redirect the search. The bot never guesses email addresses; the owner picks the contact and confirms To and CC.
- **Add contact** (FR-CON-05): on the recipients step the owner types one line, "name, role, email, LinkedIn" (role and LinkedIn optional), then sets the contact as To or CC. LinkedIn links outside linkedin.com/in are dropped.
- **Sign-off** (FR-GML-09): drafts end at "Best regards,"; the bot notes under each draft that the owner's sign-off (with the MLDA logo) is added when sent. Emails go as HTML with a plain-text copy.
- **AI error** (NFR-INT-02): if an AI step fails, the bot says what failed and that the project is still at the same stage. After a button there is a Retry button; after typed text, the owner sends the same text again.
- **Cancel** at any stage: the project is kept, counts in the duplicate check and can be reopened from A.

### A: Existing project

1. List outreach projects → **Resume, reopen or follow up?**
   - **Resume / reopen:** continue at the current stage, or reopen a cancelled project where it stopped (stage 6 goes to C).
   - **Follow up:** send a follow-up in the same conversation: reminder, thank you or answer a query. Discard → re-draft or back to the menu.
2. **Documents** (on an opened project, when anything is saved): everything saved for the project, read-only. Each shows its latest version; Older versions lists the rest. The brief PDF, deck .pptx and meeting notes PDF are here too.
3. `/update_status` (command only): meeting set, meeting done, partnered, declined. Meeting done offers a thank-you email.

### C: Stage 6, reply tracking and follow-ups

1. **Stage 6:** build the deck, agenda and talking points → **Approve or Edit?** Edit changes only the named slides. The .pptx is sent with the deck text; **Download deck (.pptx)** sends it again. **Meeting notes PDF** downloads a separate PDF with the agenda, talking points and what each slide covers. If the .pptx cannot be built, the bot says why and sends a text outline file instead.
2. Approve → the deck is saved and the project stays open for tracking.
3. The bot checks each Outlook conversation for replies every 15 minutes (paused if the sign-in expired). **Reply received?**
   - **Yes:** message the owner (thread: replied), labelled "In the same thread" or "Separate email (new thread)", with the first lines of the reply. Buttons: View reply, Answer their query, Open project; Not related on a separate email; Reopen project (instead of Answer) on a cancelled project. Tracking continues for every new reply, also on cancelled projects.
   - **Delivery problem** (a message from Gmail's mailer-daemon): the owner is told, but it does not count as a reply.
   - **No** → **7 days since the last email?**
     - **Yes:** the bot drafts a reminder: Approve & Send, Refine or Skip (max 2 per project). Skip → re-draft or back to the menu.
     - **No:** check again.

## Commands

| Command | What it does |
| --- | --- |
| `/setup` | Register the bot and connect the school Outlook (owner only) |
| `/account` | Show the connected Outlook address; Reconnect or Disconnect |
| `/start` | Open the start menu: new or existing outreach project |
| `/status` | List the owner's projects with stage and status |
| `/update_status` | Set project status: meeting set, meeting done, partnered, declined |
| `/back` | Go back to an earlier stage (until the email is sent) |
| `/cancel` | Cancel the open project (it can be reopened) |

## MVP notes

The MVP page simulates the Microsoft sign-in, sending, the 15-minute reply check and the 7-day reminder (with buttons), and downloads the brief and deck instead of saving them on the Pi. Find contacts in the MVP suggests roles with search links instead of named people. The MVP also has a "A stranger messages the bot" button to show the allowlist refusal.
