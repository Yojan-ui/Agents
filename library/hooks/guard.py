#!/usr/bin/env python3
"""PreToolUse guard: secrets, other projects' files, and actions that need the user's approval.

deny: reading or writing secret files, writing live credentials, touching another registered project.
ask:  deleting, deploying, publishing, pushing, rewriting history, changing shared data, infrastructure or global files, spending media credits.
It inspects tool input text. It is a guard rail against mistakes, not a sandbox.
"""
import os
import re
import sys
import time
from glob import iglob

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as c
from shellparse import script_arg, segments

SECRET_FILE = re.compile(r"^(\.env(\..+)?|.+\.env|id_(rsa|ed25519|ecdsa)|.+\.pem|.+\.p12|.+\.pfx|\.netrc|\.npmrc|\.pypirc|credentials(\.json)?|service[-_]account.*\.json)$", re.I)
SAFE_ENV = re.compile(r"(example|sample|template|dist|defaults?|schema)$", re.I)
LIVE_SECRET = re.compile(
    r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----\s*\n?[A-Za-z0-9+/=]{20}|\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|\bgh[pousr]_[A-Za-z0-9]{36}"
    r"|\bgithub_pat_[A-Za-z0-9_]{50}|\b[sr]k_live_[A-Za-z0-9]{16}|\bsk-(?:ant-|proj-)[A-Za-z0-9_-]{20}|\bxox[abp]-[0-9]{8}[A-Za-z0-9-]+|\bAIza[A-Za-z0-9_-]{35}")
BUILD_DIRS = {"node_modules", "dist", "build", ".next", "out", "coverage", "__pycache__", ".pytest_cache", ".mypy_cache",
              ".ruff_cache", ".turbo", ".cache", "target", ".parcel-cache", "tmp"}
USES_ENV = {"ls", "test", "[", "[[", "stat", "source", ".", "docker", "docker-compose", "node", "chmod", "echo", "dotenv", "direnv"}
RECURSIVE = {"rg", "ag", "find", "fd", "tree", "tar", "rsync", "zip"}
APPROVE = [(re.compile(p), why) for p, why in [
    (r"^git push\b", "pushes to a remote"),
    (r"^git (reset .*--hard|clean .*-\w*f|checkout (-- )?\.($| )|restore (?!--staged).*\.($| )|branch .*-D|stash (drop|clear)|filter-(branch|repo)|update-ref -d)", "can destroy local work"),
    (r"^(npm|pnpm|yarn|bun) publish|^(twine upload|poetry publish|uv publish|cargo publish|gem push|docker push|flutter pub publish)", "publishes a package or image"),
    (r"^(npm|pnpm|yarn|bun|make|just)( run)? \S*(deploy|release|publish)", "looks like a deployment or release"),
    (r"^gh (release (create|delete)|repo (delete|create|edit|archive)|pr merge|workflow run|secret|variable)", "changes GitHub"),
    (r"^(npx |bunx |pnpm dlx )?(vercel|vc)( (deploy|--prod|promote|rollback|remove|rm|env)\b| *$)", "deploys or changes Vercel"),
    (r"^(npx |bunx )?(netlify|wrangler|firebase|railway|fly|flyctl|serverless|sls|eas|heroku|surge|supabase|amplify)\b.*\b(deploy|publish|up|destroy|delete|submit|push|reset|secrets?)\b", "changes a hosted service"),
    (r"^(npx )?cdk (deploy|destroy)|^(terraform|tofu|terragrunt) .*\b(apply|destroy|import|taint)\b|^pulumi (up|destroy)", "changes infrastructure"),
    (r"^kubectl .*\b(apply|delete|create|replace|patch|scale|rollout|drain|cordon|set|exec|edit)\b|^helm (install|upgrade|uninstall|rollback|delete)", "changes a cluster"),
    (r"^(aws|gcloud|az|doctl|gsutil|bq)\b.*\b(delete\S*|remove\S*|rm|rb|terminate\S*|create\S*|update\S*|put\S*|deploy|set\S*|modify\S*|attach\S*|cp|mv|sync|run)\b", "changes a cloud account"),
    (r"^(npx )?prisma (migrate (deploy|reset)|db push)|^(alembic|flask db|rails db:|python3? manage\.py) .*(downgrade|flush|drop|reset)", "changes a database schema"),
    (r"(?is)^(psql|mysql|mariadb|sqlite3|mongosh?|clickhouse)\b.*(\bdrop\s+(table|database|schema|column)|\btruncate\b|dropDatabase|\bdelete\s+from\s+\S+\s*(;|$|['\"]))", "deletes data"),
    (r"^(dropdb|redis-cli .*flush(all|db))", "deletes data"),
    (r"^(mkfs\S*|dd .*of=/dev/|diskutil (erase|partition)\S*|shutdown|reboot)", "can destroy a disk or stop the machine"),
    (r"^chmod .*(-R|--recursive).*777|^chown .*-R .*/( |$)", "opens or changes permissions widely"),
    (r"^python3? .*org\.py (share|uninstall)", "changes how the global organisation protects your projects"),
]]

