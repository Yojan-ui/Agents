#!/usr/bin/env python3
"""Check a table before training on it: gaps, duplicates, label balance, leakage, train/test overlap, personal data, signs of made-up data.

check_dataset.py train.csv --target label [--test test.csv] [--group customer_id] [--time date]
Reads .csv, .tsv and .jsonl. Convert other formats first. Standard library only.
LEAK and OVERLAP make the exit code 1: explain or fix them before training. HINT is a question to answer, not a verdict.
"""
import argparse, csv, hashlib, json, os, random, re, sys
from collections import Counter, defaultdict

PERSONAL = re.compile(r"(^|_)(e_?mail|phone|mobile|ssn|aadhaar|passport|dob|birth\w*|address|first_?name|last_?name|full_?name|surname|ip|ip_?address|card_?n\w*|iban)($|_)", re.I)
PLACEHOLDER = re.compile(r"@example\.(com|org|net)|lorem ipsum|\b(john|jane) doe\b|\btest ?user", re.I)
EMPTY = {"", "na", "n/a", "nan", "null", "none", "?"}
SAMPLE, CAP = 50000, 20000  # rows kept for the closer checks, and different values counted for each column


def rows(path):
    """Yield each row as a dict of text. A row with too many or too few fields is yielded as None."""
    with open(path, encoding="utf-8-sig", errors="replace", newline="") as f:
        if path.lower().endswith((".jsonl", ".ndjson")):
            for line in f:
                if line.strip():
                    d = json.loads(line)
                    yield {k: "" if v is None else v if isinstance(v, str) else json.dumps(v) for k, v in d.items()} if isinstance(d, dict) else None
            return
        if not path.lower().endswith((".csv", ".tsv", ".txt")):
            raise ValueError("cannot read %s. Convert it to CSV or JSONL first" % os.path.basename(path))
        csv.field_size_limit(10 ** 8)
        first = f.readline()
        f.seek(0)
        sep = "\t" if path.lower().endswith(".tsv") else max(",;\t|", key=first.count)
        reader = csv.reader(f, delimiter=sep)
        head = next(reader, None)
        if not head:
            raise ValueError("the file is empty")
        for r in reader:
            if r:
                yield dict(zip(head, r)) if len(r) == len(head) else None


def blank(v):
    return v is None or v.strip().lower() in EMPTY


def number(v):
    try:
        x = float(v)
        return x if x == x and abs(x) != float("inf") else None
    except (TypeError, ValueError):
        return None


def digest(r, skip=()):
    return hashlib.blake2b("\x1f".join("%s=%s" % (k, r.get(k, "")) for k in sorted(r) if k not in skip).encode(), digest_size=8).digest()


def auc(pairs):
    """Chance that a random positive has a higher value than a random negative. pairs: (value, is_positive)."""
    pairs, pos, i, ranks = sorted(pairs), sum(p for _, p in pairs), 0, 0.0
    neg = len(pairs) - pos
    while i < len(pairs):
        j = i
        while j < len(pairs) and pairs[j][0] == pairs[i][0]:
            j += 1
        ranks += (i + j + 1) / 2 * sum(p for _, p in pairs[i:j])
        i = j
    return (ranks - pos * (pos + 1) / 2) / (pos * neg) if pos and neg else 0.5


def correlation(pairs):
    n = len(pairs)
    mx, my = sum(x for x, _ in pairs) / n, sum(y for _, y in pairs) / n
    sx, sy = sum((x - mx) ** 2 for x, _ in pairs), sum((y - my) ** 2 for _, y in pairs)
    return sum((x - mx) * (y - my) for x, y in pairs) / (sx * sy) ** 0.5 if sx and sy else 0.0


def leaks(sample, cols, target):
    """Columns that give the label away on their own."""
    good = [r for r in sample if not blank(r.get(target))]
    labels = Counter(r[target] for r in good)
    numeric = len(labels) > 20 and sum(number(k) is not None for k in labels) > 0.95 * len(labels)
    base = labels.most_common(1)[0][1] / len(good) if good else 1
    for col in cols:
        have = [(r[col], r[target]) for r in good if not blank(r.get(col))]
        if len(have) < 50 or len(have) < 0.1 * len(good):
            continue
        nums = [(number(v), y) for v, y in have]
        is_num = sum(x is not None for x, _ in nums) > 0.95 * len(nums)
        if numeric:
            pairs = [(x, number(y)) for x, y in nums if x is not None and number(y) is not None]
            if is_num and len(pairs) > 50 and abs(correlation(pairs)) > 0.999:
                yield "%s is the target in another form (correlation %.4f)" % (col, correlation(pairs))
            continue
        if is_num and len(labels) == 2 and len({v for v, _ in have}) > 2:
            a = auc([(x, y == min(labels)) for x, y in nums if x is not None])
            if max(a, 1 - a) > 0.99:
                yield "%s alone separates the classes (AUC %.3f)" % (col, max(a, 1 - a))
            continue
        groups = defaultdict(Counter)
        for v, y in have:
            groups[v][y] += 1
        if 1 < len(groups) <= len(have) / 5:
            hit = sum(c.most_common(1)[0][1] for c in groups.values()) / len(have)
            if hit > 0.98 and hit - base > 0.5 * (1 - base):
                yield "%s alone predicts the label for %.1f%% of rows (always guessing the commonest: %.1f%%)" % (col, hit * 100, base * 100)


