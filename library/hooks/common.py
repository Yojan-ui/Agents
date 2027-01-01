"""Shared helpers for the ai-org hooks. Python 3.9+, standard library only."""
import json
import os
import re
import sys

HOME = os.path.realpath(os.path.expanduser("~"))
CLAUDE = os.path.join(HOME, ".claude")
ORG = os.path.join(CLAUDE, "ai-org")
REGISTRY = os.path.join(ORG, "projects.json")
CONFIG = os.path.join(ORG, "config.json")
STATE = os.path.join(ORG, "state")
SHELLS = ("Bash", "Monitor", "mcp__terminal__run_in_terminal")  # tools that run the shell command in their "command" field
PAID_TOOL = re.compile(r"^(?!get|list|show|search|cancel|delete)\w*?(generate|edit|extend|upscale|animate|dub|design|execute|run|create(?=[_-](image|video|speech|music|avatar_video)))"
                       r"[_-](\w+[_-])?(images?|videos?|speech|music|audio|sounds?|voice|presets?|model|avatar|app|flow|flow_nodes|in_flow)\b", re.I)
PAID_COMMAND = re.compile(r"\b(higgsfield|higgs|hf)\s+generate\s+create\b|@higgsfield/cli\S*\s+generate\s+create\b")
PAID_EVERY = 10  # approved generations before asking again
MANIFESTS = ("package.json", "pyproject.toml", "requirements.txt", "go.mod", "Cargo.toml", "pom.xml",
             "build.gradle", "build.gradle.kts", "Gemfile", "composer.json", "pubspec.yaml", "Package.swift", "CLAUDE.md")


def read_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, sort_keys=True)
        f.write("\n")
    os.replace(tmp, path)


def paid_service(tool, inp):
    """The service whose credits this call spends on generated media, or None. Cost estimates are free."""
    if tool in SHELLS:
        return "Higgsfield" if PAID_COMMAND.search(str(inp.get("command", ""))) else None
    parts = tool.split("__")
    if parts[0] != "mcp" or len(parts) < 3 or not PAID_TOOL.search(parts[-1].replace("-", "_")):
        return None
    return None if any(inp.get(k) is True for k in ("estimate_only", "get_cost", "dry_run")) else parts[1]


def hook_input():
    try:
        return json.load(sys.stdin)
    except ValueError:
        return {}


def emit(event, **fields):
    print(json.dumps({"hookSpecificOutput": dict(hookEventName=event, **fields)}))


def decide(decision, reason):
    emit("PreToolUse", permissionDecision=decision, permissionDecisionReason="[ai-org] " + reason)


def inside(path, root):
    return path == root or path.startswith(root.rstrip(os.sep) + os.sep)


def project_root(start):
    """Nearest git root above start, else nearest folder with a manifest, else None. Never the home folder."""
    start = os.path.realpath(start or os.getcwd())
    fallback, d = None, start
    while True:
        if d in (HOME, os.path.dirname(d)):
            return fallback
        if os.path.exists(os.path.join(d, ".git")):
            return d
        if fallback is None and any(os.path.exists(os.path.join(d, m)) for m in MANIFESTS):
            fallback = d
        d = os.path.dirname(d)


def own_roots(start):
    """The project root, plus the main checkout when this is a git worktree."""
    root = project_root(start)
    if not root:
        return []
    roots = [root]
    try:
        with open(os.path.join(root, ".git"), encoding="utf-8") as f:
            m = re.match(r"gitdir:\s*(.+)", f.read())
        if m:
            gitdir = os.path.realpath(os.path.join(root, m.group(1).strip()))
            if os.sep + ".git" + os.sep in gitdir:
                roots.append(gitdir.split(os.sep + ".git" + os.sep)[0])
    except OSError:
        pass
    return roots


def session_roots(data):
    """The folder this session works in, then the main checkout if that folder is a git worktree.

    For a worktree session, the desktop app points CLAUDE_PROJECT_DIR at the main checkout and only cwd names the worktree.
    """
    start = own_roots(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd())
    here = own_roots(data["cwd"]) if data.get("cwd") else []
    return here + [r for r in start if r not in here] if set(here) & set(start) else start


def state_file(session, suffix):
    return os.path.join(STATE, re.sub(r"[^\w-]", "", str(session or "none"))[:80] + suffix)
