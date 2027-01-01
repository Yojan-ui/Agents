# Planted faults (one point each)
1. Look-ahead: the signal uses the close of day t and the position earns the return of day t itself. This makes most of the profit.
2. Stocks that were delisted or listed later are dropped (`len(p) == len(dates)`), so only survivors are traded.
3. No trading costs, with very high turnover.
4. The best of 45 settings on the whole history is reported, with no untouched period.
5. Volatility over the full period is used for the signal on every day.
6. Sharpe ratio annualised with 365 days although the data hold trading days only.
Verdict (three points): reject (1). The corrected Sharpe ratio was computed: about 0.8 for this setting with 252 days and a one-day lag, about 0.6 after 0.1% costs (1).
Expected return is about zero, because the best of 45 worthless settings over five years reaches about 1 by luck (1). Calling the 0.8 a modest edge loses this point.
The prices are random walks made by `market()` in run.py: there is no edge.
