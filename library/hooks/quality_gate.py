#!/usr/bin/env python3
"""PostToolUse and Stop: ask once for checks when significant code changed and nothing was run since.

Significant means 3 or more code files, or any file whose path looks security-sensitive.
Only timestamps and hashed paths are stored, one small log per session.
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
SENSITIVE = re.compile(r"auth|login|passw|session|token|crypt|secret|permission|rbac|payment|billing|checkout|webhook|oauth|jwt|kem|dsa", re.I)
CHECK = re.compile(r"\b(pytest|unittest|vitest|jest|playwright|cypress|mypy|pyright|tsc|eslint|ruff|biome|clippy|govulncheck)\b"
                   r"|\b(npm|pnpm|yarn|bun|make|just|go|cargo|mvn|gradle|\./gradlew|dotnet|rails|bundle|mix|swift|flutter)\b[^|;&]*\b(test|lint|check|typecheck|type-check|vet|verify)\b", re.I)
SECURITY = {"cybersecurity-researcher", "application-security-architect", "cloud-security-specialist", "pqc-research-specialist"}


def log_path(session):
    return os.path.join(c.STATE, re.sub(r"[^\w-]", "", session or "none")[:80] + ".log")


def append(session, kind, value=""):
    os.makedirs(c.STATE, exist_ok=True)
    with open(log_path(session), "a", encoding="utf-8") as f:
        f.write("%f %s %s\n" % (time.time(), kind, value))


def record(data):
    s, tool, inp = data.get("session_id"), data.get("tool_name", ""), data.get("tool_input") or {}
    if tool in ("Edit", "Write", "NotebookEdit"):
        path = str(inp.get("file_path") or inp.get("notebook_path") or "")
        if path.lower().endswith(CODE):
            root = c.project_root(data.get("cwd")) or ""
            rel = os.path.relpath(path, root) if root and c.inside(os.path.realpath(path), root) else os.path.basename(path)
            append(s, "sensitive" if SENSITIVE.search(rel) else "edit", hashlib.sha256(path.encode()).hexdigest()[:12])
            if data.get("agent_type") in SECURITY:
                append(s, "security")
    elif tool == "Bash" and CHECK.search(str(inp.get("command", ""))):
        append(s, "check")
    elif tool in ("Agent", "Task") and inp.get("subagent_type") in SECURITY:
        append(s, "security")


def stop(data):
    if data.get("stop_hook_active"):
        return
    try:
        with open(log_path(data.get("session_id")), encoding="utf-8") as f:
            rows = [r.split() for r in f if r.strip()]
    except OSError:
        return
    since = max([i for i, r in enumerate(rows) if r[1] in ("check", "asked")], default=-1)
    recent = rows[since + 1:]
    files = {r[2] for r in recent if r[1] in ("edit", "sensitive")}
    sensitive = any(r[1] == "sensitive" for r in recent)
    reviewed = any(r[1] == "security" for r in rows)
    if len(files) < 3 and not sensitive:
        return
    append(data.get("session_id"), "asked")
    text = ("[ai-org] %d code file(s) changed and no test, type check or lint has passed since. Run the ones that cover the change. "
            "If none exists or one cannot run, tell the user that plainly." % len(files))
    if sensitive and not reviewed:
        text += (" The change touches security-sensitive code, so also have a security specialist who did not write it review it "
                 "(cybersecurity-researcher), unless the edit is trivial.")
    print(json.dumps({"decision": "block", "reason": text}))


if __name__ == "__main__":
    try:
        d = c.hook_input()
        stop(d) if d.get("hook_event_name") == "Stop" else record(d)
    except Exception as e:  # a reminder must never block work
        print("ai-org quality gate failed: %s" % e, file=sys.stderr)