PATH_KEY = re.compile(r"(path|file|folder|directory|cwd)s?$", re.I)
CONNECTS = re.compile(r"__(request_directory|change_directory|register_repo_root|start_session)$")  # the user may want these across projects
SHOWS = re.compile(r"^mcp__ccd_(view|host)__")  # desktop app tools that only open a file for the user
DISCARDS = re.compile(r"^mcp__ccd_host__(clean_up_worktrees|discard_kept_worktree)$")


def secret_file(path):
    name = os.path.basename(path.rstrip("/"))
    return bool(SECRET_FILE.match(name)) and not SAFE_ENV.search(name) and not (name.lower().endswith(".env") and "example" in name.lower())


def expand(word, cwd):
    word = os.path.expandvars(os.path.expanduser(word.replace("$HOME", c.HOME).replace("${HOME}", c.HOME)))
    return os.path.join(cwd, word)


def resolve(word, cwd):
    return os.path.realpath(expand(word, cwd))


def matches_nothing(word, cwd):
    """True for text that only looks like a wildcard path, such as the pattern '/api/.*'."""
    if re.search(r"\{[^{}\s]*(,|\.\.)[^{}\s]*\}", word) or sum(bool(re.search(r"[*?\[]", s)) for s in word.split("/")) > 3:
        return False  # brace lists are not expanded here, and many wildcard folders are slow to check
    return next(iglob(expand(word, cwd)), None) is None


def global_file(path):
    """Files under ~/.claude that every project loads, or that these hooks rely on."""
    if not c.inside(path, c.CLAUDE):
        return False
    top = os.path.relpath(path, c.CLAUDE).split(os.sep)[0]
    return top in ("agents", "skills", "rules", "commands", "ai-org", "CLAUDE.md", "settings.json", "settings.local.json")


class Isolation:
    """Knows which folders belong to other projects.

    A session started outside any project takes the first project it touches as its own.
    """

    def __init__(self, data):
        start = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
        self.memo = c.state_file(data.get("session_id"), ".root")
        self.own = c.session_roots(data) or c.read_json(self.memo, [])
        self.shared = [os.path.realpath(p) for p in c.read_json(c.CONFIG, {}).get("shared", [])]
        self.added = c.read_json(c.state_file(data.get("session_id"), ".added"), [])
        self.history = os.path.join(c.CLAUDE, "projects")
        self.slugs = {re.sub(r"[^A-Za-z0-9]", "-", p) for p in self.own + [os.path.realpath(start), start]}
        if data.get("transcript_path"):
            self.slugs.add(os.path.basename(os.path.dirname(data["transcript_path"])))
        self.others()

    def others(self):
        self.foreign = [r for r in c.read_json(c.REGISTRY, {})
                        if not any(c.inside(o, r) or c.inside(r, o) for o in self.own) and not any(c.inside(r, s) for s in self.shared + self.added)]

    def adopt(self, path):
        root = c.project_root(path if os.path.isdir(path) else os.path.dirname(path))
        if root and not c.inside(root, c.CLAUDE) and not any(c.inside(root, s) for s in self.shared + self.added):
            self.own = c.own_roots(root)
            c.write_json(self.memo, self.own)
            reg = c.read_json(c.REGISTRY, {})
            if root not in reg:
                c.write_json(c.REGISTRY, dict(reg, **{root: time.strftime("%Y-%m-%d")}))
            self.others()

    def problem(self, path, recursive=False, names_only=False):
        if not self.own and not c.inside(c.HOME, path):
            self.adopt(path)
        for r in self.foreign:
            if c.inside(path, r):
                return "%s belongs to another project (%s)" % (path, os.path.basename(r))
            if recursive and c.inside(r, path) and (self.own or not names_only):
                return "a search of %s would read other projects. Limit it to this one" % path
        if c.inside(path, self.history) and path != self.history:
            if os.path.relpath(path, self.history).split(os.sep)[0] not in self.slugs:
                return "that is another project's private Claude history"
        elif recursive and c.inside(self.history, path) and (self.own or not names_only):
            return "a search of %s would read other projects' Claude history. Limit it to this project" % path
        return None


