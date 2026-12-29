# Sending an Automated Email

Elysia can draft a single-recipient email. The runnable [companion script](email_example.py) separates the model-facing preview from trusted SMTP delivery.

!!! warning "Sending email is an external action"
    Never register the delivery function as a tool or accept model-generated approval. Use a test mailbox you control and never commit credentials.

## Setup

Install Elysia using the [setup guide](../setting_up.md) and configure your language model. SMTP is not required for previews. For approved delivery, configure your application environment with `SMTP_HOST`, `SMTP_PORT` (typically 465 for implicit TLS), `SMTP_USERNAME`, `SMTP_PASSWORD`, and `SMTP_FROM`. Use provider-specific credentials and a secure secret store. The script does not explicitly load a `.env` file.

## Run the preview

From the repository root:

```bash
python docs/Examples/email_example.py
```

The script uses the actual Tree API: instantiate a tree, register the preview tool with `add_tool`, and iterate the asynchronous event stream. Only the preview tool is registered.

```python
from elysia import Tree
from docs.Examples.email_example import preview_email

async def draft():
    tree = Tree(branch_initialisation="empty", use_elysia_collections=False)
    tree.add_tool(preview_email)
    async for event in tree.async_run(
        "Draft a project update to teammate@example.com. Preview only."
    ):
        if event is not None:
            print(event)
```

The underlying preview data looks like:

```python
{"status": "preview_only", "to": "teammate@example.com",
 "subject": "Project update", "body": "The report is ready for review."}
```

The stream contains Elysia event envelopes, not necessarily this dictionary directly. Capture the actual preview tool result in trusted application storage; preserve exactly the recipient, subject and body, excluding framework metadata such as `_REF_ID`. Display these exact fields for confirmation. Do not reconstruct the preview from a model-generated summary.

## Approved delivery

In your trusted UI or server handler, authenticate the user, retrieve the stored preview by its application-owned identifier, and obtain explicit confirmation of that exact message. Consume the approval once before calling:

```python
from docs.Examples.email_example import send_approved_preview

# These values must come from trusted application storage and UI.
# Never accept a replacement preview or approval boolean from the model.
async def deliver_confirmed(stored_preview, user_confirmed):
    return await send_approved_preview(stored_preview, approved=user_confirmed)
```

The helper validates the preview again and moves blocking SMTP work off the async event loop. The standalone script never calls it. The helper is not an authentication or replay-protection system: production callers must bind approvals to a specific user/session and immutable preview, expire them, prevent duplicates, and authorize recipients. Do not automatically retry ambiguous SMTP failures.

## Offline tests

```bash
pytest -q tests/no_reqs/test_email_example.py
```

SMTP is mocked; no real email is sent. The isolated tests stub Elysia, so they do not require a model provider. Also run the preview script with configured model credentials for integration validation.

## Result statuses

- `preview_only`: no delivery attempted.
- `invalid_recipient`, `invalid_subject`, `invalid_body`: correct the draft inputs.
- `approval_required`: explicit trusted confirmation is absent.
- `invalid_preview`: stored preview is malformed.
- `configuration_missing`, `configuration_invalid`: check SMTP environment, port and sender.
- `send_failed`: SMTP failed; inspect provider configuration and delivery logs before retrying.
- `sent`: SMTP accepted the message, not a guarantee of inbox delivery.

For production, use recipient authorization, rate limits, idempotency, secure secrets, provider-supported authentication (such as OAuth or a managed relay), and audit metadata without credentials or sensitive message content.
