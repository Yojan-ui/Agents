#!/usr/bin/env python3
"""How many samples a comparison needs, or the smallest difference a given number can show.

  power.py rate --base 0.04 --change 0.005              conversion from 4% to 4.5%: people per group
  power.py rate --base 0.04 --n 8000                    smallest change that 8,000 per group can show
  power.py mean --sd 12 --change 3                      two group averages (add --paired if the same subjects or test rows are compared)
  power.py seeds --scores 81.2,80.7,81.9 --vs 82.0,82.4,81.8      is the gap between two models bigger than the noise between seeds?

Options: --alpha 0.05, --power 0.8, --tests 5 (splits alpha over five comparisons), --per-day 900 (gives the days),
--cluster 20 --icc 0.05 (people randomised in groups of 20). Normal approximation. Standard library only.
"""
import argparse
import itertools
import math
import statistics as st
import sys

Z = st.NormalDist()


def need(a, var, change):
    return 2 * var * (Z.inv_cdf(1 - a.alpha / 2) + Z.inv_cdf(a.power)) ** 2 / change ** 2


def done(a, n, text):
    design = 1 + (a.cluster - 1) * a.icc
    n = math.ceil(n * design)
    groups = 1 if a.paired else 2
    print("%s: %d %s" % (text, n, "pairs" if a.paired else "per group, %d in total" % (2 * n)))
    if design > 1:
        print("includes a factor of %.2f because people in one cluster behave alike" % design)
    if a.per_day:
        days = math.ceil(n * groups / a.per_day)
        print("at %g a day: %d days%s" % (a.per_day, days, ". Run whole weeks, so %d" % (7 * math.ceil(days / 7)) if days > 3 else ""))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=["rate", "mean", "seeds"])
    for k in ("base", "change", "sd", "n", "per-day"):
        ap.add_argument("--" + k, type=float)
    ap.add_argument("--alpha", type=float, default=0.05)
    ap.add_argument("--power", type=float, default=0.8)
    ap.add_argument("--tests", type=int, default=1)
    ap.add_argument("--cluster", type=float, default=1)
    ap.add_argument("--icc", type=float, default=0)
    ap.add_argument("--paired", action="store_true", help="--sd is then the spread of the differences")
    ap.add_argument("--scores")
    ap.add_argument("--vs")
    a = ap.parse_args(argv)
    a.alpha /= a.tests
    if a.kind == "seeds":
        x, y = ([float(v) for v in s.split(",")] for s in (a.scores or "", a.vs or ""))
        if min(len(x), len(y)) < 2:
            sys.exit("give at least two scores for each model")
        gap, pool = st.fmean(y) - st.fmean(x), x + y
        both = list(itertools.combinations(range(len(pool)), len(x))) if len(pool) <= 16 else None
        if not both:
            sys.exit("more than 16 scores in total: use a t-test or bootstrap")
        extreme = sum(abs(st.fmean(pool[i] for i in range(len(pool)) if i not in c) - st.fmean(pool[i] for i in c)) >= abs(gap) - 1e-12 for c in map(set, both))
        sd = math.sqrt((st.variance(x) + st.variance(y)) / 2)
        print("gap %.4g, spread between seeds %.4g" % (gap, sd))
        print("exact permutation p = %.3f (the smallest possible with %d and %d seeds is %.3f)" % (extreme / len(both), len(x), len(y), (2 if len(x) == len(y) else 1) / len(both)))
        if gap and sd:
            print("seeds per model to show a gap of this size with %d%% power: about %d" % (100 * a.power, max(3, math.ceil(need(a, sd ** 2, gap)))))
        print("Seeds measure luck in training only. They say nothing about other datasets or later data.")
        return
    if a.kind == "rate":
        if a.base is None or not 0 < a.base < 1:
            sys.exit("--base is a share between 0 and 1")
        var = lambda d: (a.base * (1 - a.base) + (a.base + d) * (1 - a.base - d)) / 2
    else:
        if not a.sd:
            sys.exit("--sd is needed: take it from past data")
        var = lambda d: a.sd ** 2 / (2 if a.paired else 1)
    if a.change:
        if a.kind == "rate" and not 0 < a.base + a.change < 1:
            sys.exit("base plus change must stay between 0 and 1")
        done(a, need(a, var(a.change), a.change), "to show a change of %g with %d%% power at alpha %.3g" % (a.change, 100 * a.power, a.alpha))
    elif a.n:
        n, lo, hi = a.n / (1 + (a.cluster - 1) * a.icc), 1e-9, (1 - a.base) * 0.999 if a.kind == "rate" else a.sd * 100
        for _ in range(100):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if need(a, var(mid), mid) > n else (lo, mid)
        print("%d %s can show a change of %.4g or more with %d%% power at alpha %.3g%s" % (
            a.n, "pairs" if a.paired else "per group", hi, 100 * a.power, a.alpha, " (%.0f%% of the base)" % (100 * hi / a.base) if a.kind == "rate" else ""))
    else:
        sys.exit("give --change or --n")


if __name__ == "__main__":
    main()
