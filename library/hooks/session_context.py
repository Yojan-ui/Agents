#!/usr/bin/env python3
"""SessionStart: print a short summary of the current project and remember its folder, so other projects can be kept apart."""
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as c
from detect import detect
from quality_gate import start as start_gate

DOCS = ("PROJECT_CONTEXT.md", "ARCHITECTURE.md", "TECH_STACK.md", "TECHNICAL_DECISIONS.md", "DEVELOPMENT_STATUS.md", "KNOWN_ISSUES.md")


def git(root, *args):
    try:
        r = subprocess.run(("git", "-C", root) + args, capture_output=True, text=True, timeout=3)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def main():
    data = c.hook_input()
    start = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
    root = c.project_root(start)
    if os.path.isdir(c.STATE):
        for f in os.listdir(c.STATE):
            p = os.path.join(c.STATE, f)
            try:
                if time.time() - os.path.getmtime(p) > 7 * 86400:
                    os.remove(p)
            except OSError:
                pass
    if not root:
        return
    reg = c.read_json(c.REGISTRY, {})
    reg = {k: v for k, v in reg.items() if os.path.isdir(k)} if isinstance(reg, dict) else {}
    for r in c.own_roots(start):
        reg[r] = time.strftime("%Y-%m-%d")
    c.write_json(c.REGISTRY, reg)
    start_gate(data.get("session_id"), root)

    info = detect(root)
    branch = git(root, "rev-parse", "--abbrev-ref", "HEAD")
    dirty = len([x for x in git(root, "status", "--porcelain").splitlines() if x])
    out = ["Project: %s (%s)%s" % (os.path.basename(root), root,
                                  ", branch %s, %d uncommitted files" % (branch, dirty) if branch else "")]
    if info["stack"]:
        out.append("Stack: " + ", ".join(info["stack"][:14]))
    if info["commands"]:
        out.append("Commands: " + "; ".join("%s: %s" % (k, " | ".join(v)) for k, v in info["commands"].items() if k != "dev"))
    if info["specialists"]:
        out.append("Specialists that fit this stack: " + ", ".join(info["specialists"][:8]) + ". Choose by task, not all of them.")
    have = [d for d in DOCS if os.path.exists(os.path.join(root, d))]
    if have:
        out.append("Context files (read when relevant): " + ", ".join(have))
    else:
        out.append("No project context files yet. The project-setup skill creates them.")
    agents = os.path.join(root, ".claude", "agents")
    if os.path.isdir(agents):
        names = sorted(f[:-3] for _, _, fs in os.walk(agents) for f in fs if f.endswith(".md"))
        if names:
            out.append("Project agents (these replace global agents of the same name): " + ", ".join(names))
    c.emit("SessionStart", additionalContext="\n".join(out))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # a summary must never stop a session from starting
        print("ai-org session summary failed: %s" % e, file=sys.stderr)
