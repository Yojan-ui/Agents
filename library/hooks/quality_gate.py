#!/usr/bin/env python3
"""PostToolUse and Stop: ask once per turn for the checks and the security review that a change still needs.

Checks: 3 or more code files, or a security-sensitive one, changed and nothing was run since.
Review: a security-sensitive file or page changed and no security specialist who did not write it looked at it.
Files changed through shell commands are found with git, so outside a git repository only Edit and Write are seen.
Only timestamps, hashed paths and agent names are stored, two small files per session.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as c
from scope_guard import blocked

CODE = (".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".go", ".rs", ".java", ".kt", ".swift", ".rb", ".php", ".cs", ".c", ".cc", ".cpp",
        ".h", ".vue", ".svelte", ".sql", ".prisma", ".tf", ".sh", ".dart", ".ipynb")
PAGE = (".html", ".htm", ".astro", ".ejs", ".erb", ".hbs", ".j2", ".jinja", ".njk", ".liquid")
VIEW = PAGE + (".tsx", ".jsx", ".vue", ".svelte")
SENSITIVE = re.compile(r"auth|login|log-in|signin|sign-in|signup|sign-up|passw|session|token|crypt|secret|permission|rbac|payment|billing|checkout|webhook|oauth|jwt|kem|dsa", re.I)
CHECK = re.compile(r"\b(pytest|unittest|vitest|jest|playwright|cypress|mypy|pyright|tsc|eslint|ruff|biome|clippy|govulncheck)\b"
                   r"|\b(npm|pnpm|yarn|bun|make|just|go|cargo|mvn|gradle|\./gradlew|dotnet|rails|bundle|mix|swift|flutter)\b[^|;&]*\b(test|lint|check|typecheck|type-check|vet|verify)\b", re.I)
SECURITY = {"cybersecurity-researcher", "application-security-architect", "cloud-security-specialist", "pqc-research-specialist"}
READ_ONLY = {"cybersecurity-researcher", "research-validation-specialist", "technical-judge", "product-judge", "impact-judge"}


def log_path(session):
    return c.state_file(session, ".log")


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


def key(path):
    return hashlib.sha256(os.path.realpath(path).encode()).hexdigest()[:12]


def note(session, root, path, agent, wording):
    """Log one changed file, if it is code or a page that matters."""
    low, real = path.lower(), os.path.realpath(path)
    if not low.endswith(CODE + PAGE):
        return
    rel = os.path.relpath(real, root) if root and c.inside(real, root) else os.path.basename(path)
    page, sensitive = low.endswith(PAGE), bool(SENSITIVE.search(rel)) and not wording()
    if sensitive or not page:
        append(session, "page" if page else "sensitive" if sensitive else "edit", key(path), "-" if agent in READ_ONLY else agent)


def git(root, *args):
    try:
        r = subprocess.run(("git", "--no-optional-locks", "-C", root) + args, capture_output=True, text=True, timeout=4)
        return r.stdout if r.returncode == 0 else ""
    except (OSError, ValueError, subprocess.SubprocessError):
        return ""


def seen_path(session):
    return c.state_file(session, ".seen")


def start(session, root):
    """Remember when the session began, so that work left from before is not counted."""
    if session and root and not os.path.exists(seen_path(session)):
        c.write_json(seen_path(session), {"since": time.time(), "head": git(root, "rev-parse", "HEAD").strip(), "files": {}})


def shell_changes(session, root, command):
    """Yield files that a shell command changed since the last look, including ones it also committed."""
    seen = c.read_json(seen_path(session), None) or {"since": time.time() - 30, "head": "", "files": {}}
    names = [x[3:] for x in git(root, "status", "--porcelain", "-z", "--no-renames", "-uall").split("\0") if x and x[:2].strip() != "D"]
    head = git(root, "rev-parse", "HEAD").strip()
    if seen["head"] and head != seen["head"] and re.search(r"\bgit\b.*\bcommit\b", command, re.S):
        names += git(root, "diff", "--name-only", "-z", "--no-renames", seen["head"], head).split("\0")
    changed = []
    for name in dict.fromkeys(names):
        path = os.path.join(root, name)
        if not name.lower().endswith(CODE + PAGE):
            continue
        try:
            when = os.stat(path).st_mtime
        except OSError:
            continue
        if when >= seen["since"] and seen["files"].get(key(path)) != when:
            seen["files"][key(path)] = when
            changed.append(path)
    seen["head"] = head
    c.write_json(seen_path(session), seen)
    return changed[:200]


def same_but_wording(root, path):
    lines = git(root, "diff", "-U0", "HEAD", "--", path).split("\n@@", 1)[1:]
    body = lines[0].split("\n")[1:] if lines else []
    old, new = ("\n".join(x[1:] for x in body if x.startswith(sign)) for sign in "-+")
    return wording_only(path, {"old_string": old, "new_string": new})


def record(data):
    s, tool, inp = data.get("session_id"), data.get("tool_name", ""), data.get("tool_input") or {}
    agent, service = data.get("agent_type"), c.paid_service(tool, inp)
    if service:  # approved and done, so guard.py can count it
        path = c.state_file(s, ".paid")
        counts = c.read_json(path, {})
        c.write_json(path, dict(counts, **{service: counts.get(service, 0) + 1}))
    if tool in ("Edit", "Write", "NotebookEdit"):
        path = str(inp.get("file_path") or inp.get("notebook_path") or "")
        root = c.project_root(data.get("cwd")) or ""
        note(s, root, path, agent, lambda: wording_only(path, inp))
        seen = c.read_json(seen_path(s), None)
        if seen and os.path.exists(path):  # so the next shell command does not report it again
            seen["files"][key(path)] = os.stat(path).st_mtime
            c.write_json(seen_path(s), seen)
    elif tool in c.SHELLS:
        command, root = str(inp.get("command", "")), c.project_root(data.get("cwd"))
        if root and blocked(command):  # None means that it can only inspect or test
            for path in shell_changes(s, root, command):
                note(s, root, path, agent, lambda: same_but_wording(root, path))
        if CHECK.search(command):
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
