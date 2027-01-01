#!/usr/bin/env python3
"""Check that the papers a text cites exist, are what the text says they are, and have not been withdrawn.

  check_citations.py paper.md refs.bib            every DOI, arXiv number and BibTeX entry in the files
  check_citations.py notes.md --list              only list what would be looked up

Asks Crossref, arXiv, DataCite and OpenAlex, which are free and need no account. It sends the identifiers and, for entries without one,
the title. It cannot tell whether a paper supports the sentence that cites it: open the paper for that. Standard library only.
Exit code 1 when something is missing, different or retracted.
"""
import argparse
import difflib
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

DOI = re.compile(r"\b10\.\d{4,9}/[^\s\"'<>{}|\\^`\]]+")
ARXIV = re.compile(r"(?:arxiv\.org/(?:abs|pdf|html)/|arxiv[:\s]+)(\d{4}\.\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?", re.I)
WAIT = {"export.arxiv.org": 3.0}
last = {}


def get(url):
    host = urllib.parse.urlparse(url).netloc
    time.sleep(max(0, last.get(host, 0) + WAIT.get(host, 0.2) - time.time()))
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "check-citations/1.0"}), timeout=25) as r:
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code in (404, 400):
            return None
        raise
    finally:
        last[host] = time.time()


def clean(t):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>|[{}]|\\\w+", "", html.unescape(t or ""))).strip()


def words(t):
    return re.sub(r"[^\w ]", " ", clean(t).lower()).split()


def alike(a, b):
    a, b = words(a), words(b)
    if not a or not b:
        return 0
    return max(difflib.SequenceMatcher(None, a, b).ratio(), len(set(a) & set(b)) / min(len(set(a)), len(set(b))) if min(len(a), len(b)) > 3 else 0)


