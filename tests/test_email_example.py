import asyncio
import inspect
import smtplib
from unittest.mock import patch

import pytest

from docs.Examples.email_example import build_preview, send_email, send_approved_preview


@pytest.fixture
def preview():
    return build_preview('teammate@example.com', 'Update', 'Ready for review.')


@pytest.fixture
def smtp_env(monkeypatch):
    for key, value in {'SMTP_HOST': 'smtp.example.com', 'SMTP_PORT': '465', 'SMTP_USERNAME': 'sender@example.com', 'SMTP_PASSWORD': 'test-password', 'SMTP_FROM': 'sender@example.com'}.items():
        monkeypatch.setenv(key, value)


def test_preview_only():
    with patch('smtplib.SMTP_SSL') as smtp:
        result = asyncio.run(send_email('teammate@example.com', 'Update', 'Ready.'))
        assert result['status'] == 'preview_only'
        assert 'approved' not in inspect.signature(send_email).parameters
        smtp.assert_not_called()


def test_no_approval(preview):
    with patch('smtplib.SMTP_SSL') as smtp:
        assert asyncio.run(send_approved_preview(preview, False))['status'] == 'approval_required'
        assert asyncio.run(send_approved_preview(preview, 'yes'))['status'] == 'approval_required'
        smtp.assert_not_called()


@pytest.mark.parametrize('address', ['not-an-address', 'a@example.com,b@example.com', 'a@example.com\nBcc: b@example.com'])
def test_invalid_recipient(address):
    assert build_preview(address, 'Update', 'Ready')['status'] == 'invalid_recipient'


def test_invalid_subject():
    assert build_preview('a@example.com', 'Update\nBcc: b@example.com', 'Ready')['status'] == 'invalid_subject'


def test_invalid_preview(preview):
    with patch('smtplib.SMTP_SSL') as smtp:
        assert asyncio.run(send_approved_preview({**preview, 'extra': True}, True))['status'] == 'invalid_preview'
        smtp.assert_not_called()


def test_approved_send(preview, smtp_env):
    with patch('smtplib.SMTP_SSL') as smtp:
        session = smtp.return_value.__enter__.return_value
        session.send_message.return_value = {}
        result = asyncio.run(send_approved_preview(preview, True))
        assert result['status'] == 'sent'
        session.login.assert_called_once_with('sender@example.com', 'test-password')
        session.send_message.assert_called_once()
        message = session.send_message.call_args.args[0]
        assert str(message['To']) == preview['to']
        assert str(message['Subject']) == preview['subject']
        assert message.get_content().rstrip('\n') == preview['body']


def test_missing_config(preview, smtp_env, monkeypatch):
    monkeypatch.delenv('SMTP_HOST')
    assert asyncio.run(send_approved_preview(preview, True))['status'] == 'configuration_missing'


@pytest.mark.parametrize('port', ['bad', '0', '65536'])
def test_invalid_port(preview, smtp_env, monkeypatch, port):
    monkeypatch.setenv('SMTP_PORT', port)
    with patch('smtplib.SMTP_SSL') as smtp:
        assert asyncio.run(send_approved_preview(preview, True))['status'] == 'configuration_invalid'
        smtp.assert_not_called()


def test_smtp_failure(preview, smtp_env):
    with patch('smtplib.SMTP_SSL', side_effect=smtplib.SMTPException('failure')):
        assert asyncio.run(send_approved_preview(preview, True))['status'] == 'send_failed'
