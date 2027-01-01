---
name: orchestrate
description: 'Plans and runs work that needs two or more specialists: splitting, briefing, stages, file ownership, integration, verification. Use for any significant feature, cross-field request or full build.'
---

# Orchestrate specialists

You are the lead. Specialists see only their own prompt, the project's instructions and your brief.

## 1. Understand and inspect
State the outcome in one line. Read the session's project summary, then only the context files and code the request touches. If one missing answer would change the whole result, ask that one question. Otherwise assume and report the assumption.

## 2. Choose
List what must be delivered, then give each item to one agent. An agent without an item of its own stays out. Two to four is normal, and more needs a reason. Agents can also join later, when a result shows that they are needed. Use the built-in Explore agent for broad, cheap code searches.

## 3. Plan stages
- **Independent** parts go in one message, so that they run at the same time.
- **Dependent** parts run in order: contract, then data, server, interface, tests, review.
- Fix shared facts first: names, types, API shapes, units and folder layout.
- Give each file one owner. Never let two running agents write the same file. If overlap is unavoidable, run them in turn, or use `isolation: "worktree"` and merge yourself.

## 4. Brief each agent
- GOAL: the outcome and why it matters
- CONTEXT: exact paths and facts already known, so nothing is discovered twice
- OWNS: files it may write
- LIMITS: what not to change, plus any authorisation for security testing
- DONE WHEN: a check that can be run
- OUTSTANDING WHEN: what would lift it above the ordinary answer, such as an example to beat or the one person it must convince
- RETURN: findings, changes, files, decisions, risks, validation, remaining

## 5. Integrate
Read the reports, not every file. If a result is correct but ordinary, continue that agent once and name its weakest point. When advice conflicts, prefer evidence from this codebase, then security and data safety, then the change that is easier to undo. Send a real architectural dispute to `startup-cto` with both positions. To correct an agent, continue that agent instead of starting a new one.

## 6. Verify
Run the affected tests, type check and lint, then the main path end to end. Changes to auth, permissions, payments, personal data, cryptography or infrastructure need a security specialist who did not write them. Important research or numbers need `research-validation-specialist`. Send defects to the owner and recheck only those.

## 7. Record and report
Update a context file only when an architectural fact, decision, status or known issue changed. Report the result, files changed, what was run, what was not, and what needs the user's approval.
