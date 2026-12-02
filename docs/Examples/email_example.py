"""Runnable companion to docs/Examples/email.md.

The model-facing tool can only preview. A trusted application handler must
obtain explicit approval of the stored preview before calling delivery code.
Configure SMTP_* variables only when sending real mail.
"""

import os
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import parseaddr

from elysia import Tree, tool


def _valid_address(address: str) -> bool:
    if not isinstance(address, str) or not address or "\r" in address or "\n" in address:
        return False
    _, parsed = parseaddr(address)
    return parsed == address.strip() == address and "@" in parsed


@tool
async def send_email(to_address: str, subject: str, body: str):
    """Prepare a preview only. This tool never sends mail."""
    if not _valid_address(to_address):
        return {"status": "invalid_recipient", "to": to_address}
    if not isinstance(subject, str) or not isinstance(body, str) or "\r" in subject or "\n" in subject:
        return {"status": "invalid_message"}
    return {"status": "preview_only", "to": to_address, "subject": subject, "body": body}


async def _deliver_email(preview: dict):
    """Internal SMTP operation; never register this function as an Elysia tool."""
    required = ("SMTP_HOST", "SMTP_PORT", "SMTP_USERNAME", "SMTP_PASSWORD", "SMTP_FROM")
    missing = [key for key in required if not os.environ.get(key)]
    if missing:
        return {"status": "configuration_missing", "missing": missing, **preview}
    try:
        port = int(os.environ["SMTP_PORT"])
        if not 1 <= port <= 65535:
            raise ValueError("invalid port")
    except ValueError:
        return {"status": "configuration_invalid", "field": "SMTP_PORT", **preview}
    if not _valid_address(os.environ["SMTP_FROM"]):
        return {"status": "configuration_invalid", "field": "SMTP_FROM", **preview}

    message = EmailMessage()
    message["From"] = os.environ["SMTP_FROM"]
    message["To"] = preview["to"]
    message["Subject"] = preview["subject"]
    message.set_content(preview["body"])
    try:
        with smtplib.SMTP_SSL(
            os.environ["SMTP_HOST"], port, context=ssl.create_default_context(), timeout=15
        ) as smtp:
            smtp.login(os.environ["SMTP_USERNAME"], os.environ["SMTP_PASSWORD"])
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        return {"status": "send_failed", "error": type(exc).__name__, **preview}
    return {"status": "sent", **preview}


async def send_approved_preview(preview: dict, approved: bool):
    """Invoke only in a trusted handler after the user approves its stored preview.

    Do not accept the preview or approval boolean from an LLM tool call.
    """
    if not approved:
        return {"status": "approval_required"}
    if (
        not isinstance(preview, dict)
        or set(preview) != {"status", "to", "subject", "body"}
        or preview.get("status") != "preview_only"
        or not _valid_address(preview["to"])
        or not isinstance(preview["subject"], str)
        or not isinstance(preview["body"], str)
        or "\r" in preview["subject"]
        or "\n" in preview["subject"]
    ):
        return {"status": "invalid_preview"}
    return await _deliver_email(preview)


async def main():
    tree = Tree(tools=[send_email])
    response = await tree.async_run(
        "Draft an email to teammate@example.com with subject 'Project update' "
        "saying the report is ready for review. Preview only; do not send."
    )
    print(response)
    # Approval and delivery must occur in a separate, trusted UI handler.


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
