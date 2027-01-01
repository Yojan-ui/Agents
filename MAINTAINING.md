# Maintaining the global library

This repository is the only place to edit global agents. `~/.claude` holds the installed copy.

## Update

```bash
git pull                    # if you changed it on another machine
python3 org.py validate     # checks names, fields, sections, overlaps and references
python3 -m unittest discover -s tests
python3 org.py install      # updates what changed, backs up what it replaces
python3 org.py doctor
```

Claude Code picks up changed agents and Skills within seconds. Changed hooks and rules apply from the next session. Raise the number in `VERSION` when behaviour changes.

If you edited an installed file directly, `install` leaves it alone and says so. Copy the edit back here, or use `install --force`, which makes a backup first.

## Change or add an agent

Files are in `library/agents/<division>/<name>.md`.

1. The `description` decides when Claude uses the agent. Say what it does, "Use when ...", and give an example request. Aim for 200 characters, because every session loads it. `validate` prints the total for all agents, which should not grow when you add one: shorten others to make room.
2. Keep all eleven sections and at least five **Expert moves**: specific things a strong practitioner does and an average one forgets, each one checkable. "Be thorough" is not a move. They load only when the agent runs.
3. End with one protocol line, which `install` replaces with the shared text in `library/protocols/`:
   - `@@builder@@` changes code
   - `@@advisor@@` writes documents only
   - `@@auditor@@` reads only
4. Advisors and auditors also need the `scope_guard.py` hook in their front matter. Copy it from a similar agent.
5. List its tools, and name each connector it needs, such as `mcp__higgsfield__*`. An agent without a list receives every connector on the computer. A connector from claude.ai is named `mcp__claude_ai_<Name>__*` in the terminal. The desktop app names it by an id instead, so an agent must also work without it. Do not give an agent the `Agent` tool or `memory: user`. The first multiplies cost, and the second would mix projects.
6. Add a row to `library/rules/ai-org.md` only if the description alone does not route well. Then recheck `tests/routing-scenarios.md`.

Before adding an agent, check that no existing one covers the work. To retire one, delete its file, fix the references `validate` reports, and install.

## Measure a change

`evals/` holds five tasks with known answers. Run them with the old and the new version before you believe that an agent got better: see [evals/README.md](evals/README.md). They use your Claude plan, about half a dollar a task.

## Specialise for one application

Use the lightest option that works:

1. **A line in that project's `CLAUDE.md` or `.claude/rules/`.** Best for most cases, and it keeps receiving global updates.
2. **A project agent with a new name** in `.claude/agents/`, for a role only that project has.
3. **A full override:** `python3 ~/.claude/ai-org/org.py override backend-architect`. The project copy replaces the global agent completely in that project and stops receiving updates.

**Skills work the other way round.** Claude Code prefers a global Skill to a project Skill of the same name, so give project Skills their own names, such as `shop-release`. `doctor` reports any that are hidden.

## Keep projects apart

- Never put a project's name, code, data or plans in this repository, which is public. Project facts and overrides stay in that project's own repository.
- `~/.claude/ai-org/projects.json` holds project folder paths and dates, and nothing else. Session logs in `state/` hold times, hashed paths, agent names and a commit id, and are deleted after seven days.
- To let every project read a folder, such as a shared design system: `python3 ~/.claude/ai-org/org.py share <folder>`. `unshare <folder>` closes it again.
- A session started in a folder that contains several projects treats the first one it opens as its own. Starting inside the project is safer.

## Models and cost

38 agents use Opus and 11 use Sonnet. Opus costs twice as much per token. Change `model:` or `effort:` in an agent's file to spend less or more. Run `/usage` in Claude Code to see what uses your plan.

## Remove

`python3 ~/.claude/ai-org/org.py uninstall` removes only files it installed and you did not edit, and takes its hooks out of `settings.json`.
