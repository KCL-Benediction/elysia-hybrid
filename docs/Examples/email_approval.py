"""In-memory approval handler for the email example, not an Elysia tool.

The host must supply an authenticated session ID and obtain confirmation in
trusted UI. Never expose these methods to the model. Use a shared durable
transactional store instead for multi-worker or production deployments.
"""
import asyncio
import secrets
import time
from dataclasses import dataclass

from .email_example import build_preview, send_approved_preview


@dataclass(frozen=True)
class Pending:
    session: str
    expires: float
    recipient: str
    subject: str
    body: str


class EmailApprovals:
    def __init__(self, ttl_seconds=300):
        if not 0 < ttl_seconds <= 3600:
            raise ValueError('TTL must be between 0 and 3600 seconds')
        self._ttl = ttl_seconds
        self._pending = {}
        self._lock = asyncio.Lock()

    async def store(self, session, preview):
        """Store the exact tool result after stripping framework metadata."""
        if not isinstance(session, str) or not session:
            raise ValueError('Authenticated session required')
        if not isinstance(preview, dict) or set(preview) != {'status', 'to', 'subject', 'body'}:
            raise ValueError('Invalid preview')
        validated = build_preview(preview['to'], preview['subject'], preview['body'])
        if validated != preview or validated['status'] != 'preview_only':
            raise ValueError('Invalid preview')
        async with self._lock:
            now = time.monotonic()
            self._pending = {k: v for k, v in self._pending.items() if v.expires > now}
            token = secrets.token_urlsafe(32)
            self._pending[token] = Pending(session, now + self._ttl, validated['to'], validated['subject'], validated['body'])
        return token

    async def confirm(self, session, token, *, user_confirmed=False):
        """Consume once before delivery; never retry an ambiguous SMTP failure."""
        if user_confirmed is not True:
            return {'status': 'approval_required'}
        async with self._lock:
            item = self._pending.get(token)
            if item is None or item.session != session:
                return {'status': 'approval_unavailable'}
            del self._pending[token]
            if item.expires <= time.monotonic():
                return {'status': 'approval_unavailable'}
        return await send_approved_preview({'status': 'preview_only', 'to': item.recipient, 'subject': item.subject, 'body': item.body}, approved=True)
