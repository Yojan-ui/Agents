# Technical decisions

- **One global copy, no project copies.** Copying 38 agents into each application would create duplicates that drift. Projects add facts and, rarely, an override.
- **The main conversation orchestrates, not an orchestrator agent.** It is the only one that talks to the user, and an extra layer would lose context and cost tokens.
- **A file in `~/.claude/rules/` instead of editing `~/.claude/CLAUDE.md`.** It loads in the same way and leaves the user's file untouched.
- **Shared working protocols are inserted at install time.** One source for text that 38 agents need, and no run-time dependency.
- **No user-scope agent memory.** It is shared by all projects, so it could carry one project's facts into another.
- **Deny for secrets and other projects, ask for risky actions.** The first has no good exception during normal work. The second often does.
- **Skills are not preloaded into agents.** Agents load one only when the task needs its workflow.
