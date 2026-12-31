# Routing scenarios

Automated tests cannot judge routing, because the model makes the choice. To recheck after changing a description or the routing rule, start a fresh session, paste a request, and see which agents start.

Last check: 31 December 2026. A separate Sonnet agent was given only the routing rule and the agent descriptions, not the expected answers, and asked what it would start. It did not start them.

| | Request | Expected | Chosen |
|---|---|---|---|
| A | Improve the login page | Front end, UI/UX | frontend-architect, ui-ux-design-specialist |
| B | Make the authentication system more secure | Back end, security | application-security-architect, backend-architect, cybersecurity-researcher as reviewer |
| C | Implement ML-KEM in the application | PQC, security, back end | pqc-research-specialist, application-security-architect, backend-architect |
| D | Develop a quantum portfolio optimisation engine | Quantum finance, quant, financial modelling | quantum-quantitative-finance-researcher, quantitative-research-scientist, financial-modelling-researcher |
| E | Develop a novel AI-based hackathon prototype | Innovation, R&D, ML, prototype | chief-innovation-officer, unconventional-rnd-architect, rapid-prototype-engineer, ml-research-scientist |
| F | Review the entire application | CTO, engineering and security reviewers | startup-cto, cybersecurity-researcher, backend-architect, frontend-architect, software-quality-engineer |
| G | Improve our startup's go-to-market strategy | CMO, venture strategy | startup-cmo, venture-strategist |
| H | Rename a variable | None | None |

## Live trial

31 December 2026, Claude Code 2.1.356 on macOS. The first three used version 2.0.2, the last one 2.1.0. Each request was typed once in a fresh session in a small sample application, without naming an agent.

| Request | Started | Result |
|---|---|---|
| Set up this project | `project-setup` Skill | Context files written, nothing replaced |
| Improve the login page | `orchestrate` Skill, ui-ux-design-specialist, then frontend-architect | Page rebuilt, tests pass, but no security review. Fixed in 2.1.0 by the quality gate |
| Rename the heading on the login page | None | One line changed |
| Improve the login page (again, new copy) | `orchestrate` Skill, frontend-architect, then cybersecurity-researcher and ui-ux-design-specialist in parallel | Page rebuilt, tests pass, reviewed before finishing. The routing rule caused the review, not the gate |

## Earlier versions

The first version of the rule missed A (no agent), and named a different AI specialist for E. The second missed financial modelling in D. The rule was corrected each time, and this table is the third run.
