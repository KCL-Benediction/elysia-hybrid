"""Preview email with Elysia; deliver only from trusted application code."""
import asyncio
import os
import smtplib
import ssl
from email.message import EmailMessage
from email.headerregistry import Address

from elysia import Tree, tool


def build_preview(to_address: str, subject: str, body: str):
    try:
        recipient = Address(addr_spec=to_address.strip())
        if not recipient.username or not recipient.domain or any(c in to_address for c in '\r\n'):
            raise ValueError('Invalid address')
    except ValueError:
        return {'status': 'invalid_recipient'}
    except IndexError:
        return {'status': 'invalid_recipient'}
    if any(c in subject for c in '\r\n'):
        return {'status': 'invalid_subject'}
    return {'status': 'preview_only', 'to': recipient.addr_spec, 'subject': subject, 'body': body}


@tool
async def send_email(to_address: str, subject: str, body: str):
    """Prepare an email preview only. This tool cannot send mail."""
    return build_preview(to_address, subject, body)


def _deliver(preview):
    required = ('SMTP_HOST', 'SMTP_PORT', 'SMTP_USERNAME', 'SMTP_PASSWORD', 'SMTP_FROM')
    missing = [key for key in required if not os.environ.get(key)]
    if missing:
        return {**preview, 'status': 'configuration_missing', 'missing': missing}
    try:
        port = int(os.environ['SMTP_PORT'])
        if not 1 <= port <= 65535:
            raise ValueError('Invalid port')
    except ValueError:
        return {**preview, 'status': 'configuration_invalid', 'field': 'SMTP_PORT'}
    try:
        message = EmailMessage()
        sender = Address(addr_spec=os.environ['SMTP_FROM'])
        if not sender.username or not sender.domain:
            raise ValueError('Invalid sender')
        message['From'] = sender
        message['To'] = preview['to']
        message['Subject'] = preview['subject']
        message.set_content(preview['body'])
    except (ValueError, IndexError):
        return {**preview, 'status': 'configuration_invalid', 'field': 'SMTP_FROM'}
    try:
        with smtplib.SMTP_SSL(os.environ['SMTP_HOST'], port, context=ssl.create_default_context(), timeout=15) as smtp:
            smtp.login(os.environ['SMTP_USERNAME'], os.environ['SMTP_PASSWORD'])
            refused = smtp.send_message(message)
            if refused:
                return {**preview, 'status': 'send_failed', 'error': 'recipient_refused'}
    except (OSError, smtplib.SMTPException) as exc:
        return {**preview, 'status': 'send_failed', 'error': type(exc).__name__}
    return {**preview, 'status': 'sent'}


async def send_approved_preview(preview: dict, approved: bool):
    """Trusted handler only: pass the stored, exact user-reviewed preview."""
    if approved is not True:
        return {'status': 'approval_required'}
    if not isinstance(preview, dict) or set(preview) != {'status', 'to', 'subject', 'body'} or preview.get('status') != 'preview_only':
        return {'status': 'invalid_preview'}
    if not all(isinstance(preview[key], str) for key in ('to', 'subject', 'body')):
        return {'status': 'invalid_preview'}
    snapshot = dict(preview)
    if build_preview(snapshot['to'], snapshot['subject'], snapshot['body']) != snapshot:
        return {'status': 'invalid_preview'}
    return await asyncio.to_thread(_deliver, snapshot)


async def main():
    tree = Tree(tools=[send_email])
    response = await tree.async_run(
        "Draft an email to teammate@example.com with subject 'Project update' "
        "saying the report is ready for review. Preview only; do not send."
    )
    print(response)
    # Delivery is deliberately not registered as a tool or invoked here.


if __name__ == '__main__':
    asyncio.run(main())