def scan(path, keep):
    """One pass: counts for each column, hashes of whole rows, and a fixed random sample."""
    s = {"n": 0, "bad": 0, "missing": Counter(), "values": defaultdict(Counter), "hashes": Counter(), "sample": [], "cols": [], "kept": defaultdict(set)}
    rng = random.Random(0)
    for r in rows(path):
        if r is None:
            s["bad"] += 1
            continue
        s["n"] += 1
        for k, v in r.items():
            if k not in s["missing"]:
                s["missing"][k] = 0
                s["cols"].append(k)
            if blank(v):
                s["missing"][k] += 1
            elif len(s["values"][k]) <= CAP or v in s["values"][k]:
                s["values"][k][v] += 1
            if k in keep and not blank(v):
                s["kept"][k].add(v)
        s["hashes"][digest(r)] += 1
        if len(s["sample"]) < SAMPLE:
            s["sample"].append(r)
        elif rng.random() < SAMPLE / s["n"]:
            s["sample"][rng.randrange(SAMPLE)] = r
    return s


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    for name in ("--target", "--test", "--group", "--time"):
        ap.add_argument(name)
    a = ap.parse_args(argv)
    try:
        t = scan(a.file, {a.group, a.time})
        test = scan(a.test, {a.group, a.time}) if a.test else None
    except (OSError, ValueError) as e:
        print("ERROR %s" % e)
        return 2
    n, cols = t["n"], t["cols"]
    absent = [x for x in (a.target, a.group, a.time) if x and x not in cols]
    if not n or absent:
        print("ERROR %s" % ("no column called " + ", ".join(absent) if n else "no readable rows"))
        return 2
    with open(a.file, "rb") as f:
        sha = hashlib.sha256()
        for block in iter(lambda: f.read(1 << 20), b""):
            sha.update(block)
    print("%s: %d rows, %d columns\nsha256 %s" % (os.path.basename(a.file), n, len(cols), sha.hexdigest()))
    out, serious = [], []
    if t["bad"]:
        out.append("BROKEN %d rows have the wrong number of fields and were skipped" % t["bad"])
    gaps = sorted(((m / n, c) for c, m in t["missing"].items() if m / n > 0.05), reverse=True)
    if gaps:
        out.append("GAPS " + ", ".join("%s %.0f%%" % (c, g * 100) for g, c in gaps[:10]))
    extra = sum(v - 1 for v in t["hashes"].values())
    if extra:
        out.append("DUPLICATES %d rows (%.1f%%) repeat an earlier row. Remove them before splitting" % (extra, extra / n * 100))
    constant = [c for c in cols if len(t["values"][c]) == 1 and not t["missing"][c]]
    if constant:
        out.append("CONSTANT " + ", ".join(constant[:10]))
    few = t["sample"]
    ids = [c for c in cols if c != a.target and n > 20 and len({r.get(c) for r in few}) > 0.99 * len(few) and not any("." in str(r.get(c)) for r in few[:50])]
    if ids:
        out.append("ID-LIKE %s: different in nearly every row, so do not use as a feature" % ", ".join(ids[:10]))
    personal = [c for c in cols if PERSONAL.search(c)]
    if personal:
        out.append("PERSONAL DATA likely in %s. Check the legal basis, then drop or mask" % ", ".join(personal[:10]))
    if a.target:
        counts = t["values"][a.target]
        if len(counts) <= 20:
            out.append("LABEL " + ", ".join("%s %.2f%%" % (k, v / n * 100) for k, v in counts.most_common(10)))
        if t["missing"][a.target]:
            out.append("GAPS in the label: %d rows" % t["missing"][a.target])
        serious += ["LEAK " + x for x in leaks(t["sample"], [c for c in cols if c != a.target and c not in ids], a.target)]
    if test:
        if set(test["cols"]) != set(cols):
            out.append("COLUMNS differ between train and test: " + ", ".join(sorted(set(cols) ^ set(test["cols"]))[:10]))
        same = sum(v for k, v in test["hashes"].items() if k in t["hashes"])
        if ids and not same:  # the same record under a new id
            seen = {digest(r, ids) for r in t["sample"]}
            same = sum(digest(r, ids) in seen for r in test["sample"])
        if same:
            serious.append("OVERLAP %d of %d test rows are also in the training file" % (same, test["n"]))
        if a.group:
            both = t["kept"][a.group] & test["kept"][a.group]
            if both:
                serious.append("OVERLAP %d values of %s are in both files. Split by %s" % (len(both), a.group, a.group))
        if a.time and t["kept"][a.time] and test["kept"][a.time]:
            last, first = max(t["kept"][a.time]), min(test["kept"][a.time])
            if last > first:
                serious.append("OVERLAP in time: training runs to %s but testing starts at %s (compared as text, so use ISO dates)" % (last, first))
    hints = []
    if n >= 1000 and n % 1000 == 0 and len(cols) >= 4 and not t["bad"] and not any(t["missing"].values()):
        hints.append("exactly %d rows and not one gap" % n)
    if a.target and 2 <= len(t["values"][a.target]) <= 20 and len(set(t["values"][a.target].values())) == 1 and n >= 200:
        hints.append("classes are exactly equal in size")
    if any(PLACEHOLDER.search(str(v)) for r in t["sample"][:2000] for v in r.values()):
        hints.append("placeholder text such as example.com or John Doe")
    if hints:
        out.append("HINT it may be made up or resampled: %s. Find out who collected it and how" % "; ".join(hints))
    for line in serious + out:
        print(line)
    print("%d serious" % len(serious) if serious else "nothing serious found. Still read 20 rows yourself")
    return 1 if serious else 0


if __name__ == "__main__":
    sys.exit(main())
