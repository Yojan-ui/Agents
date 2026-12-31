#!/usr/bin/env python3
"""Audit a spreadsheet model without loading it into context. Standard library only.

xlsx_audit.py model.xlsx [--max 15]
ERROR: error values, failed check cells, formulas with no calculated value.
WARN:  numbers typed inside formulas, a formula that breaks its row's pattern, a typed number in a formula row.
A check cell is a formula in a row whose label contains the word "check", and should equal 0 or TRUE.
"""
import argparse, re, sys, zipfile
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict

M = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
REF = re.compile(r"(?<![A-Za-z0-9_.])(\$?)([A-Z]{1,3})(\$?)(\d+)(?![\d(A-Za-z_])")
NUM = re.compile(r"(?<![A-Za-z0-9_.$])(\d+\.?\d*(?:[eE][+-]?\d+)?)(?![A-Za-z0-9_(!:])")
OK_NUM = {0, 1, 2, 12, 100, 360, 365, 4, 52}


def col_n(s):
    n = 0
    for ch in s:
        n = n * 26 + ord(ch) - 64
    return n


def strip(f):
    """Drop strings and sheet names so digits inside them are not read as numbers."""
    return re.sub(r"'[^']*'!", "S!", re.sub(r'"[^"]*"', '""', f))


def pattern(f, row, col):
    """Formula in relative form, so a copied formula gives the same text."""
    def rel(m):
        c = m[2] if m[1] else f"C[{col_n(m[2]) - col}]"
        r = m[4] if m[3] else f"R[{int(m[4]) - row}]"
        return r + c
    return REF.sub(rel, f)


def audit(path):
    out, stats = defaultdict(list), Counter()
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        shared = []
        if "xl/sharedStrings.xml" in names:
            shared = ["".join(t.text or "" for t in si.iter(M + "t"))
                      for si in ET.fromstring(z.read("xl/sharedStrings.xml"))]
        rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
        for sh in ET.fromstring(z.read("xl/workbook.xml")).iter(M + "sheet"):
            target = rels[sh.get(R + "id")].lstrip("/")
            target = target if target.startswith("xl/") else "xl/" + target
            if target not in names or "worksheets" not in target:
                continue
            name = sh.get("name")
            stats["sheets"] += 1
            if sh.get("state") in ("hidden", "veryHidden"):
                out["WARN hidden sheet"].append(name)
            for row in ET.fromstring(z.read(target)).iter(M + "row"):
                label, forms, typed = "", [], []
                for c in row.iter(M + "c"):
                    ref = c.get("r")
                    m = re.match(r"([A-Z]+)(\d+)", ref or "")
                    if not m:
                        continue
                    col, rown, typ = col_n(m[1]), int(m[2]), c.get("t", "n")
                    v, f = c.find(M + "v"), c.find(M + "f")
                    val = v.text if v is not None else None
                    where = f"{name}!{ref}"
                    if typ == "e":
                        out["ERROR error value"].append(f"{where} {val}")
                    if f is None:
                        if typ == "s" and val is not None:
                            label += " " + shared[int(val)]
                        elif typ == "inlineStr":
                            label += " " + "".join(t.text or "" for t in c.iter(M + "t"))
                        elif typ == "n" and val is not None:
                            typed.append((col, where, val))
                        continue
                    stats["formulas"] += 1
                    if val is None:
                        out["ERROR formula never calculated (open and recalculate first)"].append(where)
                    text = f.text or ""
                    forms.append((col, where, pattern(text, rown, col) if text else None, typ, val))
                    if text:
                        nums = [n for n in NUM.findall(REF.sub("", re.sub(r",\s*-?\d\)", ")", strip(text)) if "ROUND" in text.upper() else strip(text))) if float(n) not in OK_NUM]
                        if nums:
                            out["WARN number typed inside formula"].append(f"{where} ={text[:60]}")
                if re.search(r"\bchecks?\b", label, re.I):
                    for _, where, _, typ, val in forms:
                        if typ == "b":
                            bad = val == "0"
                        elif typ == "n" and val is not None:
                            bad = abs(float(val)) > 0.01
                        else:
                            bad = typ == "str" and (val or "").strip().upper() not in ("OK", "PASS", "TRUE", "")
                        if bad:
                            out["ERROR check cell fails"].append(f"{where} = {val}")
                pats = Counter(p for _, _, p, _, _ in forms if p)
                if len(forms) >= 4 and pats:
                    top, n = pats.most_common(1)[0]
                    if n >= 0.6 * len(forms):
                        first = min(c for c, *_ in forms)
                        for col, where, p, _, _ in forms:
                            if p and p != top and col != first:
                                out["WARN formula breaks its row's pattern"].append(where)
                        last = max(c for c, *_ in forms)
                        for col, where, val in typed:
                            if first < col < last:
                                out["WARN typed number inside a formula row"].append(f"{where} = {val}")
    return stats, out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("file")
    p.add_argument("--max", type=int, default=15, help="cells listed per problem")
    a = p.parse_args(argv)
    try:
        stats, out = audit(a.file)
    except (OSError, KeyError, zipfile.BadZipFile, ET.ParseError) as e:
        print(f"ERROR cannot read workbook: {e!r}")
        return 2
    print(f"sheets={stats['sheets']} formulas={stats['formulas']}")
    if not stats["formulas"]:
        print("WARN no formulas: this is a table of values, not a model")
    for k in sorted(out):
        v = out[k]
        more = f" (+{len(v) - a.max} more)" if len(v) > a.max else ""
        print(f"{k}: {len(v)}\n  " + "; ".join(v[:a.max]) + more)
    if not out and stats["formulas"]:
        print("clean")
    return 1 if any(k.startswith("ERROR") for k in out) else 0


if __name__ == "__main__":
    sys.exit(main())
