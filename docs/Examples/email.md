# Sending an Automated Email

This example uses Elysia to **draft and preview** an email. Only trusted application code can send an explicitly approved preview. The runnable implementation is [`email_example.py`](email_example.py).

!!! warning "Sending email is an external action"
    Never expose SMTP delivery or an `approved` argument as a model-callable tool. Test with a mailbox you control. Do not commit credentials or log message contents.

## Setup

Install Elysia using the [setup guide](../setting_up.md) and configure your LLM provider. To enable delivery, supply these environment variables to the process (a `.env` file is not loaded automatically by this example):

```bash
SMTP_HOST=smtp.example.com
SMTP_PORT=465
SMTP_USERNAME=sender@example.com
SMTP_PASSWORD=your-app-password
SMTP_FROM=sender@example.com
```

Use your provider's actual values and an application-specific credential where supported. This example uses implicit TLS (`SMTP_SSL`), commonly on port 465, not STARTTLS on port 587.

## Model-facing preview tool

The registered tool has no sending capability:

```python
from elysia import Tree, tool

@tool
async def send_email(to_address: str, subject: str, body: str):
    # See email_example.py for recipient and header validation.
    return {"status": "preview_only", "to": to_address,
            "subject": subject, "body": body}

# Register only the preview tool, never the SMTP delivery function.
tree = Tree(tools=[send_email])
response = await tree.async_run(
    "Draft an email to teammate@example.com with subject 'Project update' "
    "saying the report is ready for review. Preview only; do not send."
)
print(response)
```

For a validated, runnable version, run `python docs/Examples/email_example.py` from the repository root after installing the package and configuring your LLM provider. This does **not** send mail.

A tool preview has this shape:

```python
{
    "status": "preview_only",
    "to": "teammate@example.com",
    "subject": "Project update",
    "body": "The report is ready for review.",
}
```

## Complete the approval flow

1. In trusted application code, capture and store the exact validated preview returned by the tool. Do not accept a new preview object from the model at approval time.
2. Display recipient, subject, and body to the user.
3. Require an explicit user confirmation in your UI, associated with that stored preview.
4. In the trusted approval handler, call `send_approved_preview(stored_preview, approved=True)` from `email_example.py`. Never register this helper or `_deliver_email` as a tool.
5. Record the result. `sent` means the SMTP server accepted the message, not that the recipient read it.

For example, **inside a trusted UI approval handler only**:

```python
# stored_preview must come from application storage, not from the LLM
# or an untrusted request body. approved must come from the UI decision.
result = await send_approved_preview(stored_preview, approved=user_confirmed)
print(result)
```

The `approved` boolean alone is not an authentication or authorization mechanism. A production handler must authenticate the user, authorize the recipient, bind approval to the exact stored preview, and prevent repeated sends.

## Test safely

Mock `smtplib.SMTP_SSL` rather than sending real email. Important cases:

- Preview returns `preview_only` and never opens an SMTP connection.
- Missing SMTP settings return `configuration_missing` only during approved delivery.
- Invalid recipient, header newline, invalid port, or sender settings are rejected.
- Unapproved or malformed previews return `approval_required` or `invalid_preview`.
- An approved, stored preview invokes SMTP login and `send_message` once.
- SMTP errors return `send_failed` without exposing credentials.

## Troubleshooting

| Status | Meaning |
| --- | --- |
| `preview_only` | Draft ready for review; nothing sent. |
| `invalid_recipient` / `invalid_message` | Invalid address or unsafe message fields. |
| `approval_required` / `invalid_preview` | No trusted approval or malformed stored preview. |
| `configuration_missing` / `configuration_invalid` | Check SMTP environment variables and port. |
| `send_failed` | Check credentials, TLS, host, and provider policy. |
| `sent` | SMTP accepted the message. |

## Production considerations

Restrict recipients, rate-limit requests, add idempotency and audit metadata, protect credentials in a secret manager, and prefer your provider's production authentication method. The central rule is that **Elysia prepares the email; trusted application code owns approval and delivery**. Avoid bulk or unsolicited sending.
