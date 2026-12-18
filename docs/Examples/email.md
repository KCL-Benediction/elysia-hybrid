# Sending an Automated Email

This example uses Elysia to prepare an email and trusted application code to deliver it using SMTP after explicit user approval. See the runnable [email_example.py](email_example.py) for the full implementation.

!!! warning "Sending email is an external action"
    The registered tool only previews messages. Never register the delivery or approval handler as an AI tool. Use a test mailbox and never commit credentials.

## Setup

Follow the [setup guide](../setting_up.md) to install Elysia and configure your model. Previewing does not require SMTP credentials. For approved delivery, configure these environment variables in your shell or secret manager:

```bash
export SMTP_HOST=smtp.example.com
export SMTP_PORT=465
export SMTP_USERNAME=sender@example.com
export SMTP_PASSWORD=your-app-password
export SMTP_FROM=sender@example.com
```

Use your provider's actual settings. This example uses implicit TLS (SMTP_SSL), not STARTTLS.

## Preview with Elysia

From the repository root, run:

```bash
python docs/Examples/email_example.py
```

The script registers only `send_email(to_address, subject, body)` and requests a preview through `Tree.async_run`. The tool returns a dictionary such as:

```python
{
    "status": "preview_only",
    "to": "teammate@example.com",
    "subject": "Project update",
    "body": "The report is ready for review.",
}
```

There is no approval argument in the model-facing tool and it never connects to SMTP.

## Complete the approval flow

In your application, capture the actual tool preview, store a server-side copy associated with the authenticated user, and display its recipient, subject and body. Only after the user confirms that exact content should your trusted handler call `send_approved_preview(stored_preview, approved=True)`. On rejection, call with `approved=False` or discard the preview. Do not accept replacement message fields or an approval flag from the model. Validation of the dictionary is not proof of consent; the application must enforce consent and prevent replay.

The handler validates the stored preview and delegates blocking SMTP work to a worker thread. The standalone script never calls the handler.

## Test without sending email

From the repository root:

```bash
python -m unittest discover -s tests -p 'test_email_example.py'
```

The tests mock SMTP and exercise preview, approval, invalid content, missing configuration and delivery behavior. No real mailbox is required.

## Troubleshooting

- `preview_only`: normal preview result.
- `invalid_recipient` / `invalid_subject`: correct the message fields.
- `approval_required`: the trusted handler has not recorded approval.
- `invalid_preview`: the stored preview has an invalid structure or content.
- `configuration_missing`: set the required SMTP environment variables.
- `configuration_invalid`: use a numeric port between 1 and 65535.
- `invalid_message`: check message headers and sender configuration.
- `send_failed`: check TLS, host, credentials and recipient acceptance.
- `sent`: SMTP accepted the message; this does not guarantee inbox delivery.

## Production considerations

Use recipient authorization or allowlists, rate limiting, single-use approvals and idempotency protection, managed credentials, provider-supported authentication (such as OAuth or a managed relay), and audit metadata that excludes sensitive content. Avoid bulk or unsolicited sending. Elysia prepares the message; the trusted application owns final approval and delivery.
