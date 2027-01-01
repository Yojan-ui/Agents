#!/usr/bin/env python3
"""The simple answers a model has to beat, scored on the same held-out rows.

  baselines.py sales.csv --target units --time date --horizon 28            a forecast made 28 rows ahead
  baselines.py sales.csv --target units --time date --series store --horizon 7
  baselines.py churn.csv --target churned --test-share 0.2                  yes/no, classes or plain numbers

Run it before modelling, and quote its best line beside your model. Forecast baselines use only values that are at least the horizon
old. With scikit-learn installed it adds two models with default settings. Standard library only otherwise. Nothing is written.
"""
import argparse
import collections
import csv
import math
import random
import statistics as st
import sys
from datetime import datetime

FORMATS = ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%Y/%m/%d", "%Y-%m", "%Y%m%d")


def when(x):
    x = x.strip().replace("Z", "").split("+")[0].split(".")[0] if ":" in x else x.strip()
    for f in FORMATS:
        try:
            return datetime.strptime(x, f)
        except ValueError:
            pass
    return None


def number(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except ValueError:
        return None


def show(rows, head):
    wide = max(len(r[0]) for r in rows)
    print("%-*s  %s" % (wide, head[0], "  ".join("%9s" % h for h in head[1:])))
    for r in rows:
        print("%-*s  %s" % (wide, r[0], "  ".join("%9s" % (x if isinstance(x, str) else "%.4g" % x) for x in r[1:])))


def errors(pairs):
    """pairs of (truth, guess)"""
    e = [g - y for y, g in pairs]
    total = sum(abs(y) for y, _ in pairs)
    return [st.fmean(abs(x) for x in e), math.sqrt(st.fmean(x * x for x in e)), 100 * sum(abs(x) for x in e) / total if total else float("nan"), st.fmean(e)]


def seasons(stamps):
    """likely repeat lengths, in rows, from the spacing of the time column"""
    gaps = sorted((b - a).total_seconds() for a, b in zip(stamps, stamps[1:]) if b > a)
    step = gaps[len(gaps) // 2] if gaps else 86400
    for top, out in ((1000, [int(round(86400 / step)), int(round(604800 / step))]), (5400, [24, 168]), (100000, [7, 365]), (700000, [52]), (3000000, [12]), (1e12, [4])):
        if step <= top:
            return [s for s in out if s > 1]


def calendar(t, hourly):
    return (t.weekday(), t.hour) if hourly else (t.weekday(),)


def forecast(rows, a):
    series = collections.defaultdict(list)
    for r in rows:
        t, y = when(r[a.time]), number(r[a.target])
        if t is None:
            sys.exit("cannot read the time %r. Use a form such as 2026-01-31 or 2026-01-31 14:00" % r[a.time])
        if y is not None:
            series[r[a.series] if a.series else ""].append((t, y))
    for v in series.values():
        v.sort(key=lambda p: p[0])
    first = max(series.values(), key=len)
    if not a.series and len({t for t, _ in first}) < len(first):
        sys.exit("the same time appears more than once. Name the column that tells the series apart with --series")
    cycle = [int(x) for x in a.season.split(",")] if a.season else seasons([t for t, _ in first])
    hourly, h = any(t.hour for t, _ in first[:50]), a.horizon
    stamps = sorted({t for v in series.values() for t, _ in v})
    cut = when(a.test_from) if a.test_from else stamps[int(len(stamps) * (1 - a.test_share))]
    got, n = collections.defaultdict(list), 0
    for v in series.values():
        y = [x for _, x in v]
        past = [x for t, x in v if t < cut]
        if len(past) < 3:
            continue
        mean = st.fmean(past)
        groups = collections.defaultdict(list)
        for t, x in v:
            if t < cut:
                groups[calendar(t, hourly)].append(x)
        prefix = [0.0]
        for x in y:
            prefix.append(prefix[-1] + x)
        for i, (t, truth) in enumerate(v):
            if t < cut or i - h < 0:
                continue
            n += 1
            add = lambda name, g: got[name].append((i, id(v), truth, g))
            add("mean of the past", mean)
            add("last known value", y[i - h])
            for s in cycle:
                back = -(-h // s) * s
                if i - back >= 0:
                    add("same point, %d rows earlier" % back, y[i - back])
                same = [y[i - back - k * s] for k in range(4) if i - back - k * s >= 0]
                if len(same) == 4:
                    add("mean of the last 4 at a %d-row cycle" % s, st.fmean(same))
            for k in sorted({cycle[0], cycle[0] * 4}) if cycle else (4, 12):
                if i - h - k + 1 >= 0:
                    add("mean of the last %d known" % k, (prefix[i - h + 1] - prefix[i - h + 1 - k]) / k)
            g = groups.get(calendar(t, hourly))
            span = max((cycle[-1] if len(cycle) < 2 or cycle[-1] < 300 else cycle[0] * 4), 4) if cycle else 12
            if g and i - h - span + 1 >= 0 and mean:
                level = (prefix[i - h + 1] - prefix[i - h + 1 - span]) / span
                add("usual shape (%s) x recent level" % ("weekday and hour" if hourly else "weekday"), st.fmean(g) * level / mean)
    full = [k for k in got if len(got[k]) >= 0.9 * n]
    common = set.intersection(*[{(i, s) for i, s, _, _ in got[k]} for k in full]) if full else set()
    table = [[k] + errors([(y, g) for i, s, y, g in got[k] if (i, s) in common]) for k in full]
    table.sort(key=lambda r: r[1])
    print("%d rows, %d series, test from %s, %d test rows, horizon %d rows, cycles %s\n" % (len(rows), len(series), cut, len(common), h, cycle))
    show(table, ["baseline", "MAE", "RMSE", "WAPE %", "bias"])
    print("\nTo beat: MAE %.4g (%s). The test rows must stay untouched until the model is chosen, and the model must be scored on the same rows at the same horizon."
          % (table[0][1], table[0][0]))


def auc(pairs):
    order = sorted(pairs, key=lambda p: p[1])
    ranks, i = {}, 0
    while i < len(order):
        j = i
        while j < len(order) and order[j][1] == order[i][1]:
            j += 1
        for k in range(i, j):
            ranks[k] = (i + j + 1) / 2
        i = j
    pos = [ranks[k] for k, p in enumerate(order) if p[0]]
    return (sum(pos) - len(pos) * (len(pos) + 1) / 2) / (len(pos) * (len(order) - len(pos))) if pos and len(pos) < len(order) else float("nan")


def split(rows, a):
    if a.time:
        rows = sorted(rows, key=lambda r: when(r[a.time]) or datetime.min)
    elif a.group:
        keys = sorted({r[a.group] for r in rows})
        random.Random(0).shuffle(keys)
        test = set(keys[:max(1, int(len(keys) * a.test_share))])
        return [r for r in rows if r[a.group] not in test], [r for r in rows if r[a.group] in test]
    else:
        rows = rows[:]
        random.Random(0).shuffle(rows)
    k = int(len(rows) * (1 - a.test_share))
    return rows[:k], rows[k:]


def table_rows(train, test, a, classes):
    """best single column: the mean (or share) of the target in each value or tenth of that column"""
    out = []
    for c in [c for c in train[0] if c not in (a.target, a.group, a.time, "_y")]:
        vals = [number(r[c]) for r in train]
        if all(v is not None for v in vals) and len(set(vals)) > 12:
            edges = sorted(vals)
            edges = sorted({edges[int(len(edges) * q / 10)] for q in range(1, 10)})
            key = lambda r: sum((number(r[c]) or 0) > e for e in edges)
        else:
            if len({r[c] for r in train}) > max(50, len(train) // 20):
                continue
            key = lambda r: r[c]
        g = collections.defaultdict(list)
        for r in train:
            g[key(r)].append(r["_y"])
        base = st.fmean(r["_y"] for r in train)
        guess = {k: (sum(v) + 5 * base) / (len(v) + 5) for k, v in g.items()}
        out.append((c, [(r["_y"], guess.get(key(r), base)) for r in test]))
    return out


def plain(rows, a):
    rows = [dict(r) for r in rows if r[a.target].strip()]
    labels = collections.Counter(r[a.target] for r in rows)
    classes = len(labels) <= 20 and (any(number(x) is None for x in labels) or len(labels) <= 10)
    train, test = split(rows, a)
    how = "by time" if a.time else "by " + a.group if a.group else "at random"
    print("%d rows, split %s, %d test rows, %s" % (len(rows), how, len(test), "%d classes" % len(labels) if classes else "numeric target"))
    if classes and len(labels) > 2:
        top = collections.Counter(r[a.target] for r in train).most_common(1)[0][0]
        print("\nAlways %r is right for %.1f%% of the test rows. That is the accuracy to beat." % (top, 100 * st.fmean(r[a.target] == top for r in test)))
        return
    if classes:
        yes = min(labels, key=lambda k: (labels[k], k))
        for r in rows:
            r["_y"] = float(r[a.target] == yes)
        rate = st.fmean(r["_y"] for r in train)
        score = lambda p: [auc(p), st.fmean((y - g) ** 2 for y, g in p), 100 * st.fmean((g >= 0.5) == (y == 1) for y, g in p)]
        table = [["always the overall rate (%.3g)" % rate] + score([(r["_y"], rate) for r in test])]
        table += [["only " + c] + score(p) for c, p in table_rows(train, test, a, True)]
        head = ["baseline for %s = %s" % (a.target, yes), "AUC", "Brier", "correct %"]
        key = lambda r: -r[1] if r[1] == r[1] else 0
    else:
        for r in rows:
            r["_y"] = number(r[a.target])
        rows = [r for r in rows if r["_y"] is not None]
        train, test = [r for r in train if r.get("_y") is not None], [r for r in test if r.get("_y") is not None]
        mid, mean = st.median(r["_y"] for r in train), st.fmean(r["_y"] for r in train)
        table = [["always the mean"] + errors([(r["_y"], mean) for r in test]), ["always the median"] + errors([(r["_y"], mid) for r in test])]
        table += [["only " + c] + errors(p) for c, p in table_rows(train, test, a, False)]
        head = ["baseline for " + a.target, "MAE", "RMSE", "WAPE %", "bias"]
        key = lambda r: r[1]
    try:
        table += learned(train, test, a, classes, (score if classes else errors))
    except ImportError:
        print("scikit-learn is not installed, so the two default models are left out")
    first, rest = table[:1 if classes else 2], sorted(table[1 if classes else 2:], key=key)
    print()
    show(first + rest[:8], head)
    best = (rest or first)[0]
    strong = [r[0] for r in rest if r[0].startswith("only ") and classes and r[1] > 0.97]
    if strong:
        print("\nSUSPECT: %s almost decides the answer alone. Check that it is known at prediction time and is not the answer in disguise." % ", ".join(s[5:] for s in strong))
    print("\nTo beat: %s %.4g (%s)." % (head[1], best[1], best[0]))


def learned(train, test, a, classes, score):
    from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
    from sklearn.linear_model import LogisticRegression, RidgeCV
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    cols = [c for c in train[0] if c not in (a.target, a.group, a.time, "_y")]
    plan = []
    for c in cols:
        vals = [number(r[c]) for r in train if r[c].strip()]
        if vals and all(v is not None for v in vals):
            plan.append((c, None, st.median(vals)))
        else:
            plan += [(c, v, 0) for v, _ in collections.Counter(r[c] for r in train).most_common(20)]
    row = lambda r: [(float(r[c] == v) if v is not None else number(r[c]) if number(r[c]) is not None else mid) for c, v, mid in plan]
    X, Z, y = [row(r) for r in train], [row(r) for r in test], [r["_y"] for r in train]
    made = [("linear model, default settings", make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000) if classes else RidgeCV())),
            ("boosted trees, default settings", HistGradientBoostingClassifier(random_state=0) if classes else HistGradientBoostingRegressor(random_state=0))]
    out = []
    for name, m in made:
        m.fit(X, y)
        g = m.predict_proba(Z)[:, 1] if classes else m.predict(Z)
        out.append([name] + score([(r["_y"], float(x)) for r, x in zip(test, g)]))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--target", required=True)
    ap.add_argument("--time", help="time column")
    ap.add_argument("--horizon", type=int, help="forecast: how many rows ahead the prediction is made")
    ap.add_argument("--series", help="forecast: column that tells parallel series apart, such as a shop")
    ap.add_argument("--season", help="forecast: cycle lengths in rows, such as 24,168")
    ap.add_argument("--group", help="keep rows with the same value, such as a customer, on one side of the split")
    ap.add_argument("--test-share", type=float, default=0.2)
    ap.add_argument("--test-from", help="forecast: first test time")
    a = ap.parse_args(argv)
    with open(a.file, encoding="utf-8-sig", errors="replace", newline="") as f:
        sample = f.read(4096)
        f.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, ",;\t|")
        except csv.Error:
            dialect = csv.excel
        rows = [r for r in csv.DictReader(f, dialect=dialect) if None not in r.values()]
    for c in filter(None, (a.target, a.time, a.series, a.group)):
        if not rows or c not in rows[0]:
            sys.exit("no column %r. Columns: %s" % (c, ", ".join(rows[0]) if rows else "none"))
    if a.horizon:
        if not a.time:
            sys.exit("a forecast needs --time")
        forecast(rows, a)
    else:
        if a.time and number(rows[0][a.target]) is not None and len({r[a.target] for r in rows}) > 20:
            print("note: with --time but no --horizon this is scored as a plain table. Add --horizon for a forecast.")
        plain(rows, a)


if __name__ == "__main__":
    main()
