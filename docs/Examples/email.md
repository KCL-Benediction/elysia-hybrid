# Sending an Automated Email

Use Elysia to draft a single-recipient email, then let trusted application code deliver the exact user-approved preview over SMTP. The runnable implementation is [email_example.py](email_example.py).

!!! warning "Sending email is an external action"
    The registered tool cannot send email, even if the model is asked to do so. Never register the approval or SMTP delivery functions as tools. Use a test mailbox and keep credentials out of source control.

## Setup

Install Elysia following the [setup guide](../setting_up.md) and configure your language model. From the repository root run:

```bash
python docs/Examples/email_example.py
```

No SMTP settings are needed for previews. For actual delivery, export the following values in your shell or have your application load them from a secure configuration source:

```bash
export SMTP_HOST=smtp.example.com
export SMTP_PORT=465
export SMTP_USERNAME=sender@example.com
export SMTP_PASSWORD=your-app-password
export SMTP_FROM=sender@example.com
```

Replace placeholders with your provider settings. This example uses implicit TLS (SMTP_SSL), not STARTTLS. Use a provider-supported application credential or managed relay.

## Register the preview tool

```python
from elysia import Tree
from docs.Examples.email_example import send_email

async def draft():
    tree = Tree(tools=[send_email])
    return await tree.async_run(
        "Draft an email to teammate@example.com with subject 'Project update' "
        "saying the report is ready for review."
    )
```

The tool accepts only recipient, subject and body. A successful tool result has this shape:

```python
{
    'status': 'preview_only',
    'to': 'teammate@example.com',
    'subject': 'Project update',
    'body': 'The report is ready for review.',
}
```

## Complete the approval flow

The application must capture the actual tool result, retain a server-side snapshot and show its recipient, subject and body to the user. Do not treat the model's final text as an approval or accept replacement message fields from the client. The following standalone terminal example demonstrates explicit approval of a stored preview without relying on a particular Elysia response format:

```python
import asyncio
from docs.Examples.email_example import build_preview, send_approved_preview

async def confirm():
    stored = build_preview('teammate@example.com', 'Project update', 'The report is ready for review.')
    if stored['status'] != 'preview_only':
        return stored
    print('To:', stored['to'])
    print('Subject:', stored['subject'])
    print('Body:', stored['body'])
    approved = input('Type SEND to approve this exact email: ') == 'SEND'
    return await send_approved_preview(stored, approved)

if __name__ == '__main__':
    print(asyncio.run(confirm()))
```

Only type SEND if you actually intend to deliver the displayed message. In a web application, associate approvals with the authenticated user and stored preview ID, and consume approval once. The example helper validates shape and content, not identity or provenance; those are the responsibility of the trusted caller.

## Test without sending mail

Run `python -m pytest tests/test_email_example.py`. Tests mock SMTP and exercise approval, validation and delivery failures. No real mailbox is required.

## Troubleshooting

- `preview_only`: draft prepared; no SMTP connection made.
- `invalid_recipient` or `invalid_subject`: correct the address or remove header line breaks.
- `invalid_preview`: the stored preview is malformed or noncanonical.
- `approval_required`: the trusted application has not recorded explicit approval.
- `configuration_missing` or `configuration_invalid`: check SMTP settings and port (1–65535).
- `send_failed`: inspect provider TLS/authentication and recipient settings. A connection failure can leave delivery uncertain; do not blindly retry.
- `sent`: SMTP accepted the message, not necessarily delivered to the inbox.

## Production considerations

Authorize recipients, rate-limit sends, consume approval IDs once, add idempotency and audit metadata, and store credentials in a secret manager. Prefer provider-supported production authentication. Never log passwords or sensitive message content. Keep the approved preview immutable and do not expose the delivery helper to the agent.
