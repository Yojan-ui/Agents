# Technical decisions

- **One global copy, no project copies.** Copying every agent into each application would create duplicates that drift. Projects add facts and, rarely, an override.
- **The main conversation orchestrates, not an orchestrator agent.** It is the only one that talks to the user, and an extra layer would lose context and cost tokens.
- **A file in `~/.claude/rules/` instead of editing `~/.claude/CLAUDE.md`.** It loads in the same way and leaves the user's file untouched.
- **Shared working protocols are inserted at install time.** One source for text that all agents need, and no run-time dependency.
- **No user-scope agent memory.** It is shared by all projects, so it could carry one project's facts into another.
- **Deny for secrets and other projects, ask for risky actions.** The first has no good exception during normal work. The second often does.
- **Three separate judges, not one.** Each scores other criteria and sees neither the others' scores nor earlier ones, because scores placed in a model's context pull its own (arXiv:2608.25869). A second round therefore starts new judges.
- **The video team is five agents behind one Skill.** The Skill lists what each delivers and when to leave it out, so a small request starts one agent and not five.
- **The main conversation approves media credits.** Agents cannot ask the user, so the VFX artist returns a priced shot list first. The guard asks as well, because an instruction alone cannot be relied on for money. It reads the words in a tool's name, since connectors add tools often and the desktop app hides which service they belong to. A tool whose name gives no hint is missed.
- **Skills are not preloaded into agents.** Agents load one only when the task needs its workflow.
