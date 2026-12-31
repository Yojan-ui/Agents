# Known issues

| Issue | Effect | What to do |
|---|---|---|
| The guard reads commands as text | A script can still open other folders | Use Claude Code's sandbox for hard isolation |
| The quality gate finds shell edits with git | Outside a git repository it sees only files changed with Edit and Write | Run `git init` in the project |
| Global Skills win over project Skills of the same name | A project Skill can be hidden | Use a different name. `doctor` reports it |
| `CLAUDE_CONFIG_DIR` is not supported | `install` stops with a message | Use the default `~/.claude` |
| Hooks call `python3` | They do nothing useful if it is missing. Windows is untested | Install Python 3 |
| Claude may follow a global rule or a project rule when they conflict | Unexpected routing | Keep them consistent, or override the agent |
