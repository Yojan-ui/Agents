---
name: full-application-review
description: 'Reviews a whole application across architecture, code, security, data, tests, operations, UX and product fit, and returns one ranked action list. Use for complete reviews, due diligence, pre-launch checks and inherited codebases.'
---

# Full application review

1. **Map once.** Use the context files, and refresh them with `project-setup` if they are missing. Use Explore for a cheap inventory. Give every reviewer the same map.
2. **Choose reviewers by what exists.** Usual set, in parallel and without editing:
   - `startup-cto`: architecture, coupling, technical debt, risk
   - `cybersecurity-researcher`: security
   - `backend-architect`: data, APIs, performance (if there is a server)
   - `frontend-architect`: interface code, accessibility, speed (if there is an interface)
   - `software-quality-engineer`: tests and release risk
   Add `mlops-engineer`, `cloud-security-specialist` or `financial-modelling-researcher` only if that part is present.
3. **Tell builders "report only, do not edit"** and give each a distinct area, so no file is reviewed twice.
4. **Require** a path, impact, evidence, fix and effort for each finding.
5. **Merge:** `startup-cto` removes duplicates, resolves conflicts and ranks by impact against effort.
6. **Report:** a verdict in three sentences, the top ten actions, quick wins, what is good and should stay, and what was not reviewed.
7. **Offer to fix** the top items. Start with those that are safe and reversible, once the user agrees to the list.
