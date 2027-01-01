#!/usr/bin/env python3
"""Manage the global engineering organisation for Claude Code. Python 3.9+, standard library only.

  install [--dry-run] [--force]   copy agents, Skills, the routing rule and hooks into ~/.claude, keeping your own files
  uninstall                       remove only what install added and you have not edited
  doctor [project]                check the installation, duplicates and project overrides
  validate                        check the library before installing it
  init [project]                  add missing project files; never replaces an existing one
  detect [project]                show the detected stack
  override <agent> [project]      copy a global agent into a project so that project can change it
  share <folder>                  let every project read this folder
  unshare <folder>                close it again
  envkeys <file>                  list variable names in an env file, never their values
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, "library")
HOOKDIR = os.path.join(LIB, "hooks") if os.path.isdir(LIB) else os.path.join(HERE, "hooks")
sys.path.insert(0, HOOKDIR)
sys.dont_write_bytecode = True
import common as c  # noqa: E402
from detect import detect  # noqa: E402

VERSION = open(os.path.join(HERE, "VERSION")).read().strip()
MANIFEST = os.path.join(c.ORG, "manifest.json")
SETTINGS = os.path.join(c.CLAUDE, "settings.json")
DOCS = ["PROJECT_CONTEXT.md", "ARCHITECTURE.md", "TECH_STACK.md", "TECHNICAL_DECISIONS.md", "DEVELOPMENT_STATUS.md", "KNOWN_ISSUES.md"]
HOOK = 'python3 "$HOME/.claude/ai-org/hooks/%s"'
HOOKS = {
    "SessionStart": [("", "session_context.py", 15)],
    "DirectoryAdded": [("", "session_context.py", 10)],
    "PreToolUse": [("Bash|Monitor|Read|Edit|Write|NotebookEdit|Grep|Glob|SendUserFile", "guard.py", 10), ("^mcp__", "guard.py", 10)],
    "PostToolUse": [("Edit|Write|NotebookEdit|Bash|Monitor|Agent|Task", "quality_gate.py", 10), ("^mcp__", "quality_gate.py", 10),
                    ("__(request_directory|change_directory)$", "session_context.py", 10)],
    "Stop": [("", "quality_gate.py", 10)],
}
AGENT_KEYS = {"name", "description", "tools", "disallowedTools", "model", "permissionMode", "maxTurns", "autoCompactWindow", "skills",
              "mcpServers", "hooks", "memory", "background", "omitClaudeMd", "effort", "isolation", "color", "initialPrompt", "experimental"}
SKILL_KEYS = {"name", "description", "when_to_use", "argument-hint", "arguments", "disable-model-invocation", "user-invocable", "allowed-tools",
              "disallowed-tools", "model", "effort", "context", "agent", "background", "hooks", "paths", "shell", "metadata", "license", "compatibility"}
SECTIONS = ["Expertise", "Method", "First principles", "Toolkit", "Standards", "Deliverables", "Implementation", "Failure analysis",
            "Collaboration", "Evidence", "Limits"]


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write(path, text):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def files_under(root):
    for d, dirs, fs in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x != "__pycache__")
        for f in sorted(fs):
            if not f.startswith(".") and not f.endswith(".pyc"):
                yield os.path.join(d, f)


def frontmatter(text):
    """Top-level keys of a YAML front matter block, as raw strings. Enough for the flat fields used here."""
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        return None
    out = {}
    for line in m.group(1).splitlines():
        k = re.match(r"([A-Za-z][\w-]*):\s*(.*)$", line)
        if k:
            v = k.group(2).strip()
            if v[:1] == "'" and v[-1:] == "'" and len(v) > 1:
                v = v[1:-1].replace("''", "'")
            elif v[:1] == '"' and v[-1:] == '"' and len(v) > 1:
                v = v[1:-1]
            out[k.group(1)] = v
    return out


def agent_names(folder):
    names = {}
    if os.path.isdir(folder):
        for p in files_under(folder):
            if p.endswith(".md"):
                fm = frontmatter(read(p)) or {}
                names.setdefault(fm.get("name") or os.path.basename(p)[:-3], []).append(p)
    return names


def render(text):
    def sub(m):
        return read(os.path.join(LIB, "protocols", m.group(1) + ".md")).strip()
    return re.sub(r"^@@(\w+)@@$", sub, text, flags=re.M)


def desired():
    """Everything install places, as {path relative to ~/.claude: text}."""
    out = {}
    for p in files_under(os.path.join(LIB, "agents")):
        out["agents/" + os.path.relpath(p, os.path.join(LIB, "agents")).replace(os.sep, "/")] = render(read(p))
    for p in files_under(os.path.join(LIB, "skills")):
        out["skills/" + os.path.relpath(p, os.path.join(LIB, "skills")).replace(os.sep, "/")] = read(p)
    out["rules/ai-org.md"] = read(os.path.join(LIB, "rules", "ai-org.md"))
    for p in files_under(os.path.join(LIB, "hooks")):
        out["ai-org/hooks/" + os.path.basename(p)] = read(p)
    for p in files_under(os.path.join(HERE, "templates")):
        out["ai-org/templates/" + os.path.basename(p)] = read(p)
    out["ai-org/org.py"] = read(os.path.abspath(__file__))
    out["ai-org/VERSION"] = VERSION + "\n"
    return out


# ---------- settings ----------

def load_settings():
    if not os.path.exists(SETTINGS):
        return {}
    data = json.loads(read(SETTINGS) or "{}")
    if not isinstance(data, dict) or not isinstance(data.get("hooks", {}), dict):
        raise ValueError("settings.json does not have the expected shape")
    return data


def without_ours(settings):
    s = json.loads(json.dumps(settings))
    hooks = s.get("hooks", {})
    for event in list(hooks):
        groups = []
        for g in hooks[event]:
            keep = [h for h in g.get("hooks", []) if "/.claude/ai-org/hooks/" not in str(h.get("command", ""))]
            if keep or not g.get("hooks"):
                groups.append(dict(g, hooks=keep) if "hooks" in g else g)
        if groups:
            hooks[event] = groups
        else:
            del hooks[event]
    if "hooks" in s and not hooks:
        del s["hooks"]
    return s


def with_ours(settings):
    s = without_ours(settings)
    for event, items in HOOKS.items():
        for matcher, script, timeout in items:
            g = {"hooks": [{"type": "command", "command": HOOK % script, "timeout": timeout}]}
            if matcher:
                g = dict(matcher=matcher, **g)
            s.setdefault("hooks", {}).setdefault(event, []).append(g)
    return s


# ---------- commands ----------

def install(a):
    if not os.path.isdir(LIB):
        return fail("run install from the library folder, not from the installed copy")
    if validate(quiet=True):
        return fail("the library has errors. Run: python3 org.py validate")
    if os.environ.get("CLAUDE_CONFIG_DIR"):
        return fail("CLAUDE_CONFIG_DIR is set. This library supports the default ~/.claude folder only")
    try:
        old_settings = load_settings()
    except ValueError as e:
        return fail("cannot read %s (%s). Nothing was changed" % (SETTINGS, e))
    old = c.read_json(MANIFEST, {}).get("files", {})
    want, stamp = desired(), time.strftime("%Y%m%d-%H%M%S")
    backup = os.path.join(c.ORG, "backups", stamp)
    owned_agents = {os.path.join(c.CLAUDE, k) for k in old if k.startswith("agents/")}
    yours = {n for n, ps in agent_names(os.path.join(c.CLAUDE, "agents")).items() if any(p not in owned_agents for p in ps)}
    your_skills = {d for d in (os.listdir(os.path.join(c.CLAUDE, "skills")) if os.path.isdir(os.path.join(c.CLAUDE, "skills")) else [])
                   if not any(k.startswith("skills/%s/" % d) for k in old)}
    new, skipped, edited, counts = {}, [], [], {"added": 0, "updated": 0, "unchanged": 0, "removed": 0}

    def save_backup(rel):
        dst = os.path.join(backup, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(os.path.join(c.CLAUDE, rel), dst)

    for rel, text in sorted(want.items()):
        path = os.path.join(c.CLAUDE, rel)
        name = os.path.basename(rel)[:-3]
        if rel.startswith("agents/") and name in yours:
            skipped.append("agent " + name)
            continue
        if rel.startswith("skills/") and rel.split("/")[1] in your_skills:
            if rel.endswith("/SKILL.md"):
                skipped.append("skill " + rel.split("/")[1])
            continue
        if os.path.exists(path):
            current = read(path)
            if current == text:
                new[rel] = sha(text)
                counts["unchanged"] += 1
                continue
            mine = rel in old
            if (not mine or sha(current) != old[rel]) and not a.force:
                edited.append(rel)
                if mine:
                    new[rel] = old[rel]
                continue
            if not a.dry_run:
                save_backup(rel)
            counts["updated"] += 1
        else:
            counts["added"] += 1
        new[rel] = sha(text)
        if not a.dry_run:
            write(path, text)
    for rel, digest in old.items():
        path = os.path.join(c.CLAUDE, rel)
        if rel not in want and os.path.exists(path):
            if sha(read(path)) == digest:
                counts["removed"] += 1
                if not a.dry_run:
                    save_backup(rel)
                    os.remove(path)
                    prune(path)
            else:
                edited.append(rel)
    settings = with_ours(old_settings)
    changed = settings != old_settings
    if changed and not a.dry_run:
        if os.path.exists(SETTINGS):
            save_backup("settings.json")
        write(SETTINGS, json.dumps(settings, indent=2) + "\n")
    if not a.dry_run:
        cfg = c.read_json(c.CONFIG, {})
        cfg["shared"] = sorted(set(cfg.get("shared", [])) | {os.path.realpath(HERE)})
        c.write_json(c.CONFIG, cfg)
        c.write_json(MANIFEST, {"version": VERSION, "library": HERE, "installed": stamp, "files": new})
    print("%s version %s in %s" % ("Would install" if a.dry_run else "Installed", VERSION, c.CLAUDE))
    print("  agents %d, skills %d" % (sum(k.startswith("agents/") for k in new), sum(k.endswith("/SKILL.md") for k in new)))
    print("  files: " + ", ".join("%s %d" % kv for kv in counts.items()))
    print("  settings.json: %s" % ("hooks added, everything else kept" if changed else "already correct"))
    if skipped:
        print("  kept yours, so ours was not installed: " + ", ".join(skipped))
    if edited:
        print("  different on disk, left alone (use --force to replace, with a backup): " + ", ".join(edited))
    if os.path.isdir(backup):
        print("  backup: " + backup)
    return 0


def prune(path):
    d = os.path.dirname(path)
    while c.inside(d, c.CLAUDE) and d != c.CLAUDE and os.path.basename(d) not in ("agents", "skills", "rules") and not os.listdir(d):
        os.rmdir(d)
        d = os.path.dirname(d)


def uninstall(a):
    man = c.read_json(MANIFEST, {})
    if not man:
        return fail("nothing installed")
    try:
        old = load_settings()
    except ValueError as e:
        return fail("cannot read settings.json (%s). Nothing was changed" % e)
    kept = []
    for rel, digest in man["files"].items():
        path = os.path.join(c.CLAUDE, rel)
        if os.path.exists(path):
            if sha(read(path)) == digest:
                os.remove(path)
                prune(path)
            else:
                kept.append(rel)
    if without_ours(old) != old:
        write(SETTINGS, json.dumps(without_ours(old), indent=2) + "\n")
    for p in (MANIFEST, c.CONFIG, c.REGISTRY):
        if os.path.exists(p):
            os.remove(p)
    for d in (c.STATE, os.path.join(c.ORG, "hooks", "__pycache__")):
        shutil.rmtree(d, ignore_errors=True)
    print("Removed. Backups stay in %s" % os.path.join(c.ORG, "backups"))
    if kept:
        print("Kept because you edited them: " + ", ".join(kept))
    return 0


def validate(a=None, quiet=False):
    errors, names, bodies = [], {}, {}
    agents = [p for p in files_under(os.path.join(LIB, "agents"))]
    for p in agents:
        text, stem = read(p), os.path.basename(p)[:-3]
        fm = frontmatter(text)

        def bad(msg):
            errors.append("agent %s: %s" % (stem, msg))
        if not fm:
            bad("no front matter")
            continue
        if fm.get("name") != stem:
            bad("name does not match the file name")
        if stem in names:
            bad("duplicate name")
        names[stem] = fm
        if set(fm) - AGENT_KEYS:
            bad("unsupported fields %s" % sorted(set(fm) - AGENT_KEYS))
        d = fm.get("description", "")
        if not 80 <= len(d) <= 330:
            bad("description is %d characters, want 80 to 330" % len(d))
        if "Use " not in d or "e.g. \"" not in d:
            bad("description needs a 'Use when/for' condition and an example request")
        if fm.get("model") not in ("opus", "sonnet", "haiku", "inherit") or fm.get("effort") not in ("low", "medium", "high", "xhigh", "max"):
            bad("bad model or effort")
        for s in SECTIONS:
            m = re.search(r"\*\*%s:\*\* (.+)" % re.escape(s), text)
            if not m or len(m.group(1).split()) < 8:
                bad("section '%s' missing or too thin" % s)
        m = re.search(r"\*\*Expert moves:\*\*\n((?:- .+\n)+)", text)
        if not m or m.group(1).count("\n") < 5:
            bad("needs at least five expert moves")
        proto = re.findall(r"^@@(\w+)@@$", text, re.M)
        if len(proto) != 1 or not os.path.exists(os.path.join(LIB, "protocols", proto[0] + ".md")):
            bad("needs exactly one known protocol line")
        elif proto[0] != "builder" and "scope_guard.py\" " + proto[0] not in text:
            bad("%s agents need the scope_guard hook" % proto[0])
        elif proto[0] == "auditor" and re.search(r"Edit|Write", fm.get("tools", "")):
            bad("auditor has edit tools")
        if fm.get("memory") == "user":
            bad("user-scope memory would mix projects")
        if re.search(r"\bAgent\b|\bTask\b", fm.get("tools", "")):
            bad("specialists must not start agents")
        bodies[stem] = set(re.findall(r"\w+ \w+ \w+", re.sub(r"---\n.*?\n---\n", "", text, count=1, flags=re.S).lower()))
    items = sorted(bodies)
    for i, x in enumerate(items):
        for y in items[i + 1:]:
            j = len(bodies[x] & bodies[y]) / max(1, len(bodies[x] | bodies[y]))
            if j > 0.15:
                errors.append("agents %s and %s are %d%% alike" % (x, y, j * 100))
    skills = sorted(os.listdir(os.path.join(LIB, "skills")))
    for s in skills:
        p = os.path.join(LIB, "skills", s, "SKILL.md")
        fm = frontmatter(read(p)) if os.path.exists(p) else None
        if not fm or fm.get("name") != s or set(fm) - SKILL_KEYS or not 60 <= len(fm.get("description", "")) <= 400:
            errors.append("skill %s: bad or missing SKILL.md front matter" % s)
    # every agent, skill and script mentioned anywhere must exist
    texts = [(p, read(p)) for p in agents + [os.path.join(LIB, "skills", s, "SKILL.md") for s in skills]
             + [os.path.join(LIB, "rules", "ai-org.md")]]
    suffix = r"(?:architect|specialist|engineer|researcher|scientist|strategist|officer|director|editor|judge|artist|designer|scriptwriter|analyst|cto|cmo)"
    known = set(names) | set(skills)
    for p, t in texts:
        for w in set(re.findall(r"\b[a-z]+(?:-[a-z]+)*-%s\b" % suffix, t)):
            if w not in known:
                errors.append("%s mentions unknown agent %s" % (os.path.relpath(p, LIB), w))
        for w in set(re.findall(r"~/\.claude/skills/([\w-]+/scripts/[\w.]+\.py)", t)):
            if not os.path.exists(os.path.join(LIB, "skills", w)):
                errors.append("%s mentions missing script %s" % (os.path.relpath(p, LIB), w))
    if not quiet:
        size = sum(len(f["description"]) + len(n) for n, f in names.items())
        print("%d agents, %d skills, agent descriptions about %d tokens" % (len(names), len(skills), size // 4))
    for e in errors:
        print("ERROR " + e)
    if not errors and not quiet:
        print("library is valid")
    return 1 if errors else 0


def doctor(a):
    problems, man = [], c.read_json(MANIFEST, {})
    if not man:
        return fail("not installed")
    for rel, digest in man["files"].items():
        p = os.path.join(c.CLAUDE, rel)
        if not os.path.exists(p):
            problems.append("missing: " + rel)
        elif sha(read(p)) != digest:
            print("note: edited since install: " + rel)
    try:
        if with_ours(load_settings()) != load_settings():
            problems.append("hooks in settings.json are missing or changed. Run install again")
    except ValueError as e:
        problems.append("settings.json is not valid: %s" % e)
    if not shutil.which("python3"):
        problems.append("python3 is not on PATH, so the hooks cannot run")
    glob = agent_names(os.path.join(c.CLAUDE, "agents"))
    for n, ps in glob.items():
        if len(ps) > 1:
            problems.append("agent %s is defined %d times globally: %s" % (n, len(ps), ", ".join(ps)))
    plugins = load_settings().get("enabledPlugins") or {}
    if any(k.startswith("expert-team@") and v for k, v in plugins.items()):
        problems.append("the earlier expert-team plugin is still enabled and overlaps. Run: claude plugin uninstall expert-team@expert-team")
    root = c.project_root(a.project)
    if root:
        for n, ps in agent_names(os.path.join(root, ".claude", "agents")).items():
            print("note: this project %s agent %s" % ("overrides the global" if n in glob else "adds its own", n))
        sk = os.path.join(root, ".claude", "skills")
        for s in sorted(os.listdir(sk)) if os.path.isdir(sk) else []:
            if os.path.exists(os.path.join(c.CLAUDE, "skills", s, "SKILL.md")):
                problems.append("project skill %s is hidden by the global one of the same name. Rename the project one" % s)
    print("version %s, %d agents, %d skills" % (man["version"], sum(k.startswith("agents/") for k in man["files"]),
                                                sum(k.endswith("/SKILL.md") for k in man["files"])))
    for p in problems:
        print("PROBLEM " + p)
    if not problems:
        print("healthy")
    return 1 if problems else 0


ROWS = [
    ("frontend-architect", "Interface", "`frontend-architect`, `ui-ux-design-specialist` when look or flow changes"),
    ("backend-architect", "APIs, data and server logic", "`backend-architect`"),
    ("application-security-architect", "Auth, permissions, payments, personal data", "`backend-architect`, `application-security-architect`"),
    ("ml-research-scientist", "Predictive models", "`ml-research-scientist`, `real-data-specialist` for datasets, `mlops-engineer` to serve them"),
    ("deep-learning-architect", "Neural networks and training", "`deep-learning-architect`, `ai-model-training-engineer`"),
    ("ai-architecture-researcher", "LLM features, retrieval, agents", "`ai-architecture-researcher`, `backend-architect`"),
    ("data-science-researcher", "Analysis and datasets", "`data-science-researcher`"),
    ("quantitative-research-scientist", "Strategies and portfolios", "`quantitative-research-scientist`, `financial-risk-specialist`"),
    ("quantum-quantitative-finance-researcher", "Quantum work", "`quantum-quantitative-finance-researcher`, `mathematical-modelling-researcher`"),
    ("pqc-research-specialist", "Post-quantum cryptography", "`pqc-research-specialist`, `application-security-architect`"),
    ("devops-infrastructure-engineer", "Pipelines and hosting", "`devops-infrastructure-engineer`, `cloud-security-specialist` for access"),
]


def init(a):
    root = c.project_root(a.project) or os.path.realpath(a.project)
    if root == c.HOME:
        return fail("this is your home folder, not a project")
    info = detect(root)
    tdir = os.path.join(HERE, "templates")
    has = set(info["specialists"]) | ({"application-security-architect"} if "backend-architect" in info["specialists"] else set())
    rows = ["| %s | %s |" % (w, s) for k, w, s in ROWS if k in has] or ["| TODO: main folder | `fullstack-principal-engineer` |"]
    rows += ["| Tests and releases | `software-quality-engineer` |", "| Security review | `cybersecurity-researcher` |",
             "| Architecture and whole-app review | `startup-cto` |"]
    vals = {"name": os.path.basename(root), "date": time.strftime("%Y-%m-%d"), "rows": "\n".join(rows),
            "stack": ", ".join(info["stack"]) or "TODO: nothing detected",
            "manifests": ", ".join("`%s`" % m for m in info["manifests"]) or "no manifest found",
            "commands": "; ".join("%s `%s`" % (k, "`, `".join(v)) for k, v in info["commands"].items()) or "TODO"}

    def fill(name):
        text = read(os.path.join(tdir, name))
        for k, v in vals.items():
            text = text.replace("{{%s}}" % k, v)
        return text
    vals["routing"] = fill("routing.md").strip()
    made, kept = [], []

    def put(rel, text):
        p = os.path.join(root, rel)
        if os.path.exists(p):
            kept.append(rel)
        else:
            write(p, text)
            made.append(rel)
    if any(os.path.exists(os.path.join(root, f)) for f in ("CLAUDE.md", "AGENTS.md", os.path.join(".claude", "CLAUDE.md"))):
        kept.append("your existing CLAUDE.md or AGENTS.md")
        put(".claude/rules/project-routing.md", vals["routing"] + "\n")
    else:
        put("CLAUDE.md", fill("CLAUDE.md"))
    for d in DOCS:
        put(d, fill(d))
    for d in ("agents", "skills", "rules", "hooks"):
        folder = os.path.join(root, ".claude", d)
        if not os.path.isdir(folder):
            write(os.path.join(folder, ".gitkeep"), "")
            made.append(".claude/%s/" % d)
    print("Project: %s\nStack: %s" % (root, vals["stack"]))
    print("Created: " + (", ".join(made) or "nothing"))
    if kept:
        print("Left as they were: " + ", ".join(kept))
    print("Next: replace each TODO with facts from the code (the project-setup skill does this).")
    return 0


def show_detect(a):
    print(json.dumps(detect(c.project_root(a.project) or os.path.realpath(a.project)), indent=2))
    return 0


def override(a):
    found = agent_names(os.path.join(c.CLAUDE, "agents")).get(a.agent)
    root = c.project_root(a.project)
    if not found or not root:
        return fail("no global agent called %s" % a.agent if not found else "not inside a project")
    dst = os.path.join(root, ".claude", "agents", a.agent + ".md")
    if os.path.exists(dst):
        return fail("%s already exists" % dst)
    version = c.read_json(MANIFEST, {}).get("version", "?")
    write(dst, read(found[0]).rstrip() + "\n\n<!-- Project override of the global agent, copied from ai-org %s. "
                                         "It replaces the global one completely in this project. -->\n" % version)
    print("Wrote %s\nEdit it there. For a small change, prefer a line in this project's CLAUDE.md, because a copy stops receiving global updates." % dst)
    return 0


def share(a):
    p = os.path.realpath(os.path.expanduser(a.folder))
    if not os.path.isdir(p) or c.inside(c.HOME, p):
        return fail("%s is not a folder that can be shared" % p)
    cfg = c.read_json(c.CONFIG, {})
    cfg["shared"] = sorted(set(cfg.get("shared", [])) | {p})
    c.write_json(c.CONFIG, cfg)
    print("Every project may now read %s. To undo: org.py unshare %s" % (p, p))
    return 0


def unshare(a):
    p = os.path.realpath(os.path.expanduser(a.folder))
    cfg = c.read_json(c.CONFIG, {})
    if p not in cfg.get("shared", []):
        return fail("%s is not shared" % p)
    cfg["shared"] = [x for x in cfg["shared"] if x != p]
    c.write_json(c.CONFIG, cfg)
    print("Closed %s to other projects" % p)
    return 0


def envkeys(a):
    for line in read(a.file).splitlines():
        m = re.match(r"\s*(?:export\s+)?([A-Za-z_]\w*)\s*=\s*(.*)", line)
        if m:
            print("%s (%s)" % (m.group(1), "set" if m.group(2).strip().strip("'\"") else "empty"))
    return 0


def fail(msg):
    print("ERROR " + msg)
    return 2


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    q = s.add_parser("install")
    q.add_argument("--dry-run", action="store_true")
    q.add_argument("--force", action="store_true")
    q.set_defaults(fn=install)
    s.add_parser("uninstall").set_defaults(fn=uninstall)
    s.add_parser("validate").set_defaults(fn=validate)
    for name, fn in (("doctor", doctor), ("init", init), ("detect", show_detect)):
        q = s.add_parser(name)
        q.add_argument("project", nargs="?", default=".")
        q.set_defaults(fn=fn)
    q = s.add_parser("override")
    q.add_argument("agent")
    q.add_argument("project", nargs="?", default=".")
    q.set_defaults(fn=override)
    for name, fn in (("share", share), ("unshare", unshare)):
        q = s.add_parser(name)
        q.add_argument("folder")
        q.set_defaults(fn=fn)
    q = s.add_parser("envkeys")
    q.add_argument("file")
    q.set_defaults(fn=envkeys)
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
