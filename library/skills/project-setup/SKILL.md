---
name: project-setup
description: 'Sets up a repository for the engineering organisation: detects the stack, creates CLAUDE.md, project context files and the .claude folders, and fills them from the real code. Use in a new project, or when context files are missing or stale.'
---

# Project setup

1. Run `python3 ~/.claude/ai-org/org.py init .` from the repository root. It creates only what is missing and never replaces a file. If `CLAUDE.md` or `AGENTS.md` already exists, the routing goes in `.claude/rules/project-routing.md` instead.
2. Read what it reports, then inspect the code: entry points, routes, data schema, auth, external services, tests, deployment and recent git history.
3. Replace each `TODO` with facts from the code, and give the path that shows each one. Write "unknown" and leave the question for the user rather than guess. Keep each file under about 80 lines.
   - `PROJECT_CONTEXT.md`: what the product is, users, goals, glossary, what is confidential
   - `ARCHITECTURE.md`: parts, data flow, boundaries, where things live
   - `TECH_STACK.md`: checked against the manifests
   - `TECHNICAL_DECISIONS.md`: only decisions with evidence
   - `DEVELOPMENT_STATUS.md`: done, in progress, next
   - `KNOWN_ISSUES.md`: reproducible problems with paths
4. Edit the routing table so that this project's real folders point to the right specialists. Delete rows that do not apply.
5. Never copy facts from another project, and never write secrets or customer data into these files.
6. Show the user the files created and any open questions.
