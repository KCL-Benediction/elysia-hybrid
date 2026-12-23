"""Runnable email example. Only trusted CLI code can authorize delivery."""
import asyncio
import os
import re
import smtplib
import ssl
from email.message import EmailMessage

from elysia import Tree, tool


def make_preview(to_address, subject, body):
    # Deliberately accept only simple single mailbox addresses in this example.
    if not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", to_address):
        return {"status": "invalid_recipient"}
    if any(ord(c) < 32 or ord(c) == 127 for c in subject):
        return {"status": "invalid_subject"}
    return {"status": "preview_only", "to": to_address, "subject": subject, "body": body}


@tool
async def send_email(to_address: str, subject: str, body: str):
    """Prepare a single-recipient email preview. Never deliver mail."""
    return make_preview(to_address, subject, body)


def _deliver(preview):
    required = ("SMTP_HOST", "SMTP_PORT", "SMTP_USERNAME", "SMTP_PASSWORD", "SMTP_FROM")
    missing = [key for key in required if not os.environ.get(key)]
    if missing:
        return {"status": "configuration_missing", "missing": missing}
    try:
        port = int(os.environ["SMTP_PORT"])
        if not 1 <= port <= 65535:
            raise ValueError
        message = EmailMessage()
        message["From"] = os.environ["SMTP_FROM"]
        message["To"] = preview["to"]
        message["Subject"] = preview["subject"]
        message.set_content(preview["body"])
    except (ValueError, UnicodeError):
        return {"status": "configuration_invalid"}
    try:
        with smtplib.SMTP_SSL(os.environ["SMTP_HOST"], port, context=ssl.create_default_context(), timeout=15) as smtp:
            smtp.login(os.environ["SMTP_USERNAME"], os.environ["SMTP_PASSWORD"])
            refused = smtp.send_message(message, to_addrs=[preview["to"]])
            if refused:
                return {"status": "send_failed", "error": "recipient_refused"}
    except (OSError, smtplib.SMTPException) as exc:
        return {"status": "send_failed", "error": type(exc).__name__}
    return {"status": "sent"}


async def send_approved_preview(preview: dict, approved: bool):
    """Trusted application entry point; never register as an Elysia tool."""
    if approved is not True:
        return {"status": "approval_required"}
    if not isinstance(preview, dict) or set(preview) != {"status", "to", "subject", "body"} or preview.get("status") != "preview_only":
        return {"status": "invalid_preview"}
    if not all(isinstance(preview[k], str) for k in ("to", "subject", "body")):
        return {"status": "invalid_preview"}
    checked = make_preview(preview["to"], preview["subject"], preview["body"])
    if checked != preview:
        return {"status": "invalid_preview"}
    return await asyncio.to_thread(_deliver, checked)


async def main():
    import argparse
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deliver", action="store_true", help="Review a manually entered email and optionally send it")
    args = parser.parse_args()
    if args.deliver:
        preview = make_preview(input("Recipient: "), input("Subject: "), input("Body: "))
        print(json.dumps(preview, indent=2))
        if preview["status"] != "preview_only":
            return
        approved = input("Type SEND to deliver exactly this email: ") == "SEND"
        print(await send_approved_preview(preview, approved))
        return
    tree = Tree()
    tree.add_tool(send_email)
    response = await tree.async_run("Draft an email to teammate@example.com with subject 'Project update' saying the report is ready for review. Preview only.")
    print(response)


if __name__ == "__main__":
    asyncio.run(main())
