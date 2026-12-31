# Global agent library

Source of the agents, Skills, rule and hooks installed in `~/.claude`. Not an application.

- Check: `python3 org.py validate` and `python3 -m unittest discover -s tests`
- Try an install safely: `HOME=$(mktemp -d) python3 org.py install`
- Python 3.9+, standard library only, no build step

## Rules
- Edit here, never in `~/.claude`. Follow [MAINTAINING.md](MAINTAINING.md).
- Nothing about any application, customer or company belongs here.
- Descriptions and `library/rules/ai-org.md` load in every session, so each word there costs tokens in every project.
- A change to a hook needs a test for what it must block and what it must let through.

## Routing for this repository
| Work | Specialists |
|---|---|
| Hooks, `org.py` | `backend-architect`, reviewed by `cybersecurity-researcher` |
| Agent prompts, routing, token cost | `ai-architecture-researcher` |
| Tests | `software-quality-engineer` |

Context: `ARCHITECTURE.md`, `TECHNICAL_DECISIONS.md` and `KNOWN_ISSUES.md`. Read them when needed.
