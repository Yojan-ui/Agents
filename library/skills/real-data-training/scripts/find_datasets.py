#!/usr/bin/env python3
"""Search open catalogues for real datasets. Needs internet, no account. Standard library only.

find_datasets.py "solar irradiance hourly" [--limit 5] [--source huggingface,zenodo,datacite,datagov] [--json]
DataCite covers Dryad, figshare, Dataverse and other research archives. data.gov uses DATA_GOV_API_KEY or its shared demo key.
Only the search words leave this computer, so use general terms: never a company, customer or product name.
Every line is a lead. The licence shown is what the uploader typed, so open the page and trace the data to its origin.
"""
import argparse, json, os, re, sys
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
from urllib.request import Request, urlopen

MADE = re.compile(r"synthetic(?! apert)\w*|synthes[iy][sz]ed|simulated|(?:artificially|randomly|llm|gpt\S*|ai)[ -]generated|\bfaker\b"
                  r"|\b(?:simulation|dummy|mock|fake|toy) (?:data\w*|records|rows|values|output|results|transactions|users)", re.I)
COPY = re.compile(r"(?:downloaded|taken|copied|sourced|scraped|originally|mirror|derived)\b.{0,60}?(https?://[^\s)<>\"']+|kaggle|uci\b)", re.I | re.S)


def get(url, params, headers=None):
    req = Request(url + "?" + urlencode(params), headers=dict({"User-Agent": "dataset-search/1.0", "Accept": "application/json"}, **(headers or {})))
    with urlopen(req, timeout=60) as r:  # DataCite can need 20 seconds or more
        return json.load(r)


def size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1000:
            return "%.0f %s" % (n, unit)
        n /= 1000
    return "%.1f TB" % n


def row(source, title, url, licence, amount, date, text, extra=()):
    text = re.sub(r"<[^>]+>", " ", text or "")
    made, copy = MADE.search(title + " " + text), COPY.search(text)
    flags = ["may not be real (%s)" % made.group(0).lower()] if made else []
    flags += ["copy, find the original: %s" % copy.group(1).rstrip(".,")] if copy else []
    flags += [] if licence else ["no licence given"]
    return {"source": source, "title": " ".join(title.split())[:110], "url": url, "licence": licence or "?", "size": amount or "?", "updated": (date or "?")[:10], "flags": flags + list(extra)}


def huggingface(q, n):
    for d in get("https://huggingface.co/api/datasets", {"search": q, "limit": n, "full": "true", "sort": "downloads", "direction": -1}):
        tags = d.get("tags") or []
        licence = ", ".join(t[8:] for t in tags if t.startswith("license:"))
        amount = next((t[16:] + " rows" for t in tags if t.startswith("size_categories:")), None)
        yield row("huggingface", d["id"], "https://huggingface.co/datasets/" + d["id"], licence, amount, d.get("lastModified"), d.get("description"),
                  ["needs access approval"] if d.get("gated") else [])


def zenodo(q, n):
    for d in get("https://zenodo.org/api/records", {"q": q, "type": "dataset", "size": min(n, 25), "sort": "bestmatch"})["hits"]["hits"]:
        m = d["metadata"]
        yield row("zenodo", m["title"], d.get("doi_url") or d["links"]["self_html"], (m.get("license") or {}).get("id"),
                  size(sum(f.get("size", 0) for f in d.get("files") or [])), m.get("publication_date"), m.get("description"),
                  [] if m.get("access_right") == "open" else ["access: %s" % m.get("access_right")])


def datacite(q, n):
    found = get("https://api.datacite.org/dois", {"query": q, "resource-type-id": "dataset", "page[size]": n, "sort": "relevance", "disable-facets": "true"})
    for d in found["data"]:
        a = d["attributes"]
        rights = [r.get("rightsIdentifier") or r.get("rights") for r in a.get("rightsList") or []]
        who = a.get("publisher")
        yield row("datacite", (a.get("titles") or [{}])[0].get("title") or d["id"], "https://doi.org/" + d["id"], ", ".join(r for r in rights if r)[:60],
                  ", ".join(a.get("sizes") or [])[:40], str(a.get("publicationYear") or ""), " ".join(x.get("description") or "" for x in a.get("descriptions") or []),
                  ["held by %s" % (who.get("name") if isinstance(who, dict) else who)] if who else [])


def datagov(q, n):
    key = os.environ.get("DATA_GOV_API_KEY") or "DEMO_KEY"
    for d in get("https://api.gsa.gov/technology/datagov/v4/search", {"q": q, "per_page": n}, {"X-Api-Key": key})["results"]:
        m = d.get("dcat") or {}
        yield row("datagov", d["title"], m.get("landingPage") or "https://catalog.data.gov/dataset/" + str(d.get("slug")), m.get("license"),
                  "%d files" % len(m.get("distribution") or []), m.get("modified"), d.get("description"), ["published by %s" % d["publisher"]] if d.get("publisher") else [])


SOURCES = {"huggingface": huggingface, "zenodo": zenodo, "datacite": datacite, "datagov": datagov}


def search(name, q, n):
    """Results, the words that gave them, and the error. Some catalogues want every word to match, so drop words from the end until two are left."""
    words = q.split()
    try:
        while True:
            found = list(SOURCES[name](" ".join(words), n))
            if found or len(words) <= 2:
                return found, " ".join(words), None
            words.pop()
    except Exception as e:  # one catalogue that is down or changed must not hide the others
        return [], q, "%s: %s" % (type(e).__name__, str(e)[:120])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("query")
    ap.add_argument("--limit", type=int, default=5, help="results for each catalogue")
    ap.add_argument("--source", default=",".join(SOURCES))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    names = [s for s in a.source.split(",") if s in SOURCES]
    if not names:
        ap.error("--source takes " + ", ".join(SOURCES))
    with ThreadPoolExecutor(len(names)) as pool:
        results = list(pool.map(lambda s: search(s, a.query, a.limit), names))
    rows, titles = [], set()
    for found, _, _ in results:
        for r in found:  # DataCite lists most Zenodo records again
            if r["title"].lower() not in titles:
                titles.add(r["title"].lower())
                rows.append(r)
    failed = {n: err for n, (_, _, err) in zip(names, results) if err}
    if a.json:
        print(json.dumps({"results": rows, "failed": failed}, indent=1, ensure_ascii=False))
    else:
        for r in rows:
            print("[%s] %s\n  %s\n  licence %s | size %s | updated %s%s" % (r["source"], r["title"], r["url"], r["licence"], r["size"], r["updated"],
                                                                      " | " + "; ".join(r["flags"]) if r["flags"] else ""))
        for n, (found, used, err) in zip(names, results):
            if err:
                print("NOT SEARCHED %s (%s)" % (n, err))
            elif not found:
                print("NOTHING in %s, also for '%s'" % (n, used) if used != a.query else "NOTHING in %s" % n)
            elif used != a.query:
                print("%s: nothing for all words, so these are for '%s'" % (n, used))
        print("%d leads. Few or none? Use two or three broader words. Also search Kaggle, UCI, OpenML and the official source on the web." % len(rows))
    return 2 if len(failed) == len(names) else 0


if __name__ == "__main__":
    sys.exit(main())