def by_doi(doi):
    raw = get("https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="/"))
    if raw:
        m = json.loads(raw)["message"]
        year = ((m.get("published") or m.get("issued") or {}).get("date-parts") or [[None]])[0][0]
        notices = [u.get("type", "") for u in m.get("updated-by", [])]
        title = clean(" ".join(m.get("title") or []))
        gone = any("retract" in n or "withdraw" in n for n in notices) or title.lower().startswith(("retracted", "withdrawn"))
        return {"title": title, "author": ((m.get("author") or [{}])[0].get("family") or ""), "year": year, "gone": gone,
                "venue": clean(" ".join(m.get("container-title") or []))}
    raw = get("https://api.datacite.org/dois/" + urllib.parse.quote(doi, safe="/"))
    if raw:
        m = json.loads(raw)["data"]["attributes"]
        who = (m.get("creators") or [{}])[0]
        return {"title": clean((m.get("titles") or [{}])[0].get("title")), "author": who.get("familyName") or who.get("name", ""),
                "year": m.get("publicationYear"), "gone": False, "venue": str(m.get("publisher") or "")}
    return None


def by_arxiv(number):
    raw = get("https://export.arxiv.org/api/query?id_list=" + number)
    entry = re.search(r"<entry>(.*?)</entry>", raw or "", re.S)
    if not entry or "<title>Error</title>" in entry[1]:
        return None
    pick = lambda tag: clean((re.search(r"<%s[^>]*>(.*?)</%s>" % (tag, tag), entry[1], re.S) or [0, ""])[1])
    return {"title": pick("title"), "author": pick("name").split(" ")[-1], "year": int(pick("published")[:4] or 0),
            "gone": "withdrawn" in pick("arxiv:comment").lower() or "has been withdrawn" in pick("summary").lower(), "venue": "arXiv"}


def by_title(title):
    raw = get("https://api.openalex.org/works?per-page=3&search=" + urllib.parse.quote(re.sub(r"[^\w ]", " ", title)))
    best = max(json.loads(raw or "{}").get("results", []), key=lambda w: alike(title, w.get("title")), default=None)
    if not best or alike(title, best.get("title")) < 0.8:
        return None
    who = (best.get("authorships") or [{}])[0].get("author", {}).get("display_name", "")
    return {"title": clean(best.get("title")), "author": who.split(" ")[-1], "year": best.get("publication_year"), "gone": best.get("is_retracted"),
            "venue": "found by title, " + str(best.get("doi") or best.get("id"))}


def trim(doi):
    doi = doi.rstrip(".,;:*_")
    while doi.endswith(")") and doi.count(")") > doi.count("("):
        doi = doi[:-1].rstrip(".,;:")
    return re.sub(r"\.(pdf|html)$", "", doi)


def find(text, name):
    """Each citation: kind, identifier, what the text says about it, line."""
    out = []
    if name.endswith(".bib"):
        for m in re.finditer(r"@(\w+)\s*\{\s*([^,\s]+)\s*,(.*?)(?=\n@|\Z)", text, re.S):
            if m[1].lower() in ("comment", "string", "preamble"):
                continue
            f = {k.lower(): clean(v.strip().strip("{}\"")) for k, v in re.findall(r"(\w+)\s*=\s*(\{(?:[^{}]|\{[^{}]*\})*\}|\"[^\"]*\"|\d+)", m[3])}
            line = text[:m.start()].count("\n") + 1
            number = re.search(r"\d{4}\.\d{4,5}", f.get("eprint", "") + " " + f.get("url", "") + " " + f.get("journal", ""))
            said = {"title": f.get("title"), "author": re.split(r",| and ", f.get("author", ""))[0].split(" ")[-1] if "," not in f.get("author", "").split(" and ")[0]
                    else f["author"].split(",")[0], "year": f.get("year")}
            out.append(("doi", trim(f["doi"].split("doi.org/")[-1])) if f.get("doi") else ("arxiv", number[0]) if number else ("title", f.get("title", "")))
            out[-1] += (said, line, m[2])
        return out
    for n, line in enumerate(text.splitlines(), 1):
        found = sorted([(m.start(), m.end(), "doi", trim(m[0])) for m in DOI.finditer(line)] + [(m.start(), m.end(), "arxiv", m[1]) for m in ARXIV.finditer(line)])
        for i, (start, end, kind, key) in enumerate(found):
            before = line[found[i - 1][1] if i else 0:start]
            after = line[end:found[i + 1][0] if i + 1 < len(found) else len(line)]
            link = re.search(r"\[([^\]]+)\]\([^)]*$", line[:start])
            out.append((kind, key, {"near": before[-120:] + " | " + after[:30], "link": link[1] if link else ""}, n, ""))
    return out


def judge(said, real):
    """What the text says that the record does not."""
    odd = []
    if "near" in said:
        link = said["link"]
        if len(words(link)) >= 4 and alike(link, real["title"]) < 0.6:
            odd.append("the link text is %r" % link[:90])
        years = set(re.findall(r"\([^()|]*?\b((?:19|20)\d\d)[a-z]?\)", said["near"]))
        if years and real["year"] and not any(abs(int(y) - int(real["year"])) <= 1 for y in years):
            odd.append("the text near it says %s" % ", ".join(sorted(years)))
        return odd
    if said.get("title") and alike(said["title"], real["title"]) < 0.75:
        odd.append("the entry is titled %r" % said["title"][:90])
    if said.get("author") and real["author"] and words(said["author"]) and words(said["author"])[-1] not in words(real["author"]):
        odd.append("the entry names %s first" % said["author"])
    if str(said.get("year") or "").isdigit() and real["year"] and abs(int(said["year"]) - int(real["year"])) > 1:
        odd.append("the entry says %s" % said["year"])
    return odd


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args(argv)
    todo = {}
    for p in a.files:
        with open(p, encoding="utf-8", errors="replace") as f:
            for kind, key, said, line, label in find(f.read(), p):
                todo.setdefault((kind, key.lower()), []).append((key, said, "%s:%d" % (p, line), label))
    if not todo:
        print("no DOI, arXiv number or BibTeX entry found. References without one have to be looked up by hand.")
        return 0
    bad = unsure = 0
    for (kind, _), uses in todo.items():
        key, _, place, label = uses[0]
        name = (label + " " if label else "") + (key if kind != "title" else "no identifier, %r" % key[:70])
        if a.list:
            print("%s  %s  %s" % (kind, name, place))
            continue
        try:
            real = {"doi": by_doi, "arxiv": by_arxiv, "title": by_title}[kind](key) if key else None
        except (OSError, ValueError, KeyError) as e:
            unsure += 1
            print("NOT CHECKED  %s  %s  (%s)" % (name, place, e))
            continue
        if not real:
            bad += 1
            print("NOT FOUND    %s  %s%s" % (name, place, "  (search by hand: small journals and books can be missing)" if kind == "title" else ""))
            continue
        odd = [o + " at " + where for _, said, where, _ in uses for o in judge(said, real)]
        state = "RETRACTED   " if real["gone"] else "DIFFERENT   " if odd else "ok          "
        bad += bool(odd or real["gone"])
        print("%s %s  %s\n             is: %s, %s, %s %s" % (state, name, place, real["title"] or "no title", real["author"] or "?", real["year"], real["venue"] and "(%s)" % real["venue"]))
        for o in odd:
            print("             but " + o)
    if not a.list:
        print("\n%d checked, %d to fix, %d not reached. A paper that exists can still not say what is claimed: open those that carry your argument." % (len(todo) - unsure, bad, unsure))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
