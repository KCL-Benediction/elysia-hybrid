import asyncio
import importlib.util
from pathlib import Path
from unittest.mock import patch

import pytest

spec = importlib.util.spec_from_file_location('email_example', Path(__file__).resolve().parents[1] / 'docs' / 'Examples' / 'email_example.py')
example = importlib.util.module_from_spec(spec)
spec.loader.exec_module(example)


@pytest.fixture
def preview():
    return example.build_preview('teammate@example.com', 'Update', 'Ready.')


@pytest.fixture
def smtp_env(monkeypatch):
    for key, value in {'SMTP_HOST': 'smtp.example.com', 'SMTP_PORT': '465', 'SMTP_USERNAME': 'sender@example.com', 'SMTP_PASSWORD': 'test-only', 'SMTP_FROM': 'sender@example.com'}.items():
        monkeypatch.setenv(key, value)


def test_preview_and_denied_approval(preview):
    with patch.object(example.smtplib, 'SMTP_SSL') as smtp:
        assert preview['status'] == 'preview_only'
        assert asyncio.run(example.send_approved_preview(preview, False))['status'] == 'approval_required'
        smtp.assert_not_called()


def test_invalid_fields():
    assert example.build_preview('a@example.com,b@example.com', 'Update', 'Ready')['status'] == 'invalid_recipient'
    assert example.build_preview('a@example.com', 'Update\nBcc: b@example.com', 'Ready')['status'] == 'invalid_subject'


def test_invalid_preview(preview):
    with patch.object(example.smtplib, 'SMTP_SSL') as smtp:
        assert asyncio.run(example.send_approved_preview({**preview, 'extra': True}, True))['status'] == 'invalid_preview'
        smtp.assert_not_called()


def test_delivery(preview, smtp_env):
    with patch.object(example.smtplib, 'SMTP_SSL') as smtp:
        assert asyncio.run(example.send_approved_preview(preview, True))['status'] == 'sent'
        client = smtp.return_value.__enter__.return_value
        client.login.assert_called_once()
        client.send_message.assert_called_once()
        message = client.send_message.call_args.args[0]
        assert message['To'] == preview['to']
        assert message['Subject'] == preview['subject']


def test_missing_config(preview, smtp_env, monkeypatch):
    monkeypatch.delenv('SMTP_HOST')
    assert asyncio.run(example.send_approved_preview(preview, True))['status'] == 'configuration_missing'


@pytest.mark.parametrize('port', ['not-a-port', '0', '65536'])
def test_invalid_port(preview, smtp_env, monkeypatch, port):
    monkeypatch.setenv('SMTP_PORT', port)
    assert asyncio.run(example.send_approved_preview(preview, True))['status'] == 'configuration_invalid'


def test_delivery_failure(preview, smtp_env):
    with patch.object(example.smtplib, 'SMTP_SSL', side_effect=OSError('offline')):
        assert asyncio.run(example.send_approved_preview(preview, True))['status'] == 'send_failed'
