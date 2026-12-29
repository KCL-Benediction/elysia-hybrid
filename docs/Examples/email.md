# Sending an Automated Email

Elysia can prepare an email using a custom tool. Trusted application code handles approval and SMTP delivery separately. The model-facing tool has no approval parameter or delivery capability.

## Setup

Install Elysia and configure your models using the [setup guide](../setting_up.md). No SMTP credentials are required to preview a message. For approved delivery, configure these environment variables in your trusted application process (example values only):

```bash
export SMTP_HOST=smtp.example.com
export SMTP_PORT=465
export SMTP_USERNAME=sender@example.com
export SMTP_FROM=sender@example.com
# Supply SMTP_PASSWORD securely through your secret manager or shell environment.
```

The example uses implicit TLS (SMTP_SSL), typically port 465, not STARTTLS on port 587. Use a test mailbox and never commit real credentials.

## Run the preview example

From the repository root:

```bash
python docs/Examples/email_example.py
```

The [companion script](email_example.py) is the canonical implementation. It registers the preview-only tool using the standard Elysia API:

```python
from elysia import Tree
from email_example import send_email

tree = Tree()
tree.add_tool(send_email)
response, objects = tree('Draft an email to teammate@example.com with subject Project update saying the report is ready for review.')
print(response)
print(objects)
```

For the imports above, run from `docs/Examples` with Elysia installed. A tool result can contain the following preview:

```python
{
    'status': 'preview_only',
    'to': 'teammate@example.com',
    'subject': 'Project update',
    'body': 'The report is ready for review.',
}
```

## Complete the approval flow

Store the structured preview returned by the tool in trusted application state, display its recipient, subject and body, and obtain explicit approval for that exact message. Do not infer approval from model text or accept replacement message fields from an approval request. Call the undecorated `send_approved_preview` helper only from your trusted approval handler:

```python
from email_example import send_approved_preview

async def on_approval(stored_preview, user_confirmed):
    return await send_approved_preview(stored_preview, approved=user_confirmed)
```

The application is responsible for authenticating the approver and binding the confirmation to the stored preview. The helper validates structure and fields, but cannot authenticate a human or detect a valid-looking substitution on its own. Never register this helper or the SMTP delivery function as an Elysia tool. The runnable example does not send real mail.

## Test without sending mail

From the repository root:

```bash
python -m pytest tests/test_email_example.py -q
```

The regression tests use a mocked SMTP client and cover preview safety, approval, invalid fields, configuration and delivery failures.

## Troubleshooting

- `preview_only`: normal preview result; no SMTP connection was made.
- `invalid_recipient`: supply one plain email address.
- `invalid_subject`: remove carriage returns and newlines.
- `approval_required`: explicit trusted confirmation is absent.
- `invalid_preview`: the stored preview is malformed or contains invalid fields.
- `configuration_missing`: set the reported SMTP variables.
- `configuration_invalid`: check the port (1–65535) and sender address.
- `send_failed`: check server availability, TLS support and authentication. Do not blindly retry an ambiguous delivery failure.
- `sent`: SMTP accepted the message; this does not guarantee inbox delivery.

## Production considerations

Authenticate and authorize the approver, restrict recipients, protect credentials, bind approval to an immutable stored preview, prevent duplicate sends, rate-limit delivery and keep audit metadata without logging message content or credentials. Prefer provider-supported production authentication such as OAuth or a managed relay. This example demonstrates the boundary between model preparation and trusted delivery; it is not a production mail service.
