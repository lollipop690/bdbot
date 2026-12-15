---
name: telegram-bot
description: Use when writing or changing anything in bot/ — handlers, commands, inline buttons, allowlist, error handler, job queue, or sending files in Telegram (python-telegram-bot v21+).
---

# Telegram layer (python-telegram-bot v21+)

## Rules

- Handlers stay thin: read the update, call an `orchestrator` function, render the result. No business logic or SQL in `bot/`.
- All handlers are `async`. Never block the event loop: run blocking work (MSAL device flow, ReportLab, python-pptx, sync HTTP) with `await asyncio.to_thread(...)`.
- Flow state (current project, awaited text input) lives in SQLite (`chat_state` table), not only in `context.user_data`, so it survives restarts.

## App setup

```python
app = (Application.builder().token(cfg.TELEGRAM_BOT_TOKEN).build())
app.add_handler(TypeHandler(Update, allowlist_guard), group=-1)   # FR-ACC-01
app.add_handler(CommandHandler("start", start))
# setup, account, status, update_status, back, cancel
app.add_handler(CallbackQueryHandler(on_button))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
app.add_error_handler(on_error)                                   # NFR-USE-02
app.run_polling()
```

Register the command list with `await app.bot.set_my_commands([...])` in `post_init` (TR-14). Accept `/update status` as text too (alias for `/update_status`).

## Allowlist (FR-ACC-01, NFR-SEC-02)

```python
async def allowlist_guard(update, context):
    user = update.effective_user
    if user is None or user.id not in cfg.ALLOWLIST_IDS:
        if update.effective_message:
            await update.effective_message.reply_text("Access not allowed.")
        raise ApplicationHandlerStop
```

Runs in group -1, so nothing else runs for strangers. Log the attempt (user ID only).

## Buttons

- `callback_data` max 64 bytes. Format: `<action>:<project_id>[:<arg>]`, e.g. `sel:12:3`, `back:12:s3`. Never put company names or free text in it; look them up by ID.
- Always `await query.answer()` first.
- Build keyboards in `bot/keyboards.py` only. Labels match the workflow doc exactly (Continue, Approve, Understand, Refine, Approve & Send, Search again, Proceed anyway, Choose another, Back, Cancel, Reopen).
- After a choice, edit the old message to remove its buttons, so old buttons cannot be pressed twice. Also reject a press if the project is no longer at that stage ("This step is closed.").

## Text and files

- Use `ParseMode.HTML`; escape all model and web text with `html.escape`.
- Message limit is 4096 characters: split long text on paragraph breaks.
- Long tasks: send "Working on it…", show `ChatAction.TYPING`, then edit the message with the result.
- Files: `await context.bot.send_document(chat_id, document=open(path, "rb"), filename=name)`.

## Background jobs

```python
app.job_queue.run_repeating(check_replies_job, interval=cfg.REPLY_CHECK_SECONDS, first=60)  # FR-TRK-01, 900 s
app.job_queue.run_daily(reminder_job, time=time(9, 0, tzinfo=ZoneInfo("Asia/Singapore")))  # FR-FUP-01
```

Jobs send to the owner's chat ID from config. Make intervals configurable so tests can use short ones.

## Errors (NFR-USE-02)

`on_error` logs the traceback, then tells Keane in plain words what failed and what to do next (retry button where it makes sense). Never show stack traces or secrets in Telegram.
