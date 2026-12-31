---
name: quant-backtesting
description: 'Workflow for testing trading strategies without fooling yourself: point-in-time data, lagged signals, costs, walk-forward and deflated Sharpe. Use for any backtest, alpha idea or strategy review.'
---

# Quant backtesting

1. **Before code:** hypothesis, who pays for the return, universe, horizon, benchmark and rejection rule.
2. **Data:** point-in-time, with delisted names, corporate actions, release dates and time zones checked.
3. **Lag:** a signal from the close at t trades at t+1 or later. Test it by lagging one more bar.
4. **Costs:** fees, spread, impact, borrow and funding. Report breakeven cost and capacity.
5. **Validate:** walk forward, or purged cross-validation with an embargo when labels overlap. Use the final holdout once.
6. **Count trials.** Save every variant's returns as a column, then run:
   - `python3 ~/.claude/skills/quant-backtesting/scripts/qstats.py returns.csv --col <name> --trials <N> --periods <per year>`
   - `python3 ~/.claude/skills/quant-backtesting/scripts/qstats.py variants.csv --matrix --periods <per year>`
7. **Attack it:** by year, regime, long and short leg, factor exposure, double costs, best days removed, neighbouring parameters.
8. **Verdict:** reject, inconclusive or worth paper trading.

Agents: `quantitative-research-scientist` owns it, `financial-risk-specialist` reviews risk independently, and `ml-research-scientist` helps with learned signals. Synthetic data tests the code, not the edge. Never place live orders.
