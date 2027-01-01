# AI engineering organisation for Claude Code

49 specialist agents, 20 Skills, automatic routing and safety hooks. Installed once in `~/.claude`, used by every application. Each application keeps its own facts in its own repository.

You talk to Claude normally. The main conversation is the orchestrator: it picks the specialists, runs them in parallel or in order, combines their work and checks it.

## Install

Needs Claude Code and Python 3.9 or later.

```bash
git clone https://github.com/Yojan-ui/Agents.git && cd Agents
python3 org.py install --dry-run   # shows what would change
python3 org.py install
python3 org.py doctor
```

Then start a new Claude Code session. Your existing agents, Skills, `CLAUDE.md` and settings are kept. If you already have an agent or Skill with the same name, yours stays and ours is skipped and reported. Changed files are backed up in `~/.claude/ai-org/backups/`.

If you installed the earlier `expert-team` plugin, remove it so its agents do not overlap: `claude plugin uninstall expert-team@expert-team`.

## Where it works

One install covers every project on the computer.

| Where you open Claude | Works | Note |
|---|---|---|
| Claude Code in a terminal | Yes | Run `claude` in the project folder |
| Claude desktop app, **Code** tab | Yes | Open the project folder and run it on your computer (Local), not as a cloud session |
| Cloud sessions, including claude.ai/code | No | They do not read `~/.claude` from your computer |
| Chat and Cowork in the desktop app | No | They take Skills and plugins from your claude.ai account, not from `~/.claude` |

After an update, start a new session in each place. To work on two projects in one session, add the second folder (`/add-dir`, or **Add folder** in the desktop app). It opens for that session only.

## Set up an application

Open Claude Code in the application and say "set up this project", or run:

```bash
python3 ~/.claude/ai-org/org.py init .
```

This creates `CLAUDE.md` with routing for that application, six context files and the `.claude/` folders. It never replaces a file. If you already have `CLAUDE.md` or `AGENTS.md`, the routing goes into `.claude/rules/project-routing.md`. The `project-setup` Skill then fills the context files from the real code.

## Use

| You say | What starts |
|---|---|
| Improve the login page | frontend-architect, ui-ux-design-specialist |
| Make the authentication system more secure | backend-architect, application-security-architect, then an independent review |
| Implement ML-KEM in the application | pqc-research-specialist, application-security-architect, backend-architect |
| Develop a quantum portfolio optimisation engine | quantum-quantitative-finance-researcher, quantitative-research-scientist, financial-modelling-researcher |
| Develop a novel AI-based hackathon prototype | chief-innovation-officer, unconventional-rnd-architect, ml-research-scientist, rapid-prototype-engineer |
| Find real datasets and train the model on them | real-data-specialist, then an independent check of the result |
| Judge my project and improve it | technical-judge, product-judge and impact-judge in parallel, then the specialists who fix the weakest points |
| Research this question deeply | elite-researcher |
| Write a script for a 10-minute video about our factory | scriptwriter |
| Turn what happened to our first customer into a story | storyteller, then the scriptwriter if it becomes a video or a talk |
| Make a reel about our product | video-editor, plus a scriptwriter, VFX artist, graphic designer or trend analyst only for the parts that are missing |
| What is trending for food reels in India | trend-analyst alone |
| Review the entire application | startup-cto plus security, back-end, front-end and quality reviewers |
| Improve our go-to-market strategy | startup-cmo, venture-strategist |

You can still name an agent (`@agent-startup-cto`) or run a Skill (`/security-audit`).

## Tools the agents check themselves with

Standard Python, nothing to install. Claude runs them, and you can too. They are in `~/.claude/skills/<skill>/scripts/`.

| Script | What it does |
|---|---|
| `page_look.py` (frontend-development) | Opens a page in Chrome, Edge, Brave or Chromium at phone and laptop size, takes pictures and measures contrast, sideways scroll, labels and layout shift |
| `baselines.py` (ml-research) | The simple results a prediction model must beat |
| `residuals.py` (ml-research) | The pattern a model has missed, found in its own errors |
| `check_citations.py` (research-mode) | Looks up every DOI and arXiv number in a text and compares title, author and year |
| `power.py` (research-mode) | How many people or rows an experiment needs |
| `script_check.py` (video-production) | Length, hook, long sentences and worn phrases in a script |
| `sec_sweep.py` (security-audit) | Cheap leads for a security review |

## Video tools

The video agents work with what is connected. ffmpeg (`brew install ffmpeg` on a Mac) covers cutting, captions and sound. Generated shots need an account at a service such as Higgsfield: in a terminal run `npm i -g @higgsfield/cli` and `higgsfield auth login`, or add the connector `https://mcp.higgsfield.ai/mcp` in the Claude app ([steps](https://higgsfield.ai/mcp?tab=claude)). Claude shows the price of the shots before it spends credits.

## What the hooks do

| Hook | Effect |
|---|---|
| Session summary | Tells Claude the repository, stack, commands and context files at the start |
| Guard | Blocks reading, writing or uploading `.env` and key files, live credentials in code, and other projects' folders. Covers the desktop app's terminal and tools from other servers. Asks before deleting, pushing, publishing, deploying, or changing infrastructure, databases or global files. Asks before the first paid image, video or voice generation at a service, again after every tenth, and every time for batches, GPU rental, purchases, spending limits, and for publishing, sharing or deleting projects through a connector |
| Scope guard | Keeps review agents read-only and strategy agents to documents |
| Quality gate | If 3 or more code files or a security-sensitive file changed and nothing was tested, asks Claude once to test or say why not. If sign-in, payment or similar files or pages changed, also asks for a review by a security specialist who did not write the change |

## Limits

- Routing is Claude's judgement guided by rules and descriptions. It can miss, and it has been tried live on one small sample application only. The hooks are enforced by code.
- The guard reads commands as text. It prevents mistakes, but it is not a sandbox: a program Claude writes and runs could still open another folder. For hard isolation use Claude Code's sandbox or a separate user account.
- Expertise comes from the model plus these methods. Have important legal, financial, medical or cryptographic work checked by a qualified person.

See [MAINTAINING.md](MAINTAINING.md) for updates and overrides.
