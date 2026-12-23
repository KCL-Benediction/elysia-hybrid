# Sending an Automated Email

This example demonstrates a preview-only Elysia tool and a separate, trusted SMTP delivery function. The language model cannot authorize delivery through the registered tool.

## Setup

Install Elysia using the [setup guide](../setting_up.md) and configure your model provider. Preview mode does not require SMTP credentials. For optional delivery, export the following values in your shell, replacing placeholders with your test mailbox settings:

```bash
export SMTP_HOST=smtp.example.com
export SMTP_PORT=465
export SMTP_USERNAME=sender@example.com
export SMTP_PASSWORD=your-app-password
export SMTP_FROM=sender@example.com
```

Use implicit TLS (SMTP_SSL), typically port 465, and never commit credentials. Providers requiring OAuth or STARTTLS need a different transport implementation.

## Preview with Elysia

From the repository root run:

```bash
python docs/Examples/email_example.py
```

The [companion script](email_example.py) registers only the async `send_email(to_address, subject, body)` tool using `Tree.add_tool`. It returns a structured preview, never connects to SMTP, and has no approval argument. A preview looks like:

```json
{"status":"preview_only","to":"teammate@example.com","subject":"Project update","body":"The report is ready for review."}
```

## Explicit delivery

To exercise delivery independently of the model with a test mailbox:

```bash
python docs/Examples/email_example.py --deliver
```

Enter the recipient, subject and body, inspect the displayed JSON, then type `SEND` to approve exactly those fields. Any other response cancels delivery. This CLI deliberately uses manually entered fields rather than treating model output as approval.

For an application integration, store a validated tool preview server-side, show that exact object to the authenticated user, and call `await send_approved_preview(stored_preview, approved=True)` only after trusted UI confirmation tied to that stored object. Never register this function or `_deliver` with Elysia. Shape validation alone does not establish provenance or prevent replay; production applications must bind approval to the stored draft and consume it once.

## Test without sending mail

```bash
python -m pytest tests/test_email_example.py
```

Tests mock SMTP and cover approval, validation and delivery. No live mailbox is needed.

## Troubleshooting

- `invalid_recipient`: use a simple single mailbox address, without display names or comma-separated recipients.
- `invalid_subject`: remove control characters from the subject.
- `invalid_preview`: use the validated stored preview.
- `approval_required`: delivery was not authorized.
- `configuration_missing`: set all five SMTP variables.
- `configuration_invalid`: check the port (1–65535) and message configuration.
- `send_failed`: check server, TLS, credentials and recipient policy. A network failure may leave delivery uncertain; do not blindly retry.
- `sent`: SMTP accepted the message; this is not proof of inbox delivery.

## Production considerations

Use recipient authorization or allowlists, rate limiting, one-time approvals, idempotency protection, a secret manager and audit metadata that excludes credentials and sensitive body content. The example is intentionally single-recipient and is not a bulk-mail workflow.
