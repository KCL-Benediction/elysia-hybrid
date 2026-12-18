"""Offline tests for the email example."""
import importlib.util
import inspect
import os
from pathlib import Path
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    'email_example', Path(__file__).resolve().parents[1] / 'docs/Examples/email_example.py')
example = importlib.util.module_from_spec(spec)
spec.loader.exec_module(example)

ENV = dict(SMTP_HOST='smtp.example.com', SMTP_PORT='465', SMTP_USERNAME='sender@example.com',
           SMTP_PASSWORD='test-password', SMTP_FROM='sender@example.com')


class EmailExampleTests(unittest.IsolatedAsyncioTestCase):
    async def test_preview_never_sends(self):
        with patch.object(example.smtplib, 'SMTP_SSL') as smtp:
            result = await example.send_email('user@example.com', 'Subject', 'Body')
            self.assertEqual(result['status'], 'preview_only')
            smtp.assert_not_called()

    async def test_approval_is_not_tool_parameter(self):
        self.assertNotIn('approved', inspect.signature(example.send_email).parameters)
        with patch.object(example.smtplib, 'SMTP_SSL') as smtp:
            preview = example._preview('user@example.com', 'Subject', 'Body')
            self.assertEqual((await example.send_approved_preview(preview, False))['status'], 'approval_required')
            smtp.assert_not_called()

    async def test_invalid_preview(self):
        preview = example._preview('user@example.com', 'Subject', 'Body')
        preview['subject'] = 'Subject\nBcc: other@example.com'
        self.assertEqual((await example.send_approved_preview(preview, True))['status'], 'invalid_preview')

    async def test_missing_configuration(self):
        with patch.dict(os.environ, {}, clear=True):
            preview = example._preview('user@example.com', 'Subject', 'Body')
            self.assertEqual((await example.send_approved_preview(preview, True))['status'], 'configuration_missing')

    async def test_approved_delivery(self):
        with patch.dict(os.environ, ENV, clear=True), patch.object(example.smtplib, 'SMTP_SSL') as factory:
            smtp = factory.return_value.__enter__.return_value
            smtp.send_message.return_value = {}
            preview = example._preview('user@example.com', 'Subject', 'Body')
            self.assertEqual((await example.send_approved_preview(preview, True))['status'], 'sent')
            smtp.send_message.assert_called_once()
            self.assertEqual(str(smtp.send_message.call_args.args[0]['To']), preview['to'])

    async def test_invalid_port(self):
        with patch.dict(os.environ, {**ENV, 'SMTP_PORT': '65536'}, clear=True):
            preview = example._preview('user@example.com', 'Subject', 'Body')
            self.assertEqual((await example.send_approved_preview(preview, True))['status'], 'configuration_invalid')

    async def test_smtp_failure(self):
        with patch.dict(os.environ, ENV, clear=True), patch.object(example.smtplib, 'SMTP_SSL', side_effect=OSError):
            preview = example._preview('user@example.com', 'Subject', 'Body')
            self.assertEqual((await example.send_approved_preview(preview, True))['status'], 'send_failed')
