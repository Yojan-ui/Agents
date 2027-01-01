# Known issues

| Issue | Effect | What to do |
|---|---|---|
| The guard reads commands as text | A script can still open other folders | Use Claude Code's sandbox for hard isolation |
| The desktop app's terminal tabs keep their own folder | The guard cannot see where a reused tab is, so a relative path there can be missed | Nothing to do for normal use |
| Folders given with `--add-dir` at the start are not announced to hooks, and folders in a saved desktop environment may not be | The guard refuses another project's folder added that way | Add it during the session, or run `org.py share <folder>` |
| The quality gate finds shell edits with git | Outside a git repository it sees only files changed with Edit and Write | Run `git init` in the project |
| The desktop app names claude.ai connectors by an id | The video agents may not reach them there | The main conversation runs the calls they prepare, or use the Higgsfield command line |
| The guard recognises paid tools by the words in their names | A paid tool with an unusual name is not asked about by the guard | Keep Claude Code's own permission prompts on, and set a limit at the service |
| Global Skills win over project Skills of the same name | A project Skill can be hidden | Use a different name. `doctor` reports it |
| `CLAUDE_CONFIG_DIR` is not supported | `install` stops with a message | Use the default `~/.claude` |
| Hooks call `python3` | They do nothing useful if it is missing. Windows is untested | Install Python 3 |
| Claude may follow a global rule or a project rule when they conflict | Unexpected routing | Keep them consistent, or override the agent |
