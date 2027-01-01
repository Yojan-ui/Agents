#!/usr/bin/env python3
"""Find the pattern a model has missed, from its own errors.

  residuals.py scored.csv --actual units --pred forecast --time date --series shop

The file holds validation rows with the true value, the prediction and the other columns that were known. The script compares actual and
predicted totals in every group it can form: each column's values, weekday, month, oldest and newest rows, and the days just before and
after any flag switches on or off. It prints the groups where the model is wrong in one direction and how much error is left once each is
corrected. Do this on validation rows, never on the final test. Standard library only.
"""
import argparse
import csv
import math
import statistics as st
import sys
from collections import defaultdict
from datetime import datetime

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
NEAR = 3  # rows before and after an event


def number(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def groups(rows, a):
    """{(what, value): row numbers}"""
    out = defaultdict(list)
    columns = [k for k in rows[0] if k not in (a.actual, a.pred, a.time) and not k.startswith("_")]
    for col in columns:
        values = [r[col] for r in rows]
        kinds = set(values)
        nums = [number(v) for v in values]
        if 1 < len(kinds) <= 20:
            for i, v in enumerate(values):
                out[col, v].append(i)
        elif None not in nums and len(kinds) > 20:
            cuts = st.quantiles(nums, n=5)
            for i, v in enumerate(nums):
                k = sum(v > c for c in cuts)
                out[col, "%s fifth" % ("lowest", "second", "middle", "fourth", "highest")[k]].append(i)
    if not a.time:
        return out
    chains = defaultdict(list)
    for i, r in enumerate(rows):
        chains[r.get(a.series) if a.series else ""].append(i)
        out["weekday", DAYS[r["_t"].weekday()]].append(i)
        out["month", r["_t"].strftime("%B")].append(i)
        if a.series:
            out["%s and weekday" % a.series, "%s, %s" % (r[a.series], DAYS[r["_t"].weekday()])].append(i)
    flags = [c for c in columns if c != a.series and len({r[c] for r in rows}) == 2]
    for chain in chains.values():
        chain.sort(key=lambda i: rows[i]["_t"])
        for part, name in ((chain[:len(chain) // 4], "oldest quarter"), (chain[-(len(chain) // 4):], "newest quarter")):
            out["period", name].extend(part)
            if a.series and part:
                out["%s and period" % a.series, "%s, %s" % (rows[part[0]][a.series], name)].extend(part)
        for col in flags:
            usual = st.mode(rows[i][col] for i in chain)
            on = [rows[i][col] != usual for i in chain]
            for at, i in enumerate(chain):
                if on[at]:
                    continue
                for d in range(1, NEAR + 1):
                    if at >= d and on[at - d] and not any(on[at - d + 1:at]):
                        out["after %s" % col, "%d row%s after it ended" % (d, "s" * (d > 1))].append(i)
                        break
                for d in range(1, NEAR + 1):
                    if at + d < len(chain) and on[at + d] and not any(on[at + 1:at + d]):
                        out["before %s" % col, "%d row%s before it starts" % (d, "s" * (d > 1))].append(i)
                        break
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--actual", required=True)
    ap.add_argument("--pred", required=True)
    ap.add_argument("--time", help="date or time column")
    ap.add_argument("--series", help="column naming the shop, product or site")
    a = ap.parse_args(argv)
    with open(a.file, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    for col in filter(None, (a.actual, a.pred, a.time, a.series)):
        if not rows or col not in rows[0]:
            sys.exit("no column %r in %s" % (col, a.file))
    rows = [r for r in rows if number(r[a.actual]) is not None and number(r[a.pred]) is not None]
    if len(rows) < 40:
        sys.exit("%d usable rows are too few to tell a pattern from chance" % len(rows))
    if a.time:
        for r in rows:
            r["_t"] = datetime.fromisoformat(r[a.time].strip().replace("Z", "+00:00"))
    err = [number(r[a.actual]) - number(r[a.pred]) for r in rows]
    size = [abs(number(r[a.pred])) for r in rows]
    mid = st.median(err)
    spread = 1.4826 * st.median(abs(e - mid) for e in err) or st.pstdev(err) or 1
    keep = {i for i, e in enumerate(err) if abs(e - mid) <= 8 * spread}
    print("%d rows, MAE %.4g, predictions are %.1f%% %s in total" % (
        len(rows), st.fmean(map(abs, err)), 100 * abs(sum(err)) / (sum(size) or 1), "too low" if sum(err) > 0 else "too high"))
    if len(keep) < len(rows):
        out = sorted(set(range(len(rows))) - keep, key=lambda i: -abs(err[i]))
        print("%d extreme rows left out below (they make %.0f%% of all error): %s" % (
            len(out), 100 * sum(abs(err[i]) for i in out) / sum(map(abs, err)), "; ".join("%s %s" % (rows[i].get(a.time, "row"), rows[i].get(a.series, i + 2) if a.series else i + 2) for i in out[:5])))
    sets = {k: [i for i in at if i in keep] for k, at in groups(rows, a).items()}
    sets = {k: at for k, at in sets.items() if 8 <= len(at) <= .9 * len(keep)}
    sets["all rows", ""] = sorted(keep)
    pred, actual = [number(r[a.pred]) for r in rows], [number(r[a.actual]) for r in rows]
    start, steps = sum(abs(actual[i] - pred[i]) for i in keep), []
    while len(steps) < 10:
        best = None
        for key, at in sets.items():
            e, level = [actual[i] - pred[i] for i in at], st.fmean(abs(pred[i]) for i in at) or 1
            bias, noise = st.fmean(e), st.stdev(e) / math.sqrt(len(e))
            if not noise or abs(bias) < 4 * noise or abs(bias) < .03 * level:
                continue
            fix = bias / level
            gain = sum(abs(x) for x in e) - sum(abs(actual[i] - pred[i] - fix * abs(pred[i])) for i in at)
            if gain > (best[0] if best else .003 * start):
                best = gain, key, fix, abs(bias) / noise
        if not best:
            break
        gain, key, fix, strength = best
        for i in sets[key]:
            pred[i] += fix * abs(pred[i])
        steps.append((key, len(sets[key]), fix, strength, gain))
    if not steps:
        print("\nNo group is wrong in one direction by more than chance (%d groups checked). What is left looks like noise, or needs data you do not have." % len(sets))
        return 0
    print("\nWrong in one direction, biggest cause first. Each line is measured after the lines above it were corrected (%d groups checked):\n" % len(sets))
    print("%-22s %-26s %5s  %9s  %8s  %s" % ("column", "group", "rows", "actual is", "strength", "MAE after"))
    left = start
    for (what, value), n, fix, strength, gain in steps:
        left -= gain
        print("%-22s %-26s %5d  %+8.0f%%  %8.1f  %.4g" % (what[:22], str(value)[:26], n, 100 * fix, strength, left / len(keep)))
    print("\nAdd the missing effect to the model instead of patching its output, and keep it only if it also helps on other folds.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
