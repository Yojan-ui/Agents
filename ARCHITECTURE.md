# Architecture

```
library/agents, protocols ─┐
library/skills             ├─ org.py install ─> ~/.claude/{agents,skills,rules}, ~/.claude/ai-org, hooks in settings.json
library/rules, hooks       ┘
templates ─── org.py init ─> <application>/CLAUDE.md, context files, .claude/
```

| Layer | Loaded | Holds |
|---|---|---|
| `rules/ai-org.md` | Every session | When to delegate and to whom |
| Agent descriptions | Every session | Activation conditions |
| Agent bodies | When that agent runs | Expertise, method, standards, limits |
| Skills | When a request matches | Workflows and checking scripts |
| Project files | In that project only | Facts, routing and overrides |

**Collaboration.** The main conversation is the orchestrator. It briefs specialists, who cannot start agents of their own and who return seven fixed items. Independent work runs in parallel, each file has one owner, `startup-cto` settles disputes, and a specialist who did not write a sensitive change reviews it.

**Enforced by code:** `guard.py` (secrets, other projects, risky commands), `scope_guard.py` (read-only and documents-only agents), `quality_gate.py` (untested changes), `session_context.py` with `detect.py` (stack summary, folders added to a session). For tools it has no rule for, such as those of MCP servers, the guard checks the absolute paths in its path and file fields.
