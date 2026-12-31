#!/usr/bin/env python3
"""Backtest statistics: Sharpe, probabilistic and deflated Sharpe, drawdown, overfitting probability.

qstats.py returns.csv --col strat --trials 40 --periods 252
qstats.py variants.csv --matrix --periods 252      (one column of returns per variant tried)
Returns are simple per-period returns (0.01 = 1%). Standard library only.
References: Bailey & Lopez de Prado (2012, 2014); Bailey, Borwein, Lopez de Prado & Zhu (2015).
"""
import argparse, csv, math, sys
from itertools import combinations
from statistics import NormalDist, fmean

N = NormalDist()
EULER = 0.5772156649015329


def moments(x):
    n, m = len(x), fmean(x)
    d = [v - m for v in x]
    m2 = sum(v * v for v in d) / n
    if n < 3 or m2 <= 1e-24:
        raise ValueError("need at least 3 returns with some variation")
    skew = sum(v ** 3 for v in d) / n / m2 ** 1.5
    kurt = sum(v ** 4 for v in d) / n / m2 ** 2
    return m, math.sqrt(m2 * n / (n - 1)), skew, kurt


def sharpe(x):
    m, s, _, _ = moments(x)
    return m / s


def psr(x, sr_star=0.0):
    """Probability that the true per-period Sharpe exceeds sr_star."""
    m, s, g3, g4 = moments(x)
    return psr_stat(m / s, sr_star, len(x), g3, g4)


def psr_stat(sr, sr_star, n, g3, g4):
    var = 1 - g3 * sr + (g4 - 1) / 4 * sr * sr
    return N.cdf((sr - sr_star) * math.sqrt(n - 1) / math.sqrt(max(var, 1e-12)))


def expected_max_sharpe(trials, var_sr):
    """Best per-period Sharpe expected from `trials` skill-less strategies."""
    if trials < 2:
        return 0.0
    return math.sqrt(var_sr) * ((1 - EULER) * N.inv_cdf(1 - 1 / trials)
                                + EULER * N.inv_cdf(1 - 1 / (trials * math.e)))


def max_drawdown(x):
    eq = peak = 1.0
    worst = 0.0
    for r in x:
        eq *= 1 + r
        peak = max(peak, eq)
        worst = min(worst, eq / peak - 1)
    return worst, eq


def newey_west_t(x):
    n, m = len(x), fmean(x)
    d = [v - m for v in x]
    lags = int(4 * (n / 100) ** (2 / 9))
    v = sum(a * a for a in d) / n
    for k in range(1, lags + 1):
        v += 2 * (1 - k / (lags + 1)) * sum(d[i] * d[i - k] for i in range(k, n)) / n
    return m / math.sqrt(v / n) if v > 0 else float("nan")


def pbo(cols, blocks=10):
    """Probability of backtest overfitting by combinatorially symmetric cross-validation."""
    t = len(cols[0]) // blocks
    if t < 2 or len(cols) < 2:
        raise ValueError("overfitting test needs 2+ variants and 20+ rows")
    agg = [[(sum(c[b * t:(b + 1) * t]), sum(v * v for v in c[b * t:(b + 1) * t]))
            for b in range(blocks)] for c in cols]

    def sr(a, idx):
        n = t * len(idx)
        s, q = sum(a[i][0] for i in idx), sum(a[i][1] for i in idx)
        var = q / n - (s / n) ** 2
        return s / n / math.sqrt(var) if var > 1e-24 else 0.0

    bad = total = 0
    for ins in combinations(range(blocks), blocks // 2):
        out = [b for b in range(blocks) if b not in ins]
        is_sr = [sr(a, ins) for a in agg]
        best = is_sr.index(max(is_sr))
        oos = [sr(a, out) for a in agg]
        below = sum(v < oos[best] for v in oos) + 0.5 * (sum(v == oos[best] for v in oos) - 1)
        rank = (below + 1) / (len(cols) + 1)
        bad += rank <= 0.5
        total += 1
    return bad / total


def load(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    if len(rows) < 2:
        raise ValueError("file has no data rows")
    head, body = rows[0], [r for r in rows[1:] if any(c.strip() for c in r)]
    cols = {}
    for i, h in enumerate(head):
        try:
            cols[h.strip()] = [float(r[i]) for r in body]
        except (ValueError, IndexError):
            continue
    if any(not math.isfinite(v) for c in cols.values() for v in c):
        raise ValueError("blank, NaN or infinite returns: clean them first")
    if not cols:
        raise ValueError("no fully numeric column (blank cells also cause this)")
    return cols


def report(x, periods, trials, var_sr=None):
    m, s, g3, g4 = moments(x)
    sr, ann = m / s, math.sqrt(periods)
    dd, eq = max_drawdown(x)
    star = expected_max_sharpe(trials, var_sr if var_sr is not None else 1 / (len(x) - 1))
    dsr = psr(x, star)
    years = len(x) / periods
    print(f"periods={len(x)} years={years:.1f} trials={trials}")
    if eq > 0:
        print(f"CAGR={eq ** (1 / years) - 1:.2%} vol={s * ann:.2%} maxDD={dd:.2%}")
    else:
        print(f"WIPED OUT vol={s * ann:.2%} maxDD={dd:.2%}")
    print(f"Sharpe={sr * ann:.2f} t(NW)={newey_west_t(x):.2f} skew={g3:.2f} kurt={g4:.1f}")
    print(f"P(true Sharpe>0)={psr(x):.3f}")
    print(f"luck benchmark Sharpe={star * ann:.2f} deflated Sharpe prob={dsr:.3f}"
          f" -> {'PASS' if dsr >= 0.95 else 'FAIL'} at 0.95")
    if sr * ann > 3:
        print("WARN Sharpe above 3: look for lookahead, stale prices or missing costs first")
    if years < 3:
        print("WARN under 3 years of data")
    return dsr


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("csv")
    p.add_argument("--col", help="returns column (default: last numeric column)")
    p.add_argument("--periods", type=float, default=252, help="periods per year")
    p.add_argument("--trials", type=int, default=1, help="number of variants tried")
    p.add_argument("--matrix", action="store_true", help="every numeric column is a variant's returns")
    a = p.parse_args(argv)
    try:
        cols = load(a.csv)
        if a.matrix:
            srs = {k: sharpe(v) for k, v in cols.items()}
            best = max(srs, key=srs.get)
            mean = fmean(srs.values())
            var = sum((v - mean) ** 2 for v in srs.values()) / max(len(srs) - 1, 1)
            print(f"best variant={best}")
            report(cols[best], a.periods, max(a.trials, len(cols)), var)
            prob = pbo(list(cols.values()))
            print(f"probability of overfitting={prob:.2f} -> {'PASS' if prob < 0.2 else 'FAIL'} at 0.20")
        else:
            col = a.col or list(cols)[-1]
            if col not in cols:
                raise ValueError(f"column {col!r} not numeric or missing; have {list(cols)}")
            print(f"column={col}")
            report(cols[col], a.periods, a.trials)
            if a.trials == 1:
                print("NOTE trials=1 assumes this was the only variant ever tried")
    except (OSError, ValueError) as e:
        print(f"ERROR {e}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
