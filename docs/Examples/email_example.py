"""Runnable email preview example; only trusted application code may send."""
import asyncio
import os
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import parseaddr

from elysia import Tree, tool


def _preview(to_address: str, subject: str, body: str):
    _, recipient = parseaddr(to_address)
    if (not recipient or recipient.count('@') != 1 or recipient != to_address.strip()
            or any(c.isspace() for c in recipient) or not all(recipient.split('@'))):
        return {"status": "invalid_recipient", "to": to_address}
    if any(c in subject for c in '\r\n'):
        return {"status": "invalid_subject"}
    return {"status": "preview_only", "to": recipient, "subject": subject, "body": body}


@tool
async def send_email(to_address: str, subject: str, body: str):
    """Prepare an email preview without sending it."""
    return _preview(to_address, subject, body)


def _deliver_email(preview):
    required = ("SMTP_HOST", "SMTP_PORT", "SMTP_USERNAME", "SMTP_PASSWORD", "SMTP_FROM")
    missing = [key for key in required if not os.environ.get(key)]
    if missing:
        return {**preview, "status": "configuration_missing", "missing": missing}
    try:
        port = int(os.environ["SMTP_PORT"])
        if not 1 <= port <= 65535:
            raise ValueError("invalid port")
    except ValueError:
        return {**preview, "status": "configuration_invalid", "field": "SMTP_PORT"}
    try:
        message = EmailMessage()
        message["From"] = os.environ["SMTP_FROM"]
        message["To"] = preview["to"]
        message["Subject"] = preview["subject"]
        message.set_content(preview["body"])
    except (ValueError, TypeError):
        return {**preview, "status": "invalid_message"}
    try:
        with smtplib.SMTP_SSL(os.environ["SMTP_HOST"], port,
                              context=ssl.create_default_context(), timeout=15) as smtp:
            smtp.login(os.environ["SMTP_USERNAME"], os.environ["SMTP_PASSWORD"])
            refused = smtp.send_message(message)
            if refused:
                return {**preview, "status": "send_failed", "error": "RecipientRefused"}
    except (OSError, smtplib.SMTPException) as exc:
        return {**preview, "status": "send_failed", "error": type(exc).__name__}
    return {**preview, "status": "sent"}


async def send_approved_preview(preview: dict, approved: bool):
    """Trusted handler only: pass the stored preview that the user reviewed."""
    if approved is not True:
        return {"status": "approval_required"}
    if (not isinstance(preview, dict) or set(preview) != {"status", "to", "subject", "body"}
            or preview.get("status") != "preview_only"
            or not all(isinstance(preview[k], str) for k in ("to", "subject", "body"))):
        return {"status": "invalid_preview"}
    checked = _preview(preview["to"], preview["subject"], preview["body"])
    if checked != preview:
        return {"status": "invalid_preview"}
    return await asyncio.to_thread(_deliver_email, checked)


async def main():
    tree = Tree(tools=[send_email])
    response = await tree.async_run(
        "Draft an email to teammate@example.com with subject 'Project update' "
        "saying the report is ready for review. Preview only."
    )
    print(response)


if __name__ == "__main__":
    asyncio.run(main())
