# Sending an Automated Email

This example uses Elysia to **draft and preview** a single-recipient email. Only trusted application code, after explicit user approval, may send the stored preview over SMTP.

!!! warning "Sending email is an external action"
    Never expose a send/approval flag to the language model. Test with a mailbox you control and never commit SMTP credentials.

## Setup

Install Elysia using the [setup guide](../setting_up.md). The runnable companion is [`email_example.py`](email_example.py). For approved SMTP delivery, configure these environment variables in your application's environment:

```bash
SMTP_HOST=smtp.example.com
SMTP_PORT=465
SMTP_USERNAME=sender@example.com
SMTP_PASSWORD=your-app-password
SMTP_FROM=sender@example.com
```

Use your provider's SMTP-over-SSL settings (typically port 465). This example does not load `.env` automatically; export variables or load them in your application. Use an app-specific credential where available.

## Generate a preview

```python
from elysia import Tree, tool

@tool
async def preview_email(to_address: str, subject: str, body: str):
    """Preview only. See email_example.py for input validation."""
    return {"status": "preview_only", "to": to_address, "subject": subject, "body": body}

tree = Tree(tools=[preview_email])
response = await tree.async_run(
    "Draft an email to teammate@example.com with subject 'Project update' "
    "saying the report is ready for review. Preview only."
)
print(response)
```

For the validated implementation, run:

```bash
python docs/Examples/email_example.py
```

The tool returns a preview such as:

```python
{"status": "preview_only", "to": "teammate@example.com", "subject": "Project update", "body": "The report is ready for review."}
```

Elysia's overall response is not necessarily this dictionary. Your application must capture the **actual tool result**, display its exact fields to the user, and store it for approval. Do not construct an approval payload from a model-generated summary.

## Send only after approval

In a trusted UI or server handler, retrieve the stored preview associated with the current user and obtain a positive confirmation of the exact recipient, subject, and body. Then call the non-tool delivery function:

```python
from docs.Examples.email_example import send_approved_preview

# Example only: `stored_preview` must come from trusted application storage,
# and `user_confirmed` must come from your own approval UI, not the LLM.
result = await send_approved_preview(stored_preview, approved=user_confirmed)
print(result)
```

`send_approved_preview` is intentionally **not** decorated with `@tool` and is not registered with the Elysia tree. Do not pass a model-supplied approval flag. A production handler should also bind approval to a user/session, expire previews, prevent duplicate sends, and authorize recipients.

## Test without sending real mail

Run the isolated tests with SMTP mocked:

```bash
pytest tests/no_reqs/test_email_example.py -q
```

The tests cover preview-only behavior, rejection without approval, invalid previews, missing/invalid configuration, successful mocked delivery, and SMTP failure. They never contact a mail server.

## Status values

- `preview_only`: Draft created, no delivery attempted.
- `invalid_recipient`, `invalid_subject`, `invalid_body`: Invalid draft input.
- `approval_required`: No trusted confirmation was supplied.
- `invalid_preview`: Stored preview is malformed.
- `configuration_missing`, `configuration_invalid`: SMTP settings need attention.
- `send_failed`: SMTP connection or delivery failed.
- `sent`: SMTP server accepted the message, not a guarantee of inbox delivery.

## Production considerations

Add recipient authorization, rate limits, idempotency, audit metadata without sensitive content, and secret management. For production authentication, consider OAuth or a managed relay. The essential security boundary is that the model can **prepare** email, but only trusted application code can **send** it.
