---
name: backend-development
description: 'Workflow for APIs, services, databases, WebSockets and integrations in the existing application, with contracts, safe migrations and failure tests. Use for server-side features and fixes.'
---

# Back-end development

1. **Trace one existing endpoint** from route to database to test, and follow its conventions.
2. **Write the contract:** inputs, outputs, errors, who may call it, limits, idempotency.
3. **Data first.** Put invariants in the schema. Migrate by expand, backfill, contract, so old and new code can run together. Test the rollback on a scratch database.
4. **Implement** with validation, object-level authorisation, timeouts, bounded results and structured errors.
5. **Side effects.** Use an idempotency key or outbox for payments, email and webhooks. Verify webhook signatures and replay windows.
6. **Test** the normal path, bad input, another user's object, duplicate requests, a dependency failing, and concurrent writes where state changes.
7. **Check** type, lint and affected tests, and the query plan for any new query on a large table.

Owner: `backend-architect`. Bring in `application-security-architect` for auth, payments or personal data, and `devops-infrastructure-engineer` for new runtime needs. Running a migration on a shared database needs the user's approval.
