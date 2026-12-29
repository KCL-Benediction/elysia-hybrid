"""Runnable email preview example; SMTP delivery is not a model tool."""
import asyncio
import os
import smtplib
import ssl
from email.headerregistry import Address
from email.message import EmailMessage

from elysia import Tree, tool


def build_preview(to_address: str, subject: str, body: str):
    try:
        recipient = to_address.strip()
        address = Address(addr_spec=recipient)
        if not address.username or not address.domain or address.addr_spec != recipient:
            raise ValueError('Expected a single plain address')
    except (ValueError, TypeError):
        return {'status': 'invalid_recipient'}
    if '\r' in subject or '\n' in subject:
        return {'status': 'invalid_subject'}
    return {'status': 'preview_only', 'to': recipient, 'subject': subject, 'body': body}


@tool
async def send_email(to_address: str, subject: str, body: str):
    """Prepare a single-recipient email preview. This tool cannot send mail."""
    return build_preview(to_address, subject, body)


def _deliver(preview):
    required = ('SMTP_HOST', 'SMTP_PORT', 'SMTP_USERNAME', 'SMTP_PASSWORD', 'SMTP_FROM')
    missing = [key for key in required if not os.environ.get(key)]
    if missing:
        return {**preview, 'status': 'configuration_missing', 'missing': missing}
    try:
        port = int(os.environ['SMTP_PORT'])
        if not 1 <= port <= 65535:
            raise ValueError('invalid port')
    except ValueError:
        return {**preview, 'status': 'configuration_invalid', 'field': 'SMTP_PORT'}
    try:
        message = EmailMessage()
        message['From'] = Address(addr_spec=os.environ['SMTP_FROM'])
        message['To'] = preview['to']
        message['Subject'] = preview['subject']
        message.set_content(preview['body'])
    except (ValueError, TypeError):
        return {**preview, 'status': 'configuration_invalid', 'field': 'message_headers'}
    try:
        with smtplib.SMTP_SSL(os.environ['SMTP_HOST'], port, context=ssl.create_default_context(), timeout=15) as smtp:
            smtp.login(os.environ['SMTP_USERNAME'], os.environ['SMTP_PASSWORD'])
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        return {**preview, 'status': 'send_failed', 'error': type(exc).__name__}
    return {**preview, 'status': 'sent'}


async def send_approved_preview(preview: dict, approved: bool):
    """Trusted caller must supply its stored, user-approved preview, never model approval."""
    if approved is not True:
        return {'status': 'approval_required'}
    if not isinstance(preview, dict) or set(preview) != {'status', 'to', 'subject', 'body'}:
        return {'status': 'invalid_preview'}
    if not all(isinstance(value, str) for value in preview.values()):
        return {'status': 'invalid_preview'}
    validated = build_preview(preview['to'], preview['subject'], preview['body'])
    if validated.get('status') != 'preview_only' or validated != preview:
        return {'status': 'invalid_preview'}
    return await asyncio.to_thread(_deliver, validated)


def main():
    tree = Tree()
    tree.add_tool(send_email)
    response, objects = tree('Draft an email to teammate@example.com with subject Project update saying the report is ready for review. Preview only.')
    print(response)
    print(objects)
    # The application must store and display the exact preview before approval.
    # Never register send_approved_preview as a tool.


if __name__ == '__main__':
    main()
