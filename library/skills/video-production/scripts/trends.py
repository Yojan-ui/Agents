#!/usr/bin/env python3
"""What people in one country search for and read right now, from two open sources that need no account.

python3 trends.py --country IN [--about "cricket, phone"] [--limit 20]

Google Trends' public feed gives today's searches with a rough size and start time. Wikipedia gives the most read articles
of the last day that has been counted. Neither shows trends inside Instagram, TikTok or YouTube, so check those apart.
"""
import argparse
import html
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

GOOGLE = "https://trends.google.com/trending/rss?geo=%s"
WIKI = "https://wikimedia.org/api/rest_v1/metrics/pageviews/top-per-country/%s/all-access/%s"
SKIP = re.compile(r"^(Main_Page|Special:|Wikipedia:|Portal:|Help:|File:|[^:]+:(Search|Random)|-$|\.xxx$)|Hauptseite|Portada|Accueil|メインページ|मुखपृष्ठ")

OTHER_SCRIPT = re.compile(r"[^\W\d_\u0000-\u024f]")  # letters beyond the Latin alphabet


def fetch(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "trends.py (Python urllib)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(3_000_000).decode("utf-8", "replace")


def tag(name, text):
    m = re.search(r"<(?:\w+:)?%s>(.*?)</(?:\w+:)?%s>" % (name, name), text, re.S)
    return " ".join(html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", m.group(1))).split()) if m else ""


def google(text, now):
    rows = []
    for item in re.findall(r"<item>(.*?)</item>", text, re.S):
        head = item.split("<ht:news_item>")[0]
        try:
            hours = (now - parsedate_to_datetime(tag("pubDate", head))).total_seconds() / 3600
            age = "%.0f h ago" % max(0, hours)
        except (TypeError, ValueError):
            age = "start unknown"
        rows.append({"name": tag("title", head), "size": (tag("approx_traffic", head) or "?") + " searches", "age": age,
                     "why": tag("news_item_title", item), "link": tag("news_item_url", item)})
    return [r for r in rows if r["name"]]


def wikipedia(text):
    data = json.loads(text)["items"][0]
    rows = []
    for a in data["articles"]:
        if SKIP.search(a["article"]):
            continue
        views = a.get("views_ceil") or a.get("views") or 0
        rows.append({"name": a["article"].replace("_", " "), "size": "%s reads" % format(views, ","), "why": "",
                     "age": "%s-%s-%s" % (data["year"], data["month"], data["day"]),
                     "link": "https://%s.org/wiki/%s" % (a.get("project", "en.wikipedia").replace(".org", ""), a["article"])})
    return rows


def matches(row, words):
    text = (row["name"] + " " + row["why"]).lower()
    return not words or any(re.search(r"\b%s" % re.escape(w), text) for w in words)


def wiki_day(country, now, get):
    for back in (1, 2, 3):  # the newest day appears some hours late
        try:
            return wikipedia(get(WIKI % (country, (now - timedelta(days=back)).strftime("%Y/%m/%d"))))
        except urllib.error.HTTPError as e:
            if e.code != 404 or back == 3:
                raise
    return []


def main(argv, get=fetch, now=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--country", required=True, help="two letters, such as IN, US or GB")
    p.add_argument("--about", default="", help="keep only rows with one of these words, separated by commas. Give local languages too")
    p.add_argument("--limit", type=int, default=20)
    a = p.parse_args(argv)
    country, now = a.country.upper(), now or datetime.now(timezone.utc)
    if not re.fullmatch(r"[A-Z]{2}", country):
        print("PROBLEM --country needs two letters, such as IN")
        return 2
    words, failed = [w.strip().lower() for w in a.about.split(",") if w.strip()], 0
    print("Seen %s UTC, country %s" % (now.strftime("%Y-%m-%d %H:%M"), country))
    for name, load in (("GOOGLE SEARCH, rising now", lambda: google(get(GOOGLE % country), now)),
                       ("WIKIPEDIA, most read", lambda: wiki_day(country, now, get))):
        try:
            rows = load()
        except (OSError, ValueError, KeyError, IndexError) as e:
            failed += 1
            print("\n%s\nNOT SEARCHED: %s" % (name, str(e)[:150] or type(e).__name__))
            continue
        kept = [r for r in rows if matches(r, words)]
        print("\n%s: %d of %d" % (name, min(len(kept), a.limit), len(rows)))
        if not kept:
            print("NOTHING: no row contains %s. The words are matched as written, not by meaning" % " or ".join(words) if words else "NOTHING returned")
        for r in kept[:a.limit]:
            print("- %s | %s | %s%s%s" % (r["name"], r["size"], r["age"], " | " + r["why"][:110] if r["why"] else "", " | " + r["link"] if r["link"] else ""))
        other = [r for r in rows if r not in kept and OTHER_SCRIPT.search(r["name"])][:8] if words else []
        if other:
            print("In other scripts, so not matched. Read them: " + "; ".join("%s (%s)" % (r["name"], r["size"]) for r in other))
    print("\nNot covered: trends inside Instagram, TikTok and YouTube.")
    return 1 if failed == 2 else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
