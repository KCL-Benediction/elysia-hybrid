"""Offline tests for the illustrative single-process approval store."""
import asyncio
import importlib
import sys
from types import ModuleType
from unittest.mock import AsyncMock, patch

import pytest


@pytest.fixture
def approval(monkeypatch):
    from pathlib import Path
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2]))
    stub = ModuleType('elysia')
    stub.Tree = object
    stub.tool = lambda fn: fn
    with patch.dict(sys.modules, {'elysia': stub}):
        yield importlib.import_module('docs.Examples.email_approval')


def preview():
    return {'status': 'preview_only', 'to': 'a@example.com', 'subject': 'Update', 'body': 'Ready.'}


def test_session_binding_snapshot_and_replay(approval):
    async def run():
        store = approval.EmailApprovals()
        original = preview()
        token = await store.store('session-a', original)
        original['body'] = 'Changed'
        assert (await store.confirm('session-b', token, user_confirmed=True))['status'] == 'approval_unavailable'
        assert (await store.confirm('session-a', token))['status'] == 'approval_required'
        results = await asyncio.gather(*(store.confirm('session-a', token, user_confirmed=True) for _ in range(2)))
        assert sorted(r['status'] for r in results) == ['approval_unavailable', 'sent']
    with patch.object(approval, 'send_approved_preview', new_callable=AsyncMock, return_value={'status': 'sent'}) as send:
        asyncio.run(run())
        send.assert_awaited_once_with(preview(), approved=True)


def test_expiry(approval):
    async def run():
        store = approval.EmailApprovals(ttl_seconds=10)
        with patch.object(approval.time, 'monotonic', return_value=100):
            token = await store.store('a', preview())
        with patch.object(approval.time, 'monotonic', return_value=111):
            assert (await store.confirm('a', token, user_confirmed=True))['status'] == 'approval_unavailable'
    with patch.object(approval, 'send_approved_preview', new_callable=AsyncMock) as send:
        asyncio.run(run())
        send.assert_not_awaited()


def test_failed_delivery_consumes_approval(approval):
    async def run():
        store = approval.EmailApprovals()
        token = await store.store('a', preview())
        assert (await store.confirm('a', token, user_confirmed=True))['status'] == 'send_failed'
        assert (await store.confirm('a', token, user_confirmed=True))['status'] == 'approval_unavailable'
    with patch.object(approval, 'send_approved_preview', new_callable=AsyncMock, return_value={'status': 'send_failed'}) as send:
        asyncio.run(run())
        send.assert_awaited_once()
