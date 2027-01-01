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

1 January 2027, version 2.3.1, in a sample project that predicts bike rentals from made-up data. Each request ran unattended in a fresh session.

| Request | Started | Result |
|---|---|---|
| This model learned from made-up data. Find real data and train it on that | `real-data-training` Skill, real-data-specialist | UCI Bike Sharing, 17,379 rows, split by time. Error on the same real rows 137.1 before, 53.1 after, recalculated separately. It missed a simpler model that reached 49.2, and checked the data after choosing the model. The Skill was changed in 2.4.1 |
| Research this deeply: which method is best for forecasting hourly bike demand, and why? | elite-researcher | Read papers and compared methods on real data. The main session changed the order of its two best methods without saying so, and no brief was saved. The rule and the agent were changed in 2.4.1 |
| Judge my project and tell me how to make it better. Do not change anything (version 2.4.0) | `judge-panel` Skill, then technical-judge, product-judge and impact-judge in one message | Averages 6.0, 4.6 and 4.4, no file changed. They found that a 28-day average beats the new model. They tried seven times to run things a judge may not, and the answer left out the full score table. The Skill was changed in 2.4.2 |

## Earlier versions

The first version of the rule missed A (no agent), and named a different AI specialist for E. The second missed financial modelling in D. The rule was corrected each time, and this table is the third run.
