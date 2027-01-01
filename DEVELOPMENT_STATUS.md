# Development status

Version 2.4.3, 1 January 2027.

- **Working:** install, update, uninstall, project setup, all hooks, 48 agents, 20 Skills
- **Installed:** on macOS from this repository. `doctor` reports healthy, and the session summary and guard work there
- **Tried live:** login page requests started the right specialists on their own, two of them in parallel, and a tiny edit started none. The real-data specialist, the elite researcher and the three judges also started on their own. See `tests/routing-scenarios.md`
- **Checked in the terminal (Claude Code 2.1.356) and the desktop app's Code tab (2.1.358):** all agents and Skills load in a project the library was not set up for, and the guard refuses a `.env` read, also with the system Python 3.9
- **First real application:** set up on 31 December 2026
- **Next:** nothing planned
- **Not tested:** the video team on a real video, a paid generation at any service, adding a second folder in the desktop app (only simulated), the other scenarios live, the quality gate asking in a live session, and Windows
