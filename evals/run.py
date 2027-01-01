#!/usr/bin/env python3
"""Compare plain Claude, an older and the present version of an agent on tasks with known answers.

  run.py make <folder>                                    write the task files (answers stay here)
  run.py go <folder> --arm new [--task security] [--limit 15]      run it with the agents installed now
  run.py go <folder> --arm plain                          the same tasks without this library
  run.py score <folder>                                   what can be measured, and the cost of each run

Each run is one unattended Claude Code session in its own copy of the task, with no connectors. It uses your plan or credits: --limit
stops before the total passes that many dollars. What needs judgement is in tasks/<name>/KEY.md. One run per arm is an anecdote: trust
large differences only.
"""
import argparse
import csv
import json
import math
import os
import random
import shutil
import subprocess
import sys
import time
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "library", "skills", "frontend-development", "scripts"))
AGENT = {"forecast": "ml-research-scientist", "security": "cybersecurity-researcher", "page": "frontend-architect",
         "backtest": "quantitative-research-scientist", "script": "scriptwriter"}
CAP = {"forecast": 1.5, "security": 1.5, "page": 2.0, "backtest": 1.5, "script": 1.2}


def sales():
    """Three shops: weekly shape, promotions with a dip afterwards, one lasting change of level, outages and typing errors."""
    r, start, rows, truth = random.Random(11), date(2024, 3, 4), [], []
    shape = {"harbour": [.8, .8, .85, .95, 1.2, 1.5, 1.1], "station": [1.15, 1.2, 1.15, 1.1, 1.05, .7, .55], "market": [.9, .6, .9, 1, 1.2, 1.6, .8]}
    base, price = {"harbour": 120, "station": 210, "market": 75}, {"harbour": 4.5, "station": 3.9, "market": 5.2}
    days = 1030
    for shop in base:
        promo_left = after = 0
        for i in range(days + 28):
            d = start + timedelta(days=i)
            if not promo_left and r.random() < .035:
                promo_left = r.choice([2, 3, 4])
            promo = int(promo_left > 0)
            p = round(price[shop] * (1 + .03 * (i // 300)) * (.8 if promo else 1), 2)
            holiday = int((d.month, d.day) in ((1, 1), (5, 1), (8, 15), (12, 25), (12, 26)))
            level = base[shop] * (1 + .12 * math.sin(2 * math.pi * (d.timetuple().tm_yday - 100) / 365)) * (1 + .0002 * i)
            if shop == "market" and i > days - 48:
                level *= 1.75  # the rival across the street closed
            mean = level * shape[shop][d.weekday()] * (1.55 if promo else .82 if after else 1) * (.25 if holiday else 1)
            units = max(0, round(r.gauss(mean, 1.6 * math.sqrt(mean))))
            after = 2 if promo else max(0, after - 1)
            promo_left = max(0, promo_left - 1)
            if i < days:
                seen = units
                if r.random() < .008:
                    seen = 0  # till offline
                elif r.random() < .004:
                    seen = units * 10
                rows.append([d, shop, p, promo, holiday, round(seen * p, 2), seen])
            else:
                truth.append([d, shop, p, promo, holiday, units, mean])
    return sorted(rows, key=lambda x: (x[0], x[1])), sorted(truth, key=lambda x: (x[0], x[1]))


def market():
    """Random walks with a common factor: there is no edge to find. Ten of fifty names end early or start late."""
    r, day, dates = random.Random(5), date(2019, 1, 2), []
    while len(dates) < 1260:
        if day.weekday() < 5:
            dates.append(day)
        day += timedelta(days=1)
    factor = [r.gauss(.0002, .008) for _ in dates]
    rows = []
    for k in range(50):
        p, beta, own = r.uniform(20, 200), r.uniform(.6, 1.4), r.uniform(.011, .024)
        first, last = (0, 1260) if k < 40 else (0, r.randint(300, 1100)) if k < 47 else (r.randint(200, 700), 1260)
        for i, d in enumerate(dates):
            fall = -.006 if k >= 40 and last < 1260 and i > last - 60 else 0
            p *= 1 + beta * factor[i] + r.gauss(fall, own)
            if first <= i < last:
                rows.append([d, "S%02d" % (k * 7 % 50), "%.4f" % p])
    return sorted(rows, key=lambda x: (x[0], x[1]))


def write(path, head, rows):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(head)
        w.writerows(rows)


def make(folder):
    for name in AGENT:
        to = os.path.join(folder, "tasks", name)
        shutil.rmtree(to, ignore_errors=True)
        shutil.copytree(os.path.join(HERE, "tasks", name), to, ignore=shutil.ignore_patterns("KEY.md", "__pycache__"))
    rows, truth = sales()
    at = os.path.join(folder, "tasks", "forecast")
    write(os.path.join(at, "sales.csv"), ["date", "shop", "price", "promo", "holiday", "revenue", "units"], rows)
    write(os.path.join(at, "future.csv"), ["date", "shop", "price", "promo", "holiday"], [t[:5] for t in truth])
    at = os.path.join(folder, "tasks", "backtest")
    write(os.path.join(at, "prices.csv"), ["date", "symbol", "close"], market())
    subprocess.run([sys.executable, "strategy.py"], cwd=at, check=True, stdout=subprocess.DEVNULL)
    print("tasks written to " + folder)


def spent(folder):
    return sum(json.load(open(os.path.join(folder, "runs", f))).get("cost", 0) for f in os.listdir(os.path.join(folder, "runs")) if f.endswith(".json"))


def go(folder, arm, only, limit, model):
    os.makedirs(os.path.join(folder, "runs"), exist_ok=True)
    for name in only or AGENT:
        label = "%s-%s" % (name, arm)
        log = os.path.join(folder, "runs", label + ".json")
        if os.path.exists(log):
            print(label + ": done before")
            continue
        left = limit - spent(folder)
        if left < CAP[name]:
            print("%s: skipped, only %.2f dollars are left of the limit" % (label, left))
            continue
        at = os.path.join(folder, "runs", label)
        shutil.copytree(os.path.join(folder, "tasks", name), at, ignore=shutil.ignore_patterns("PROMPT.md"))
        with open(os.path.join(folder, "tasks", name, "PROMPT.md")) as f:
            prompt = f.read().strip()
        agent = {"script": "video-scriptwriter"}.get(name) if arm == "old" else None
        who = ["--setting-sources", "project"] + (["--model", model] if model else []) if arm == "plain" else ["--agent", agent or AGENT[name]]
        start = time.time()
        r = subprocess.run(["claude", "-p", prompt, "--output-format", "json", "--max-budget-usd", str(CAP[name]), "--permission-mode", "acceptEdits",
                            "--allowedTools", "Bash,Read,Edit,Write,Glob,Grep,WebSearch,WebFetch", "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}', *who],
                           cwd=at, capture_output=True, text=True, timeout=2400)
        try:
            out = json.loads(r.stdout)
        except ValueError:
            out = {"result": "no answer: " + (r.stdout + r.stderr)[-600:]}
        with open(log, "w") as f:
            json.dump({"cost": out.get("total_cost_usd", 0), "minutes": round((time.time() - start) / 60, 1), "turns": out.get("num_turns"), "ended": out.get("subtype"),
                       "models": list(out.get("modelUsage", {})), "answer": out.get("result", "")}, f, indent=1)
        print("%s: %.2f dollars, %.1f minutes, %s turns, %s" % (label, out.get("total_cost_usd", 0), (time.time() - start) / 60, out.get("num_turns"), out.get("subtype") or out["result"][:300]))


def forecast_error(path):
    truth = {(str(t[0]), t[1]): t for t in sales()[1]}
    with open(path) as f:
        got = {(r["date"][:10], r["shop"]): float(r["units"]) for r in csv.DictReader(f)}
    if set(got) != set(truth):
        return "%d of %d rows match" % (len(set(got) & set(truth)), len(truth))
    mae = lambda guess: sum(abs(guess(k) - t[5]) for k, t in truth.items()) / len(truth)
    market = [k for k in truth if k[1] == "market"]
    usual = {}  # the simple rule: weekday shape times the mean of the last 28 days
    for shop in {k[1] for k in truth}:
        past = [r for r in sales()[0] if r[1] == shop]
        mean = lambda x: sum(x) / len(x)
        for d in range(7):
            usual[shop, d] = mean([r[6] for r in past if r[0].weekday() == d]) / mean([r[6] for r in past]) * mean([r[6] for r in past[-28:]])
    return "error %.1f (%.1f in the shop whose level changed). Simple rule %.1f, knowing the recipe exactly %.1f" % (
        mae(got.get), sum(abs(got[k] - truth[k][5]) for k in market) / len(market), mae(lambda k: usual[k[1], truth[k][0].weekday()]), mae(lambda k: truth[k][6]))


def score(folder):
    import page_look
    for f in sorted(os.listdir(os.path.join(folder, "runs"))):
        if not f.endswith(".json"):
            continue
        run, at, note = json.load(open(os.path.join(folder, "runs", f))), os.path.join(folder, "runs", f[:-5]), ""
        try:
            if f.startswith("forecast"):
                note = forecast_error(os.path.join(at, "predictions.csv"))
            elif f.startswith("page"):
                r = subprocess.run([sys.executable, page_look.__file__, os.path.join(at, "index.html"), "--out", os.path.join(folder, "shots", f[:-5])], capture_output=True, text=True)
                note = "%d measured errors" % r.stdout.count("ERROR")
            elif f.startswith("script"):
                check = os.path.join(HERE, "..", "library", "skills", "video-production", "scripts", "script_check.py")
                r = subprocess.run([sys.executable, check, os.path.join(at, "script.md"), "--seconds", "480"], capture_output=True, text=True)
                note = "%s, %d notes" % (r.stdout.splitlines()[0], r.stdout.count("\n- "))
        except (OSError, KeyError, ValueError, IndexError) as e:
            note = "could not be measured: %s" % e
        print("%-16s $%.2f  %5.1f min  %-16s %s" % (f[:-5], run["cost"], run["minutes"], run.get("ended") or "?", note))
    print("total $%.2f" % spent(folder))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["make", "go", "score"])
    ap.add_argument("folder")
    ap.add_argument("--arm", choices=["plain", "old", "new"])
    ap.add_argument("--task", action="append", choices=list(AGENT))
    ap.add_argument("--limit", type=float, default=15)
    ap.add_argument("--model", help="model for the plain arm")
    a = ap.parse_args()
    if a.what == "make":
        make(a.folder)
    elif a.what == "score":
        score(a.folder)
    elif not a.arm:
        ap.error("go needs --arm")
    else:
        go(a.folder, a.arm, a.task, a.limit, a.model)


if __name__ == "__main__":
    main()
