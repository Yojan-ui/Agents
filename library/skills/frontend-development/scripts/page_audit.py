#!/usr/bin/env python3
"""Static audit of HTML pages: accessibility, SEO basics, layout shift, weight. Standard library only.

page_audit.py index.html dist/ [--max 10]
It cannot see contrast, layout or anything rendered by JavaScript.
"""
import argparse, os, sys
from html.parser import HTMLParser
from collections import Counter, defaultdict

SKIP = {"node_modules", ".git", ".next", "vendor"}
NAMED = {"a", "button"}


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = defaultdict(list)
        self.ids, self.fors, self.heads = Counter(), set(), []
        self.inputs, self.open, self.metas = [], [], {}
        self.lang = self.title = self.main = False
        self.in_title = False
        self.label_depth = self.svg = 0

    def add(self, k, tag, a):
        hint = a.get("id") or a.get("name") or a.get("src") or a.get("href") or a.get("class") or ""
        self.out[k].append(f"line {self.getpos()[0]} <{tag}> {hint[:50]}".rstrip())

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if a.get("id"):
            self.ids[a["id"]] += 1
        named = bool(a.get("aria-label") or a.get("aria-labelledby") or a.get("title"))
        if tag == "html":
            self.lang = bool(a.get("lang"))
        elif tag == "title" and not self.svg:
            self.in_title = True
        elif tag == "svg":
            self.svg += 1
        elif tag == "main" or a.get("role") == "main":
            self.main = True
        elif tag == "meta":
            self.metas[(a.get("name") or a.get("property") or "").lower()] = a.get("content", "")
        elif tag == "label":
            self.label_depth += 1
            self.fors.add(a.get("for"))
        elif tag == "img":
            if "alt" not in a:
                self.add("ERROR image without alt", tag, a)
            elif self.open and a["alt"].strip():
                self.open[-1][2] = True
            if not (a.get("width") and a.get("height")) and "aspect-ratio" not in a.get("style", ""):
                self.add("WARN image without width and height (layout shift, unless CSS sizes it)", tag, a)
        elif tag in ("input", "select", "textarea"):
            if a.get("type", "text").lower() not in ("hidden", "submit", "button", "reset", "image"):
                self.inputs.append((a.get("id"), named or self.label_depth > 0, self.getpos()[0], tag))
        elif tag == "script" and a.get("src") and not ({"defer", "async"} & a.keys()) and a.get("type") != "module":
            self.add("WARN render-blocking script (fine at the end of body)", tag, a)
        elif tag == "iframe" and not named:
            self.add("ERROR iframe without title", tag, a)
        elif len(tag) == 2 and tag[0] == "h" and tag[1] in "123456":
            self.heads.append(int(tag[1]))
        if tag in NAMED:
            if tag == "a" and a.get("href", "").strip() in ("", "#") and "href" in a:
                self.add("WARN link goes nowhere", tag, a)
            self.open.append([tag, a, named or (tag == "a" and "href" not in a), self.getpos()[0]])
        elif self.open and named:
            self.open[-1][2] = True
        if tag in ("div", "span") and "onclick" in a and "role" not in a:
            self.add("ERROR clickable div or span is not keyboard reachable", tag, a)
        if "viewport" == a.get("name", "").lower() and "user-scalable=no" in a.get("content", "").replace(" ", ""):
            self.add("ERROR zoom disabled", tag, a)

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        elif tag == "svg":
            self.svg = max(0, self.svg - 1)
        elif tag == "label":
            self.label_depth = max(0, self.label_depth - 1)
        elif tag in NAMED and any(o[0] == tag for o in self.open):
            while self.open:
                t, a, ok, line = self.open.pop()
                if not ok:
                    self.out["ERROR link or button without a name"].append(f"line {line} <{t}>")
                if t == tag:
                    break

    def handle_data(self, d):
        if d.strip():
            if self.in_title:
                self.title = True
            if self.open:
                self.open[-1][2] = True

    def finish(self):
        o = self.out
        for ok, msg in ((self.lang, "ERROR no lang on <html>"), (self.title, "ERROR no <title>"),
                        ("viewport" in self.metas, "ERROR no viewport meta"),
                        (self.metas.get("description"), "WARN no meta description"),
                        (self.main, "WARN no <main> landmark"),
                        ("og:title" in self.metas, "WARN no Open Graph title (link previews)")):
            if not ok:
                o[msg].append("page")
        for i, ok, line, tag in self.inputs:
            if not ok and (not i or i not in self.fors):
                o["ERROR form field without a label"].append(f"line {line} <{tag}> {i or ''}".rstrip())
        dup = [i for i, n in self.ids.items() if n > 1]
        if dup:
            o["ERROR duplicate id"] += dup
        if self.heads.count(1) != 1:
            o["WARN page should have one h1"].append(f"found {self.heads.count(1)}")
        for x, y in zip(self.heads, self.heads[1:]):
            if y > x + 1:
                o["WARN heading level skipped"].append(f"h{x} to h{y}")
        return o


def files(paths):
    for p in paths:
        if os.path.isdir(p):
            for d, ds, fs in os.walk(p):
                ds[:] = [x for x in ds if x not in SKIP]
                yield from (os.path.join(d, f) for f in sorted(fs) if f.lower().endswith((".html", ".htm")))
        else:
            yield p


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--max", type=int, default=10)
    a = ap.parse_args(argv)
    errors = seen = 0
    for path in files(a.paths):
        seen += 1
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                raw = fh.read()
        except OSError as e:
            print(f"ERROR cannot read {path}: {e.strerror}")
            errors += 1
            continue
        pg = Page()
        pg.feed(raw)
        pg.close()
        out = pg.finish()
        print(f"{path} ({len(raw.encode()) / 1024:.0f} KB HTML)" + ("" if out else ": clean"))
        for k in sorted(out):
            v = out[k]
            errors += k.startswith("ERROR")
            more = f" (+{len(v) - a.max} more)" if len(v) > a.max else ""
            print(f"  {k}: " + "; ".join(v[:a.max]) + more)
    if not seen:
        print("ERROR no HTML files found")
        return 2
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
