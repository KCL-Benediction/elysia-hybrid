"""Offline email example tests; no SMTP connection or model calls."""
import asyncio
import importlib.util
import inspect
from pathlib import Path
import sys
from types import ModuleType
from unittest.mock import patch

import pytest


@pytest.fixture
def example():
    module = ModuleType("elysia")
    module.tool = lambda fn: fn
    module.Tree = object
    spec = importlib.util.spec_from_file_location(
        "email_example_under_test", Path(__file__).resolve().parents[2] / "docs/Examples/email_example.py"
    )
    loaded = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"elysia": module}):
        spec.loader.exec_module(loaded)
    return loaded


@pytest.fixture
def smtp_env(monkeypatch):
    for key, value in {"SMTP_HOST": "smtp.example.com", "SMTP_PORT": "465", "SMTP_USERNAME": "sender@example.com", "SMTP_PASSWORD": "fake-password", "SMTP_FROM": "sender@example.com"}.items():
        monkeypatch.setenv(key, value)


def preview():
    return {"status": "preview_only", "to": "teammate@example.com", "subject": "Update", "body": "Ready."}


def test_preview_never_connects(example):
    with patch("smtplib.SMTP_SSL") as smtp:
        assert asyncio.run(example.preview_email("teammate@example.com", "Update", "Ready.")) == preview()
        assert set(inspect.signature(example.preview_email).parameters) == {"to_address", "subject", "body"}
        smtp.assert_not_called()


@pytest.mark.parametrize("address", ["@example.com", "a@", "a@example.com,b@example.com", "a@example.com\nBcc: x@example.com"])
def test_invalid_recipient(example, address):
    assert example.build_preview(address, "x", "y")["status"] == "invalid_recipient"


def test_invalid_subject(example):
    assert example.build_preview("a@example.com", "bad\nsubject", "y")["status"] == "invalid_subject"


@pytest.mark.parametrize("approval", [False, None, "yes", 1])
def test_approval_required(example, smtp_env, approval):
    with patch("smtplib.SMTP_SSL") as smtp:
        assert asyncio.run(example.send_approved_preview(preview(), approval))["status"] == "approval_required"
        smtp.assert_not_called()


def test_invalid_preview(example, smtp_env):
    with patch("smtplib.SMTP_SSL") as smtp:
        assert asyncio.run(example.send_approved_preview({**preview(), "extra": 1}, True))["status"] == "invalid_preview"
        assert asyncio.run(example.send_approved_preview({**preview(), "subject": "x\nBcc: y"}, True))["status"] == "invalid_preview"
        smtp.assert_not_called()


def test_configuration(example, smtp_env, monkeypatch):
    with patch("smtplib.SMTP_SSL") as smtp:
        monkeypatch.delenv("SMTP_PASSWORD")
        assert asyncio.run(example.send_approved_preview(preview(), True))["status"] == "configuration_missing"
        monkeypatch.setenv("SMTP_PASSWORD", "fake-password")
        monkeypatch.setenv("SMTP_PORT", "99999")
        assert asyncio.run(example.send_approved_preview(preview(), True))["status"] == "configuration_invalid"
        smtp.assert_not_called()


def test_approved_send(example, smtp_env):
    with patch("smtplib.SMTP_SSL") as smtp:
        assert asyncio.run(example.send_approved_preview(preview(), True))["status"] == "sent"
        client = smtp.return_value.__enter__.return_value
        client.login.assert_called_once_with("sender@example.com", "fake-password")
        client.send_message.assert_called_once()
        message = client.send_message.call_args.args[0]
        assert message["To"] == preview()["to"]
        assert message["Subject"] == preview()["subject"]
        assert message.get_content().strip() == preview()["body"]


def test_smtp_failure(example, smtp_env):
    with patch("smtplib.SMTP_SSL", side_effect=OSError("offline")):
        assert asyncio.run(example.send_approved_preview(preview(), True))["status"] == "send_failed"


def test_main_uses_tree_stream(example):
    events = []
    class FakeTree:
        def __init__(self, *, branch_initialisation, use_elysia_collections):
            assert branch_initialisation == "empty"
            assert not use_elysia_collections
        def add_tool(self, tool):
            assert tool is example.preview_email
        async def async_run(self, prompt):
            events.append(prompt)
            yield {"type": "result"}
    example.Tree = FakeTree
    with patch("smtplib.SMTP_SSL") as smtp:
        asyncio.run(example.main())
        smtp.assert_not_called()
    assert len(events) == 1
