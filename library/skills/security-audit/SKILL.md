---
name: security-audit
description: 'Runs a structured security audit of an application, change or infrastructure and drives fixes to closure. Use for security reviews, hardening and sensitive changes.'
---

# Security audit

1. **Scope.** Name the targets and what is out of scope. Reading the user's code needs no extra permission. Active tests against a live system need the user's stated authorisation for that target.
2. **Map** assets, entry points, trust boundaries and roles.
3. **Sweep** for leads: `python3 ~/.claude/skills/security-audit/scripts/sec_sweep.py <dir>`, the ecosystem's dependency audit, and git history for removed secrets. Leads are not findings.
4. **Trace by hand**, in this order: object-level authorisation, authentication and sessions, injection and unsafe parsing, SSRF and file handling, business-logic races, secrets, webhooks, AI tool permissions, configuration.
5. **Prove or drop.** Each finding has location, precondition, impact, evidence, smallest fix and confidence. The auditor stays read-only and adds a short test for each serious finding. You, the main session, run those tests on a copy of the code in a temporary folder with made-up data, never on the live system, and mark each finding as reproduced or not.
6. **Fix.** `application-security-architect` or the code's owner fixes the class of fault and adds a negative test. The auditor rechecks.
7. **Report** the verdict, ranked findings, what was examined and what was not.

Auditor: `cybersecurity-researcher` (read-only). Add `cloud-security-specialist` for infrastructure and `pqc-research-specialist` for cryptography. They can work in parallel because they only read. Never print a secret. A leaked one must be rotated, since deleting it is not enough.
