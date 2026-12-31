#!/usr/bin/env python3
"""Cheap first pass for security review: likely secrets and risky code. Standard library only.

sec_sweep.py <dir> [--max 8]
Prints leads to trace by hand, not findings. Secrets are always masked. Nothing leaves the machine.
"""
import argparse, os, re, sys
from collections import defaultdict

SKIP = {"node_modules", ".git", "dist", "build", ".next", "vendor", "__pycache__", ".venv", "venv", "target", "coverage"}
BIN = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".zip", ".gz", ".woff", ".woff2", ".ttf", ".mp4",
       ".so", ".dll", ".exe", ".class", ".jar", ".pyc", ".xlsx", ".docx", ".map", ".lock", ".svg"}
SECRET = [
    ("private key", r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----"),
    ("AWS key id", r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    ("GitHub token", r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{50,})"),
    ("Slack token", r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    ("Stripe live key", r"\b[sr]k_live_[A-Za-z0-9]{16,}"),
    ("Google API key", r"\bAIza[A-Za-z0-9_-]{35}"),
    ("LLM API key", r"\bsk-(?:ant-|proj-)[A-Za-z0-9_-]{20,}"),
    ("password in URL", r"\b[a-z][a-z0-9+]*://[^\s:/@'\"]+:(?![\$<{%])[^\s@'\"/]{4,}@"),
    ("hardcoded credential", r"(?i)(?:password|passwd|secret|api_?key|auth_?token|access_?token)['\"]?\s*[:=]\s*"
                             r"['\"](?!\$|<|\{|%|your|change|example|xxx|test|placeholder)[^'\"\s]{8,}['\"]"),
]
PY, JS, ANY = (".py",), (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte", ".html"), None
CODE = [
    ("command injection", PY, r"shell\s*=\s*True|os\.(?:system|popen)\("),
    ("command injection", JS, r"child_process|\bexecSync\(|\bexec\(\s*[`'\"].*\$\{"),
    ("code execution", PY + JS, r"(?<![\w.])(?:eval|exec)\(\s*(?![\"'`)])|new Function\("),
    ("unsafe deserialisation", PY, r"\bpickle\.loads?\(|yaml\.load\((?!.*Safe)|\bmarshal\.loads"),
    ("SQL built from strings", ANY, r"(?i)(?:execute|query|raw)\w*\(\s*(?:f[\"']|[\"'`][^\"'`]*(?:select|insert|update|delete)\b[^\"'`]*(?:[\"']\s*(?:\+|%(?!s))|\$\{))"),
    ("XSS sink", JS, r"dangerouslySetInnerHTML|\.innerHTML\s*=|document\.write\(|v-html=|\{@html"),
    ("template autoescape off", PY + (".html", ".j2"), r"\|\s*safe\b|autoescape\s*=\s*False|mark_safe\("),
    ("TLS check disabled", ANY, r"verify\s*=\s*False|rejectUnauthorized\s*:\s*false|InsecureSkipVerify\s*:\s*true"),
    ("weak hash or cipher", ANY, r"(?i)\b(?:md5|sha1)\(|createHash\(\s*['\"](?:md5|sha1)|MODE_ECB"),
    ("predictable randomness near a token", ANY, r"(?i)(?:token|secret|password|otp|session)\w*\s*=.*(?:Math\.random|random\.(?:rand|choice))"),
    ("JWT not verified", ANY, r"(?i)verify_signature['\"]?\s*:\s*False|algorithms?\s*[:=]\s*\[?\s*['\"]none"),
    ("CORS open to all", ANY, r"(?i)access-control-allow-origin['\"]?\s*[:,]\s*['\"]\*|allow_origins\s*=\s*\[\s*['\"]\*"),
    ("debug mode on", PY, r"\bdebug\s*=\s*True|\bDEBUG\s*=\s*True"),
    ("server fetches a request value", ANY, r"(?:requests\.\w+|fetch|axios(?:\.\w+)?|urlopen)\(\s*(?:req|request|params|body|input)\b"),
    ("container or CI risk", (".yml", ".yaml"), r"privileged:\s*true|pull_request_target|\$\{\{\s*github\.event\.(?:issue|comment|pull_request)\.(?:title|body)"),
]


def mask(line, m):
    s = m.group(0)
    return (line[:m.start()] + s[:4] + "***" + line[m.end():]).strip()[:90]


def sweep(root):
    leads, n = defaultdict(list), 0
    secrets = [(k, re.compile(p)) for k, p in SECRET]
    code = [(k, e, re.compile(p)) for k, e, p in CODE]
    walk = os.walk(root) if os.path.isdir(root) else [(os.path.dirname(root) or ".", [], [os.path.basename(root)])]
    for d, ds, fs in walk:
        ds[:] = sorted(x for x in ds if x not in SKIP)
        for f in sorted(fs):
            ext, path = os.path.splitext(f)[1].lower(), os.path.join(d, f)
            if ext in BIN or f.endswith((".min.js", "package-lock.json")) or os.path.islink(path):
                continue
            try:
                if os.path.getsize(path) > 2_000_000:
                    leads["NOTE skipped, over 2 MB"].append(path)
                    continue
                with open(path, encoding="utf-8", errors="replace") as fh:
                    text = fh.read()
            except OSError:
                leads["NOTE unreadable"].append(path)
                continue
            if "\0" in text[:1000]:
                continue
            n += 1
            rel = os.path.relpath(path, root) if os.path.isdir(root) else path
            if f == ".env" or (f.startswith(".env.") and not f.endswith(("example", "sample", "template"))):
                leads["SECRET env file present (is it ignored by git?)"].append(rel)
            for i, line in enumerate(text.splitlines(), 1):
                line = line[:2000]
                hit = next(((k, m) for k, r in secrets if (m := r.search(line))), None)
                if hit:
                    leads[f"SECRET {hit[0]}"].append(f"{rel}:{i} {mask(line, hit[1])}" if hit[0] != "private key"
                                                     else f"{rel}:{i}")
                    continue
                for k, exts, r in code:
                    if (exts is None or ext in exts) and r.search(line):
                        leads[f"CODE {k}"].append(f"{rel}:{i} {line.strip()[:90]}")
    return n, leads


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("dir")
    p.add_argument("--max", type=int, default=8, help="lines shown per kind")
    a = p.parse_args(argv)
    if not os.path.exists(a.dir):
        print(f"ERROR no such path: {a.dir}")
        return 2
    n, leads = sweep(a.dir)
    print(f"scanned {n} files, {sum(len(v) for k, v in leads.items() if not k.startswith('NOTE'))} leads"
          " (trace each one; authorisation and logic flaws are not covered)")
    for k in sorted(leads, key=lambda k: (not k.startswith("SECRET"), k)):
        v = leads[k]
        print(f"{k}: {len(v)}")
        for x in v[:a.max]:
            print(f"  {x}")
        if len(v) > a.max:
            print(f"  +{len(v) - a.max} more")
    return 1 if any(not k.startswith("NOTE") for k in leads) else 0


if __name__ == "__main__":
    sys.exit(main())
