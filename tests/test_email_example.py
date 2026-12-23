import asyncio
import importlib.util
from pathlib import Path
from unittest.mock import patch

import pytest

spec = importlib.util.spec_from_file_location("email_example", Path(__file__).resolve().parents[1] / "docs/Examples/email_example.py")
example = importlib.util.module_from_spec(spec)
spec.loader.exec_module(example)


@pytest.fixture
def preview():
    return example.make_preview("recipient@example.com", "Test", "Body")


@pytest.fixture
def smtp_env(monkeypatch):
    for key, value in {"SMTP_HOST": "smtp.example.com", "SMTP_PORT": "465", "SMTP_USERNAME": "sender@example.com", "SMTP_PASSWORD": "placeholder", "SMTP_FROM": "sender@example.com"}.items():
        monkeypatch.setenv(key, value)


def test_preview_and_denied_approval(preview):
    with patch.object(example.smtplib, "SMTP_SSL") as smtp:
        assert preview["status"] == "preview_only"
        assert asyncio.run(example.send_approved_preview(preview, False))["status"] == "approval_required"
        smtp.assert_not_called()


@pytest.mark.parametrize("address", ["bad", "a@example.com,b@example.com", "a@example.com\nBcc: b@example.com"])
def test_invalid_recipient(address):
    assert example.make_preview(address, "Test", "Body")["status"] == "invalid_recipient"


def test_header_injection():
    assert example.make_preview("a@example.com", "Test\nBcc: b@example.com", "Body")["status"] == "invalid_subject"


def test_invalid_preview(preview):
    preview["subject"] = None
    assert asyncio.run(example.send_approved_preview(preview, True))["status"] == "invalid_preview"


def test_approved_delivery(preview, smtp_env):
    with patch.object(example.smtplib, "SMTP_SSL") as ssl_client:
        smtp = ssl_client.return_value.__enter__.return_value
        smtp.send_message.return_value = {}
        assert asyncio.run(example.send_approved_preview(preview, True))["status"] == "sent"
        message = smtp.send_message.call_args.args[0]
        assert message["To"] == preview["to"]
        assert message["Subject"] == preview["subject"]
        assert message.get_content().rstrip("\n") == preview["body"]
        smtp.send_message.assert_called_once()


def test_invalid_port(preview, smtp_env, monkeypatch):
    monkeypatch.setenv("SMTP_PORT", "70000")
    with patch.object(example.smtplib, "SMTP_SSL") as smtp:
        assert asyncio.run(example.send_approved_preview(preview, True))["status"] == "configuration_invalid"
        smtp.assert_not_called()


def test_missing_config(preview, smtp_env, monkeypatch):
    monkeypatch.delenv("SMTP_HOST")
    assert asyncio.run(example.send_approved_preview(preview, True))["status"] == "configuration_missing"


def test_smtp_failure(preview, smtp_env):
    with patch.object(example.smtplib, "SMTP_SSL", side_effect=example.smtplib.SMTPException("failure")):
        assert asyncio.run(example.send_approved_preview(preview, True))["status"] == "send_failed"
