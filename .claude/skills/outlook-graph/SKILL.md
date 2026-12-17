---
name: outlook-graph
description: Use when working on auth/ (/setup, /account, token cache) or tools/outlook.py — MSAL device code sign-in, sending email through Microsoft Graph, reading replies by conversation, follow-ups in the same thread.
---

# NTU Outlook via MSAL + Microsoft Graph

Delegated access to Keane's own mailbox. Base URL `https://graph.microsoft.com/v1.0`.

## Sign-in (FR-ACC-04, 05, 07)

```python
cache = msal.SerializableTokenCache()          # load/save encrypted, see below
app = msal.PublicClientApplication(cfg.MS_CLIENT_ID,
        authority=f"https://login.microsoftonline.com/{cfg.MS_TENANT_ID}",
        token_cache=cache)
SCOPES = ["Mail.Send", "Mail.Read"]            # MSAL adds offline_access itself; passing it raises an error

flow = app.initiate_device_flow(scopes=SCOPES)  # send flow["verification_uri"] + flow["user_code"] to Telegram
result = await asyncio.to_thread(app.acquire_token_by_device_flow, flow)  # blocks until sign-in or expiry
```

- `"access_token" in result` → save cache, reply "Outlook connected: <address>" (address from `GET /me`, `mail` or `userPrincipalName`).
- Expired code (`expires_in` passed) → offer "Get a new code".
- `AADSTS65001` / `AADSTS90094` / "admin approval" in `error_description` → show the NTU admin approval message (FR-ACC-07).
- Every Graph call gets a token from `app.acquire_token_silent(SCOPES, account=app.get_accounts()[0])`. `None` or `invalid_grant` → mark Outlook disconnected and send Keane the Reconnect button (FR-ACC-06). Keep all drafts.
- `/account` → Reconnect (new device flow) or Disconnect (remove accounts, delete cache file).

## Token cache (NFR-SEC-03)

Encrypt with `cryptography.fernet.Fernet(cfg.TOKEN_ENCRYPTION_KEY)`; store at `data/msal_cache.bin`; write only when `cache.has_state_changed`. Never log tokens.

## Send (FR-EML-06, FR-ACC-03)

`sendMail` returns no ID, so create a draft first:

```
POST /me/messages            {subject, body:{contentType:"HTML", content}, toRecipients:[{emailAddress:{address}}], ccRecipients:[...]}
  → id, conversationId
POST /me/messages/{id}/send  → 202

Body and sign-off (FR-GML-09): build `content` with `tools.signoff.full_html(body, signoff)` from `OutgoingEmail.signoff`. Add each `signoff.images` item as an attachment `{"@odata.type": "#microsoft.graph.fileAttachment", "name": img.filename, "contentType": "image/<subtype>", "contentBytes": <base64>, "isInline": true, "contentId": img.cid}` so `cid:` links show. No sign-off (None): send the body as `contentType: "Text"`. Same for follow-up drafts.
```

Save `graph_message_id` and `conversation_id` on the email row, then insert `send_log`. If send fails, keep the email as draft and show the error. Sending limits (`ErrorExceededMessageLimit`, `MailboxConcurrency`, 429) → plain message, email stays unsent (NFR-INT-03).

## Replies (FR-TRK-01 to 05)

```
GET /me/messages?$filter=conversationId eq '{cid}'&$select=id,from,subject,bodyPreview,receivedDateTime,isDraft&$top=50
```

- Do not add `$orderby` with this filter (Graph can reject it); sort in Python.
- New reply = not draft, `from` is not Keane's address, id not in `seen_message`. Insert into `seen_message`, update `last_reply_at`, notify Keane with the preview and buttons. Check cancelled projects too (FR-TRK-05).
- Full text on demand: `GET /me/messages/{id}?$select=body,uniqueBody`.

## Follow-ups in the same thread (FR-FUP)

```
POST /me/messages/{latest_message_id}/createReply   → draft (keeps the thread)
PATCH /me/messages/{draft_id}  {body:{contentType:"HTML", content}}  (and toRecipients/ccRecipients if changed)
POST /me/messages/{draft_id}/send
```

Reminder replies to Keane's last sent message; thank-you and answers reply to the company's latest message.

## HTTP

Use one `requests.Session`, timeout 30 s. 429/503 → wait `Retry-After`, max 3 tries. 401 → refresh token once, then Reconnect flow.

## Tests

Mock Graph with the `responses` library; fixtures in `tests/fixtures/graph/`. Never call Graph in tests. The real-mailbox test is a `[You]` step.