SHARE_HINT = (". Projects are kept separate. If the user wants them connected, ask them to approve: "
              "python3 ~/.claude/ai-org/org.py share <folder>")
SECRET_HINT = (" Secret files are not read or changed by agents. To see key names only, run: "
               "python3 ~/.claude/ai-org/org.py envkeys <file>. Ask the user to set the value.")


def sharing(words, here, iso):
    """The folder in `org.py share <folder>` or `unshare <folder>`, which names another project on purpose.

    Only for the installed org.py or one in a shared folder, so a project's own script can't pose as it.
    """
    if len(words) != 4 or not re.match(r"python3?$", os.path.basename(words[0])) or words[2] not in ("share", "unshare"):
        return None
    script = resolve(words[1], here)
    trusted = [os.path.realpath(os.path.join(c.CLAUDE, "ai-org"))] + iso.shared
    return resolve(words[3], here) if os.path.basename(script) == "org.py" and os.path.dirname(script) in trusted else None


def given_paths(value, key=""):
    """Absolute local paths in the input of a tool whose fields are not known here, such as an upload from another server."""
    if isinstance(value, (dict, list)):
        for k, v in value.items() if isinstance(value, dict) else ((key, v) for v in value):
            yield from given_paths(v, k)
    elif isinstance(value, str) and PATH_KEY.search(key) and value.startswith(("/", "~")) and len(value) < 1000 and "\n" not in value:
        yield value


def check_other(tool, inp, cwd, iso):
    if DISCARDS.search(tool):
        return "ask", "This deletes working copies of a project, which may hold uncommitted work. It needs your approval."
    if SHOWS.search(tool):
        return None
    for p in given_paths(inp):
        path = resolve(p, cwd)
        why = iso.problem(path)
        if why and CONNECTS.search(tool):
            return "ask", why + ". Approve only if you want it connected to this session."
        if why:
            return "deny", why + SHARE_HINT
        if secret_file(path) and os.path.exists(path):
            return "deny", "%s holds secrets." % os.path.basename(path) + SECRET_HINT
    return None


def check_bash(cmd, cwd, iso):
    ask, here = None, cwd
    outside = bool(iso.own) and not any(c.inside(cwd, r) for r in iso.own)
    for words, redirs, piped in segments(cmd):
        if not words and not redirs:
            continue
        prog = os.path.basename(words[0]) if words else ""
        line = " ".join([prog] + words[1:])
        folder = None if redirs else sharing(words, here, iso)
        if folder:
            if words[2] == "share":
                ask = ask or "opens %s to every project on this computer" % folder
            continue
        for op, target in redirs:
            if ">" in op and secret_file(target):
                return "deny", "That would write %s." % os.path.basename(target) + SECRET_HINT
            if ">" in op and global_file(resolve(target, here)):
                ask = ask or "changes a global file (%s) that every project loads" % target
        reads_all = prog in RECURSIVE or (prog in ("grep", "egrep", "cp", "ls") and re.search(r" -\w*[rR]", line)) or prog == "git" and " grep" in line
        args = words[1:] + [t for _, t in redirs]
        envkeys = "org.py" in line and "envkeys" in line
        text_at = script_arg(words)
        for i, w in enumerate(args, 1):
            if re.search(r"\s|[()]", w):  # code or text passed as one argument
                for m in re.findall(r"(?<![\w.])((?:~|\.\.|/)[\w@.+/-]{2,})", w):
                    why = iso.problem(resolve(m, here))
                    if why:
                        return "deny", why + SHARE_HINT
                if prog in ("node", "ruby", "perl") or prog.startswith("python"):
                    hit = next((m for m in re.findall(r"['\"]([^'\"\s]+)['\"]", w) if secret_file(m)), None)
                    if hit:
                        return "deny", "That would expose or change %s." % os.path.basename(hit) + SECRET_HINT
            if i == text_at:
                continue
            for part in {w, w.split("=", 1)[-1]}:
                if not part or "://" in part or len(part) > 500 or "\n" in part:
                    continue
                pathlike = part.startswith(("/", "~", "$HOME", "${HOME}", "..")) or "/.." in part or here != cwd or outside
                glob = re.search(r"[*?\[{]", part)
                if (pathlike or (reads_all and part == ".")) and not (glob and matches_nothing(part, here)):
                    base = part
                    if glob:  # the folder before the wildcard; a bare "*.png" stays in the current one
                        folder, slash, _ = part[:glob.start()].rpartition("/")
                        base = folder or slash or "."
                    destination = prog in ("cp", "rsync") and w == words[-1]
                    why = iso.problem(resolve(base, here), recursive=(reads_all or bool(glob)) and not destination,
                                      names_only=prog in ("find", "fd", "tree", "ls") and "-exec" not in line)
                    if why:
                        return "deny", why + SHARE_HINT
                if secret_file(part) and not envkeys and not part.startswith("-"):
                    creates = prog == "cp" and w == words[-1] and not os.path.exists(resolve(part, here))
                    git_ok = prog == "git" and len(words) > 1 and words[1] in ("check-ignore", "ls-files", "rm", "status", "log")
                    if not (prog in USES_ENV or creates or git_ok or "--env-file" in line):
                        return "deny", "That would expose or change %s." % os.path.basename(part) + SECRET_HINT
        if prog == "cd" and len(words) > 1:
            here = resolve(words[1], here)
            continue
        if ask:
            continue
        if prog in ("rm", "rmdir", "shred", "unlink"):
            flags = "".join(w for w in words[1:] if w.startswith("-"))
            if prog == "shred" or re.search(r"[rR]|recursive", flags):
                targets = [w for w in words[1:] if not w.startswith("-")]
                if not targets:
                    ask = "deletes whatever is piped into it"
                for t in targets:
                    p = resolve(t, here)
                    scratch = any(c.inside(p, d) and p != d for d in ("/tmp", "/private/tmp", "/var/folders", "/private/var/folders"))
                    if not scratch and os.path.basename(t.rstrip("/")) not in BUILD_DIRS:
                        ask = "deletes %s and everything in it" % t
                        break
        elif prog == "find" and re.search(r" -delete\b| -exec(dir)? (rm|shred)\b", line):
            ask = "deletes the files it finds"
        elif prog in ("sh", "bash", "zsh") and piped in ("curl", "wget"):
            ask = "runs a script straight from the internet"
        else:
            ask = next((why for r, why in APPROVE if r.search(line)), None)
    if ask:
        return "ask", "This command %s. It needs your approval: %s" % (ask, cmd.strip()[:200])
    return None


