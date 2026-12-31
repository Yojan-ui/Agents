#!/usr/bin/env python3
"""PreToolUse hook used inside specialist agents.

auditor: Bash may only inspect.   advisor: the same, and Write/Edit may only touch documents.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as c
from shellparse import segments

INSPECT = {"ls", "cat", "head", "tail", "wc", "grep", "egrep", "rg", "find", "fd", "tree", "file", "stat", "du", "df", "pwd", "cd", "echo",
           "printf", "sort", "uniq", "cut", "tr", "diff", "cmp", "jq", "yq", "awk", "sed", "nl", "column", "basename", "dirname", "realpath",
           "readlink", "which", "type", "true", "false", "test", "[", "[[", "date", "uname", "md5", "md5sum", "shasum", "sha256sum", "xxd",
           "strings", "openssl", "sleep", "for", "while", "if", "done", "fi", "in"}
GIT = {"status", "log", "diff", "show", "blame", "ls-files", "ls-tree", "grep", "rev-parse", "describe", "shortlog", "cat-file", "check-ignore", "rev-list", "merge-base"}
RUN = [re.compile(p) for p in (
    r"^(npm|pnpm|yarn|bun) (audit(?! fix)|ls|list|outdated|why|view|test|run (?!\S*(fix|write|update))(test|lint|type-?check|check)\S*)( |$)",
    r"^(npx |pnpm exec |bunx )?(tsc .*--noEmit|eslint(?!.*--fix)|vitest run|jest|playwright test|biome (check|lint)(?!.*--(write|fix|apply)))",
    r"^(python3?|uv run|poetry run)( python3?)? -m (pytest|unittest|mypy|pip_audit|bandit)\b", r"^(uv run |poetry run )?(pytest|mypy|pyright|bandit|pip-audit|ruff check(?!.*--fix)|semgrep|gitleaks|trivy|checkov|osv-scanner)\b",
    r"^(go (test|vet|list|version)|govulncheck|cargo (test|check|clippy|audit|tree)(?!.*--fix)|bundle audit|composer audit)\b",
    r"^python3? \S*/\.claude/skills/[\w-]+/scripts/[\w.]+\.py\b", r"^python3? \S*/ai-org/org\.py (envkeys|detect|doctor)\b",
    r"^(node|python3?|go|npm|git|docker|terraform|kubectl) (--version|-v|-V)$", r"^terraform (validate|show|fmt -check)", r"^kubectl (get|describe|logs|version)\b")]
DOCS = (".md", ".mdx", ".txt", ".csv", ".tex", ".bib", ".rst")


def blocked(cmd):
    for words, redirs, _ in segments(cmd):
        for op, target in redirs:
            if ">" in op and not target.startswith(("/dev/null", "/tmp/", "/private/tmp/", "&")) and target not in ("1", "2"):
                return "writes to %s" % target
        if not words:
            continue
        prog, line = os.path.basename(words[0]), " ".join([os.path.basename(words[0])] + words[1:])
        if prog in INSPECT:
            if prog == "sed" and re.search(r" -\w*i|--in-place", line) or prog == "find" and re.search(r" -(delete|exec|execdir|ok|fprint\w*)\b", line) \
                    or prog == "awk" and re.search(r"system\(|>\s*\"", line) or prog == "sort" and " -o" in line:
                return "can change files (%s)" % prog
            if prog == "openssl" and re.search(r" -out\b", line):
                return "writes a file"
            continue
        if prog == "git":
            i = 1
            while i < len(words) and words[i] in ("-C", "--no-pager", "--no-optional-locks"):
                i += 2 if words[i] == "-C" else 1
            sub = words[i] if i < len(words) else ""
            if sub in GIT and "--output" not in line:
                continue
            return "is a git command that can change the repository (%s)" % sub
        if not any(r.search(line) for r in RUN):
            return "runs %s, which is not on the inspection list" % prog
    return None


def main():
    mode, data = (sys.argv[1:] or ["auditor"])[0], c.hook_input()
    tool, inp = data.get("tool_name", ""), data.get("tool_input") or {}
    if tool == "Bash":
        why = blocked(str(inp.get("command", "")))
        if why:
            c.decide("deny", "This specialist has inspection-only Bash, and the command %s. Propose the change in your report instead." % why)
    elif tool in ("Write", "Edit"):
        if mode == "auditor":
            c.decide("deny", "This specialist is read-only. Propose the change in your report.")
        elif not str(inp.get("file_path", "")).lower().endswith(DOCS):
            c.decide("deny", "This specialist writes documents only (%s). Hand code changes to the specialist who owns them." % ", ".join(DOCS))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        c.decide("deny", "The scope check failed (%s), so the call was stopped." % e)
