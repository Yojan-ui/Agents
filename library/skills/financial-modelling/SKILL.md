---
name: financial-modelling
description: 'Workflow for building or auditing financial models and valuation engines with live formulas, checks and sensitivities. Use for DCF, LBO, three-statement, projections, pricing models and spreadsheet reviews.'
---

# Financial modelling

1. **Decision:** what will this model decide, by when, and which output settles it?
2. **Inputs:** list each with unit, source and date, or the label ASSUMPTION.
3. **Build** drivers, statements, valuation, sensitivities, in that order. One formula per row and no typed numbers inside formulas.
4. **Checks sheet:** balance, cash tie, sources and uses. Each shows 0 when right.
5. **Recalculate** with LibreOffice, then run `python3 ~/.claude/skills/financial-modelling/scripts/xlsx_audit.py <file.xlsx>` and clear every ERROR.
6. **Second route:** recompute the key output in code, and compare with multiples or a reverse DCF.
7. **Report** a range, the two inputs that move it most, and what the user should replace.

In an application, keep the calculation engine pure and tested, use decimals for money, and store the assumptions with each result.

Agents: `financial-modelling-researcher` for valuation and engines, `business-financial-strategist` for startup plans, `financial-risk-specialist` for distributions and stress. Analysis only, not personal investment advice.
