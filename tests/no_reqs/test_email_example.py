"""SMTP-safe tests for the documentation example."""

import asyncio
import importlib.util
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest


@pytest.fixture
def example():
    # Stub the decorator and Tree so this test does not need a model/provider.
    import sys
    from types import ModuleType
    module = ModuleType("elysia")
    module.tool = lambda function: function
    module.Tree = object
    path = Path(__file__).resolve().parents[2] / "docs/Examples/email_example.py"
    spec = importlib.util.spec_from_file_location("email_example_under_test", path)
    loaded = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"elysia": module}):
        spec.loader.exec_module(loaded)
    return loaded


@pytest.fixture
def smtp_env(monkeypatch):
    for key, value in {
        "SMTP_HOST": "smtp.example.com", "SMTP_PORT": "465",
        "SMTP_USERNAME": "sender@example.com", "SMTP_PASSWORD": "fake-password",
        "SMTP_FROM": "sender@example.com",
    }.items():
        monkeypatch.setenv(key, value)


def run(coro):
    return asyncio.run(coro)


def preview():
    return {"status": "preview_only", "to": "teammate@example.com", "subject": "Update", "body": "Ready."}


def test_preview_never_connects(example):
    with patch("smtplib.SMTP_SSL") as smtp:
        assert run(example.preview_email("teammate@example.com", "Update", "Ready.")) == preview()
        assert run(example.preview_email("Name <a@example.com>", "x", "y"))["status"] == "invalid_recipient"
        assert run(example.preview_email("a@example.com", "bad\nsubject", "y"))["status"] == "invalid_subject"
        smtp.assert_not_called()


def test_approval_required(example, smtp_env):
    with patch("smtplib.SMTP_SSL") as smtp:
        assert run(example.send_approved_preview(preview()))["status"] == "approval_required"
        smtp.assert_not_called()


def test_invalid_preview(example, smtp_env):
    with patch("smtplib.SMTP_SSL") as smtp:
        assert run(example.send_approved_preview({**preview(), "to": "other@example.com\nBcc: x@example.com"}, True))["status"] == "invalid_preview"
        assert run(example.send_approved_preview({**preview(), "extra": 1}, True))["status"] == "invalid_preview"
        smtp.assert_not_called()


def test_missing_and_invalid_configuration(example, monkeypatch, smtp_env):
    monkeypatch.delenv("SMTP_PASSWORD")
    assert run(example.send_approved_preview(preview(), True))["status"] == "configuration_missing"
    monkeypatch.setenv("SMTP_PASSWORD", "fake-password")
    monkeypatch.setenv("SMTP_PORT", "99999")
    assert run(example.send_approved_preview(preview(), True))["status"] == "configuration_invalid"


def test_approved_send_and_failure(example, smtp_env):
    with patch("smtplib.SMTP_SSL") as smtp:
        result = run(example.send_approved_preview(preview(), True))
        assert result["status"] == "sent"
        client = smtp.return_value.__enter__.return_value
        client.login.assert_called_once_with("sender@example.com", "fake-password")
        client.send_message.assert_called_once()
    with patch("smtplib.SMTP_SSL", side_effect=OSError("offline")):
        assert run(example.send_approved_preview(preview(), True))["status"] == "send_failed"
