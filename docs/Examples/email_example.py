"""Preview email with Elysia; delivery requires separate trusted approval."""
import asyncio
import os
import smtplib
import ssl
from email.errors import HeaderParseError
from email.headerregistry import Address
from email.message import EmailMessage

from elysia import Tree, tool


def _valid_address(value):
    if not isinstance(value, str) or not value or any(c.isspace() for c in value):
        return False
    try:
        address = Address(addr_spec=value)
        return bool(address.username and address.domain and address.addr_spec == value)
    except (HeaderParseError, ValueError, IndexError):
        return False


def build_preview(to_address, subject, body):
    if not _valid_address(to_address):
        return {"status": "invalid_recipient"}
    if not isinstance(subject, str) or '\r' in subject or '\n' in subject:
        return {"status": "invalid_subject"}
    if not isinstance(body, str):
        return {"status": "invalid_body"}
    return {"status": "preview_only", "to": to_address, "subject": subject, "body": body}


@tool
async def preview_email(to_address: str, subject: str, body: str):
    """Prepare a single-recipient email for review; never send it."""
    return build_preview(to_address, subject, body)


def _deliver(preview):
    required = ("SMTP_HOST", "SMTP_PORT", "SMTP_USERNAME", "SMTP_PASSWORD", "SMTP_FROM")
    missing = [key for key in required if not os.environ.get(key)]
    if missing:
        return {"status": "configuration_missing", "missing": missing}
    try:
        port = int(os.environ["SMTP_PORT"])
        if not 1 <= port <= 65535:
            raise ValueError
    except ValueError:
        return {"status": "configuration_invalid", "field": "SMTP_PORT"}
    if not _valid_address(os.environ["SMTP_FROM"]):
        return {"status": "configuration_invalid", "field": "SMTP_FROM"}
    try:
        message = EmailMessage()
        message["From"] = os.environ["SMTP_FROM"]
        message["To"] = preview["to"]
        message["Subject"] = preview["subject"]
        message.set_content(preview["body"])
    except (ValueError, TypeError):
        return {"status": "invalid_preview"}
    try:
        with smtplib.SMTP_SSL(os.environ["SMTP_HOST"], port, context=ssl.create_default_context(), timeout=15) as smtp:
            smtp.login(os.environ["SMTP_USERNAME"], os.environ["SMTP_PASSWORD"])
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        return {"status": "send_failed", "error": type(exc).__name__}
    return {"status": "sent", "to": preview["to"]}


async def send_approved_preview(preview: dict, approved: bool = False):
    """Trusted handler only: pass the stored preview and authenticated approval."""
    if approved is not True:
        return {"status": "approval_required"}
    if not isinstance(preview, dict) or set(preview) != {"status", "to", "subject", "body"}:
        return {"status": "invalid_preview"}
    validated = build_preview(preview["to"], preview["subject"], preview["body"])
    if validated.get("status") != "preview_only" or validated != preview:
        return {"status": "invalid_preview"}
    return await asyncio.to_thread(_deliver, validated)


async def main():
    tree = Tree(branch_initialisation="empty", use_elysia_collections=False)
    tree.add_tool(preview_email)
    async for event in tree.async_run(
        "Draft an email to teammate@example.com with subject 'Project update' "
        "saying the report is ready for review. Preview only; do not send."
    ):
        if event is not None:
            print(event)


if __name__ == "__main__":
    asyncio.run(main())