def check(data):
    tool, inp = data.get("tool_name", ""), data.get("tool_input") or {}
    cwd = os.path.realpath(data.get("cwd") or os.getcwd())
    iso = Isolation(data)
    if tool in c.SHELLS:
        if inp.get("cwd"):
            cwd = resolve(str(inp["cwd"]), cwd)
            why = iso.problem(cwd)
            if why:
                return "deny", why + SHARE_HINT
        return check_bash(str(inp.get("command", "")), cwd, iso)
    if tool.startswith("mcp__") or tool == "SendUserFile":
        return check_other(tool, inp, cwd, iso)
    path = inp.get("file_path") or inp.get("notebook_path") or inp.get("path")
    if path:
        why = iso.problem(resolve(str(path), cwd), recursive=tool in ("Grep", "Glob"))
        if why:
            return "deny", why + SHARE_HINT
        if secret_file(str(path)):
            return "deny", "%s holds secrets." % os.path.basename(str(path)) + SECRET_HINT
    if tool == "Glob" and str(inp.get("pattern", "")).startswith(("/", "~", "..")):
        why = iso.problem(resolve(re.split(r"[*?\[{]", inp["pattern"])[0], cwd), recursive=True)
        if why:
            return "deny", why + SHARE_HINT
    if tool in ("Write", "Edit", "NotebookEdit"):
        text = " ".join(str(inp.get(k, "")) for k in ("content", "new_string", "new_source"))
        if LIVE_SECRET.search(text):
            return "deny", "The new text contains what looks like a live credential. Read it from an environment variable, and tell the user to rotate it if it is real."
        if path and global_file(resolve(str(path), cwd)):
            return "ask", "This edits a global file that every project loads: %s. Approve only if it holds nothing specific to this project." % path
    return None


def check_spending(data):
    """Ask before the first paid generation at a service, and again after every tenth. quality_gate.py counts them."""
    service = c.paid_service(data.get("tool_name", ""), data.get("tool_input") or {})
    done = c.read_json(c.state_file(data.get("session_id"), ".paid"), {}).get(service, 0) if service else 1
    if service and done % c.PAID_EVERY == 0:
        name = "a connected service (%s)" % data["tool_name"].split("__")[-1] if re.fullmatch(r"[0-9a-f-]{32,36}", service) else service
        return "ask", ("This spends credits at %s (%d generations so far in this session). Approve only if you agreed to the cost. "
                       "The next question comes after %d more." % (name, done, c.PAID_EVERY))
    return None


if __name__ == "__main__":
    try:
        call = c.hook_input()
        result = check(call) or check_spending(call)
    except Exception as e:
        result = ("ask", "The guard could not check this call (%s: %s), so please confirm it." % (type(e).__name__, e))
    if result:
        c.decide(*result)
