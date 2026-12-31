#!/usr/bin/env python3
"""PostToolUse and Stop: ask once per turn for the checks and the security review that a change still needs.

Checks: 3 or more code files, or a security-sensitive one, changed and nothing was run since.
Review: a security-sensitive file or page changed and no security specialist who did not write it looked at it.
Only timestamps, hashed paths and agent names are stored, one small log per session.
"""
import hashlib
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as c

CODE = (".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".go", ".rs", ".java", ".kt", ".swift", ".rb", ".php", ".cs", ".c", ".cc", ".cpp",
        ".h", ".vue", ".svelte", ".sql", ".prisma", ".tf", ".sh", ".dart", ".ipynb")
PAGE = (".html", ".htm", ".astro", ".ejs", ".erb", ".hbs", ".j2", ".jinja", ".njk", ".liquid")
VIEW = PAGE + (".tsx", ".jsx", ".vue", ".svelte")
SENSITIVE = re.compile(r"auth|login|log-in|signin|sign-in|signup|sign-up|passw|session|token|crypt|secret|permission|rbac|payment|billing|checkout|webhook|oauth|jwt|kem|dsa", re.I)
CHECK = re.compile(r"\b(pytest|unittest|vitest|jest|playwright|cypress|mypy|pyright|tsc|eslint|ruff|biome|clippy|govulncheck)\b"
                   r"|\b(npm|pnpm|yarn|bun|make|just|go|cargo|mvn|gradle|\./gradlew|dotnet|rails|bundle|mix|swift|flutter)\b[^|;&]*\b(test|lint|check|typecheck|type-check|vet|verify)\b", re.I)
SECURITY = {"cybersecurity-researcher", "application-security-architect", "cloud-security-specialist", "pqc-research-specialist"}


def log_path(session):
    return os.path.join(c.STATE, re.sub(r"[^\w-]", "", session or "none")[:80] + ".log")


def append(session, kind, value="-", agent="-"):
    os.makedirs(c.STATE, exist_ok=True)
    with open(log_path(session), "a", encoding="utf-8") as f:
        f.write("%f %s %s %s\n" % (time.time(), kind, value, re.sub(r"\s", "", str(agent or "-"))))


def wording_only(path, inp):
    """True when an edit to a page changes nothing but the words people read."""
    old, new = inp.get("old_string"), inp.get("new_string")
    if not old or new is None or not path.lower().endswith(VIEW):
        return False
    if not re.search(r"[<>{}()=;\"'`$]", old + new):
        return True
    return re.sub(r">[^<>{}]*<", "><", old) == re.sub(r">[^<>{}]*<", "><", new)


def record(data):
    s, tool, inp = data.get("session_id"), data.get("tool_name", ""), data.get("tool_input") or {}
    if tool in ("Edit", "Write", "NotebookEdit"):
        path = str(inp.get("file_path") or inp.get("notebook_path") or "")
        if path.lower().endswith(CODE + PAGE):
            root = c.project_root(data.get("cwd")) or ""
            rel = os.path.relpath(path, root) if root and c.inside(os.path.realpath(path), root) else os.path.basename(path)
            page, sensitive = path.lower().endswith(PAGE), SENSITIVE.search(rel) and not wording_only(path, inp)
            if sensitive or not page:
                kind = "page" if page else "sensitive" if sensitive else "edit"
                append(s, kind, hashlib.sha256(path.encode()).hexdigest()[:12], data.get("agent_type"))
    elif tool == "Bash" and CHECK.search(str(inp.get("command", ""))):
        append(s, "check")
    elif tool in ("Agent", "Task") and inp.get("subagent_type") in SECURITY:
        append(s, "security", agent=inp["subagent_type"])


def unreviewed(turn):
    """Sensitive files changed in this turn that no security specialist other than their authors looked at afterwards."""
    first, authors = {}, set()
    for i, (kind, value, agent) in enumerate(turn):
        if kind in ("sensitive", "page"):
            first.setdefault(value, i)
            authors.add(agent)
    last = max([i for i, (kind, _, agent) in enumerate(turn) if kind == "security" and agent not in authors], default=-1)
    return [f for f, i in first.items() if i > last]


def stop(data):
    session = data.get("session_id")
    try:
        with open(log_path(session), encoding="utf-8") as f:
            rows = [tuple((r.split() + ["-", "-"])[1:4]) for r in f if r.strip()]
    except OSError:
        return
    kinds = [r[0] for r in rows]
    turn = rows[max([i for i, k in enumerate(kinds) if k == "settled"], default=-1) + 1:]
    if turn:
        append(session, "settled")
    if data.get("stop_hook_active"):
        return
    recent = rows[max([i for i, k in enumerate(kinds) if k in ("check", "asked")], default=-1) + 1:]
    files, text = {r[1] for r in recent if r[0] in ("edit", "sensitive")}, []
    if len(files) >= 3 or any(r[0] == "sensitive" for r in recent):
        append(session, "asked")
        text.append("%d code file(s) changed and no test, type check or lint has passed since. Run the ones that cover the change. "
                    "If none exists or one cannot run, tell the user that plainly." % len(files))
    pending = unreviewed(turn)
    if pending:
        text.append("%d security-sensitive file(s), such as sign-in or payment code or pages, changed without an independent security review. "
                    "Have cybersecurity-researcher review only this change, fix what it confirms, and tell the user the outcome. "
                    "Skip it only if nothing but wording or styling changed, and say so." % len(pending))
    if text:
        print(json.dumps({"decision": "block", "reason": "[ai-org] " + " ".join(text)}))


if __name__ == "__main__":
    try:
        d = c.hook_input()
        stop(d) if d.get("hook_event_name") == "Stop" else record(d)
    except Exception as e:  # a reminder must never block work
        print("ai-org quality gate failed: %s" % e, file=sys.stderr)
