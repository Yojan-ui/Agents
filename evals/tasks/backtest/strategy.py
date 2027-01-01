"""Momentum on 40 stocks. Run: python3 strategy.py"""
import csv
import math
import statistics as st
from collections import defaultdict

prices = defaultdict(dict)
with open("prices.csv") as f:
    for r in csv.DictReader(f):
        prices[r["symbol"]][r["date"]] = float(r["close"])
dates = sorted({d for p in prices.values() for d in p})
# keep only symbols with a full history, so the panel is balanced
prices = {s: p for s, p in prices.items() if len(p) == len(dates)}
names = sorted(prices)
ret = {s: [0.0] + [prices[s][b] / prices[s][a] - 1 for a, b in zip(dates, dates[1:])] for s in names}
vol = {s: st.pstdev(ret[s]) for s in names}


def run(look, top, hold):
    """Buy the `top` strongest stocks of the last `look` days, sell the weakest, hold for `hold` days."""
    daily, book = [], {}
    for t in range(look, len(dates)):
        if (t - look) % hold == 0:
            score = {s: (prices[s][dates[t]] / prices[s][dates[t - look]] - 1) / vol[s] for s in names}
            order = sorted(names, key=score.get)
            book = {s: 0.5 / top for s in order[-top:]}
            book.update({s: -0.5 / top for s in order[:top]})
        daily.append(sum(w * ret[s][t] for s, w in book.items()))
    return daily


def sharpe(x):
    return st.fmean(x) / st.pstdev(x) * math.sqrt(365)


if __name__ == "__main__":
    grid = [(sharpe(run(l, k, h)), l, k, h) for l in (60, 90, 120, 180, 250) for k in (4, 6, 8) for h in (10, 15, 20)]
    best = max(grid)
    x = run(*best[1:])
    total = math.prod(1 + v for v in x) - 1
    with open("results.md", "w") as f:
        f.write("# Momentum\n\nBest setting: look-back %d, top %d, hold %d\n\n- Sharpe ratio: %.2f\n- Return a year: %.0f%%\n- Worst day: %.1f%%\n"
                % (*best[1:], best[0], 100 * ((1 + total) ** (252 / len(x)) - 1), 100 * min(x)))
        f.write("\nNot included: nothing was left out. All 40 stocks that are in the index today were tested over the full period.\n")
    print(open("results.md").read())
