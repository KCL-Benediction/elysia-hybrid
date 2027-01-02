# Single-use email approval

The companion `email_approval.py` illustrates the trusted application boundary described in [the email example](email.md). It is deliberately not an Elysia tool. The model can only prepare previews.

In the host application, instantiate one `EmailApprovals` per event loop. After receiving the actual preview result, remove framework metadata and use `await approvals.store(authenticated_session_id, preview)` to obtain an opaque approval token. Display the exact stored recipient, subject and body to the authenticated user. Bind the token to that display in trusted UI state. Only after a real confirmation event call `await approvals.confirm(authenticated_session_id, token, user_confirmed=True)`. Never pass a model-generated approval, session ID or replacement message into this handler. Enforce recipient authorization before storing and again before confirming in the host.

The store takes an immutable snapshot, expires approvals after five minutes by default, and atomically consumes them before delivery. Wrong-session requests do not consume pending approvals. A duplicate or expired confirmation returns `approval_unavailable`. Even failed or ambiguous delivery consumes approval; investigate before requesting a fresh one.

This is an in-memory teaching example, not a production authorization system. Use authenticated sessions, CSRF protection, rate limits, bounded storage and a durable shared transactional store for multiple workers. Do not expose the helper as a model tool.

Run offline tests from the repository root:

```bash
pytest -q tests/no_reqs/test_email_example.py tests/no_reqs/test_email_approval.py
```

SMTP delivery is mocked in these tests. No credentials or live email are needed.
