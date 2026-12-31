## About this project
TODO: one or two sentences on what it is and who uses it.

- Stack: {{stack}}
- Commands: {{commands}}

The global engineering organisation in `~/.claude` supplies the specialists and Skills. This file holds only what is particular to this project, and it wins where the two differ.

## Agent routing for this project
Delegate automatically. The user never needs to name an agent. Choose the fewest that fit, and combine rows when a request spans them.

| Work or folder | Specialists |
|---|---|
{{rows}}

Two or more specialists, or a significant feature: load the `orchestrate` skill first.

## Context files
Read one only when the task needs it. Update it in the same change when a fact in it stops being true.

- `PROJECT_CONTEXT.md`: product, users, vocabulary, what is confidential
- `ARCHITECTURE.md`: parts, data flow and boundaries
- `TECH_STACK.md`: versions, services, commands
- `TECHNICAL_DECISIONS.md`: choices made and why
- `DEVELOPMENT_STATUS.md`: done, in progress, next
- `KNOWN_ISSUES.md`: known problems and workarounds

## Rules
- Inspect the existing code before changing it. Preserve behaviour and architecture unless a decision here says otherwise.
- Before calling a significant change finished, run its tests, type check and lint, and report anything not run.
- Never print secrets or edit `.env` files. Deploying, publishing, pushing and deleting need the user's approval.
- This project's information stays in this repository.
