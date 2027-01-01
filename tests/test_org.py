"""Installer, hooks and project setup, each run in a throwaway home folder. Run: python3 -m unittest discover -s tests"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
KEY = "sk_" + "live_" + "a1B2c3D4e5F6g7H8i9"


class Base(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(dir="/var/tmp")  # /tmp counts as scratch space, so rm there needs no approval
        self.addCleanup(t.cleanup)
        self.home = os.path.realpath(t.name)
        self.claude = os.path.join(self.home, ".claude")
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")}
        self.env.update(HOME=self.home, PYTHONDONTWRITEBYTECODE="1")

    def put(self, rel, text=""):
        p = os.path.join(self.home, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(text)
        return p

    def get(self, rel):
        with open(os.path.join(self.home, rel)) as f:
            return f.read()

    def org(self, *args, installed=False, cwd=None):
        script = os.path.join(self.claude, "ai-org", "org.py") if installed else os.path.join(ROOT, "org.py")
        r = subprocess.run([sys.executable, script, *args], env=self.env, cwd=cwd or self.home, capture_output=True, text=True)
        self.assertEqual(r.stderr, "")
        return r.returncode, r.stdout

    def repo(self, name, files=None):
        root = os.path.join(self.home, "work", name)
        os.makedirs(os.path.join(root, ".git"))
        for k, v in (files or {}).items():
            self.put("work/%s/%s" % (name, k), v)
        return root

    def hook(self, script, data, project, *args):
        path = os.path.join(self.claude, "ai-org", "hooks", script)
        env = dict(self.env, CLAUDE_PROJECT_DIR=project)
        r = subprocess.run([sys.executable, path, *args], input=json.dumps(dict({"cwd": project, "session_id": "s1"}, **data)),
                           env=env, capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        return json.loads(r.stdout) if r.stdout.strip() else {}

    def verdict(self, tool, inp, project, script="guard.py", *args):
        out = self.hook(script, {"tool_name": tool, "tool_input": inp, "hook_event_name": "PreToolUse"}, project, *args)
        return out.get("hookSpecificOutput", {}).get("permissionDecision", "pass")


class Install(Base):
    def test_library_is_valid(self):
        code, out = self.org("validate")
        self.assertEqual(code, 0, out)
        self.assertIn("49 agents, 20 skills", out)

    def test_existing_setup_survives(self):
        mine = {"model": "opus", "permissions": {"deny": ["Read(x)"]}, "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "say done"}]}]}}
        self.put(".claude/settings.json", json.dumps(mine))
        self.put(".claude/CLAUDE.md", "my rules")
        self.put(".claude/agents/mine.md", "---\nname: mine\ndescription: x\n---\nhi\n")
        self.put(".claude/agents/other-file.md", "---\nname: startup-cto\ndescription: my own cto\n---\nhi\n")
        self.put(".claude/skills/ml-research/SKILL.md", "my skill")
        code, out = self.org("install")
        self.assertEqual(code, 0, out)
        self.assertIn("agent startup-cto", out)
        self.assertIn("skill ml-research", out)
        self.assertFalse(os.path.exists(self.claude + "/agents/leadership/startup-cto.md"))
        self.assertEqual((self.get(".claude/CLAUDE.md"), self.get(".claude/skills/ml-research/SKILL.md")), ("my rules", "my skill"))
        s = json.loads(self.get(".claude/settings.json"))
        self.assertEqual((s["model"], s["permissions"]), (mine["model"], mine["permissions"]))
        self.assertEqual(s["hooks"]["Stop"][0], mine["hooks"]["Stop"][0])
        self.assertEqual(len(s["hooks"]["Stop"]), 2)
        self.assertEqual(self.org("doctor", installed=True)[0], 0)
        self.org("install")
        self.assertEqual(json.loads(self.get(".claude/settings.json")), s, "a second install must change nothing")
        self.assertEqual(self.org("uninstall", installed=True)[0], 0)
        self.assertEqual(json.loads(self.get(".claude/settings.json")), mine)
        self.assertEqual(sorted(os.listdir(self.claude + "/agents")), ["mine.md", "other-file.md"])
        self.assertEqual(os.listdir(self.claude + "/skills"), ["ml-research"])

    def test_dry_run_and_broken_settings_change_nothing(self):
        self.org("install", "--dry-run")
        self.assertFalse(os.path.exists(self.claude))
        self.put(".claude/settings.json", "{broken")
        code, out = self.org("install")
        self.assertEqual((code, os.listdir(self.claude)), (2, ["settings.json"]), out)

    def test_local_edits_kept_until_forced(self):
        self.org("install")
        rel = ".claude/agents/leadership/startup-cto.md"
        original = self.get(rel)
        self.assertNotIn("@@", original)
        self.assertIn("## Working protocol", original)
        self.put(rel, original + "my edit")
        self.assertIn("startup-cto.md", self.org("install")[1])
        self.assertTrue(self.get(rel).endswith("my edit"))
        self.org("install", "--force")
        self.assertEqual(self.get(rel), original)
        backups = [f for _, _, fs in os.walk(self.claude + "/ai-org/backups") for f in fs]
        self.assertIn("startup-cto.md", backups)

    def test_duplicates_reported(self):
        self.org("install")
        root = self.repo("app", {".claude/agents/backend-architect.md": "---\nname: backend-architect\ndescription: d\n---\n",
                                 ".claude/skills/ml-research/SKILL.md": "x"})
        code, out = self.org("doctor", root, installed=True)
        self.assertIn("overrides the global agent backend-architect", out)
        self.assertIn("project skill ml-research is hidden", out)
        self.put(".claude/agents/copy.md", "---\nname: startup-cmo\ndescription: d\n---\n")
        self.assertIn("startup-cmo is defined 2 times", self.org("doctor", installed=True)[1])


class Project(Base):
    def setUp(self):
        super().setUp()
        self.org("install")

    def test_init_new_and_existing(self):
        pkg = json.dumps({"dependencies": {"next": "15", "react": "19", "@prisma/client": "6"}, "devDependencies": {"typescript": "5"},
                          "scripts": {"test": "vitest", "lint": "eslint ."}})
        root = self.repo("shop", {"package.json": pkg, "pnpm-lock.yaml": "", "api/pyproject.toml": '[project]\ndependencies=["fastapi>=0.1","torch"]\n[tool.ruff]\n'})
        code, out = self.org("init", root, installed=True)
        self.assertEqual(code, 0, out)
        text = self.get("work/shop/CLAUDE.md")
        for want in ("Next.js", "FastAPI", "PyTorch", "pnpm run test", "cd api && ruff check .", "`application-security-architect`"):
            self.assertIn(want, text)
        self.assertNotIn("{{", text + self.get("work/shop/TECH_STACK.md"))
        self.assertTrue(os.path.isdir(root + "/.claude/agents"))
        self.put("work/shop/ARCHITECTURE.md", "mine")
        self.org("init", root, installed=True)
        self.assertEqual(self.get("work/shop/ARCHITECTURE.md"), "mine")
        old = self.repo("old", {"CLAUDE.md": "keep me", "go.mod": "module x"})
        self.org("init", old, installed=True)
        self.assertEqual(self.get("work/old/CLAUDE.md"), "keep me")
        self.assertIn("backend-architect", self.get("work/old/.claude/rules/project-routing.md"))

    def test_python_without_a_manifest(self):
        def found(name, files):
            return json.loads(self.org("detect", self.repo(name, files), installed=True)[1])
        web = found("web", {"app.py": "from http.server import HTTPServer\n", "test_app.py": "import unittest\n", "web/login.html": "<p>"})
        self.assertEqual((web["stack"], web["commands"]["test"]), (["HTML", "Python"], ["python3 -m unittest"]))
        self.assertIn("backend-architect", web["specialists"])
        quant = found("quant", {"src/run.py": "import cvxpy as cp\nfrom sklearn import svm\n", "tests/test_run.py": "import pytest\n"})
        self.assertEqual(quant["commands"]["test"], ["python3 -m pytest"])
        self.assertTrue({"Python", "CVXPY", "scikit-learn"} <= set(quant["stack"]))
        self.assertEqual(found("notes", {"a.md": "import torch"})["stack"], [])

    def test_session_summary(self):
        root = self.repo("shop", {"package.json": '{"dependencies":{"react":"19"}}', ".claude/agents/x-agent.md": "x"})
        out = self.hook("session_context.py", {"hook_event_name": "SessionStart"}, root)["hookSpecificOutput"]["additionalContext"]
        for want in ("shop", "React", "frontend-architect", "x-agent", "project-setup"):
            self.assertIn(want, out)
        self.assertEqual(self.hook("session_context.py", {}, self.home), {})

    def test_override(self):
        root = self.repo("shop")
        self.assertEqual(self.org("override", "startup-cto", root, installed=True)[0], 0)
        self.assertIn("name: startup-cto", self.get("work/shop/.claude/agents/startup-cto.md"))
        self.assertEqual(self.org("override", "startup-cto", root, installed=True)[0], 2)


class Guard(Base):
    def setUp(self):
        super().setUp()
        self.org("install")
        self.a = self.repo("alpha", {"src/x.py": "", ".env": "KEY=v"})
        self.b = self.repo("beta", {"plan.md": "secret plan"})
        for r in (self.a, self.b):
            self.hook("session_context.py", {}, r)

    def bash(self, cmd):
        return self.verdict("Bash", {"command": cmd}, self.a)

    def test_other_projects_are_closed(self):
        self.assertEqual(self.verdict("Read", {"file_path": self.b + "/plan.md"}, self.a), "deny")
        self.assertEqual(self.verdict("Read", {"file_path": self.a + "/src/x.py"}, self.a), "pass")
        self.assertEqual(self.verdict("Read", {"file_path": self.b + "/plan.md"}, self.b), "pass")
        self.assertEqual(self.verdict("Grep", {"pattern": "x", "path": self.home + "/work"}, self.a), "deny")
        self.assertEqual(self.verdict("Glob", {"pattern": "../**/*.md"}, self.a), "deny")
        self.assertEqual(self.verdict("Read", {"file_path": self.claude + "/projects/-work-beta/memory/MEMORY.md"}, self.a), "deny")
        own = self.a.replace("/", "-").replace("_", "-").replace(".", "-")
        self.assertEqual(self.verdict("Read", {"file_path": self.claude + "/projects/" + own + "/memory/MEMORY.md"}, self.a), "pass")
        for cmd in ("cat ../beta/plan.md", "cd ../beta && cat plan.md", "cat ~/work/beta/plan.md", "cat $HOME/work/*/plan.md",
                    "grep -r plan ..", "rg plan ~/work", "find ~ -name '*.md'", "bash -c 'cat ../beta/plan.md'", "echo $(cat ../beta/plan.md)",
                    "cp -r ../beta /tmp/z", "git -C ../beta log", "cat < ../beta/plan.md", "python3 -c \"print(open('../beta/plan.md').read())\"",
                    "python3 - <<'EOF'\nprint(open('../beta/plan.md').read())\nEOF"):
            self.assertEqual(self.bash(cmd), "deny", cmd)
        for cmd in ("ls ..", "cat src/x.py", "grep -rn foo src", "rg foo .", "find . -name '*.py'", "python3 -m pytest", "cp -r src ~/work",
                    "cd src && ls *.py", "cd /tmp && rm -f shot-*.png", "cd /tmp && grep -r foo chrome-*", "cd src && cp -r * /tmp/out",
                    "sed -n '/login.*/,/end/p' src/x.py", "command -v node",
                    "cd /tmp && sed -i '' -e 's/a{2}.*\"x\"/b/' t.js", "cd /tmp && sed 's/x=\".*\"/y/;s/.*{//' t.js", "rg '/{[a-z]*}/' src", "awk '/a.*b/' src/x.py", "grep -rE '/api/.*' src"):
            self.assertEqual(self.bash(cmd), "pass", cmd)
        for cmd in ("grep -r plan /*", "cd / && grep -r plan *", "cd ~/work && cat */plan.md", "cd ~/work && grep -r plan b*",
                    "cat ../{beta,x}/plan.md", "cat ../b*/pl?n.md", "sed -n 1p ../bet[a]/plan.md",
                    "sed p ../beta/plan.md", "sed -f ../beta/plan.md src/x.py", "sed --expression=p ../beta/plan.md", "rg --files ../beta",
                    "grep -f ../beta/plan.md src/x.py", "awk -F , 1 ../beta/plan.md", "grep -e x ../beta/plan.md", "rg --regexp=x ../beta"):
            self.assertEqual(self.bash(cmd), "deny", cmd)

    def test_session_outside_a_project_keeps_the_first_one_it_opens(self):
        def read(path):
            return self.verdict("Read", {"file_path": path}, self.home)
        self.assertEqual(self.verdict("Bash", {"command": "find ~/work -maxdepth 1"}, self.home), "pass")
        self.assertEqual(self.verdict("Bash", {"command": "grep -r plan ~/work"}, self.home), "deny")
        self.assertEqual([read(self.b + "/plan.md"), read(self.a + "/src/x.py"), read(self.b + "/plan.md")], ["pass", "deny", "pass"])

    def worktree(self, path, main):
        """A git worktree as git lays it out: a .git file that points into the main checkout."""
        os.makedirs(path)
        self.put(os.path.join(path, ".git"), "gitdir: %s/.git/worktrees/%s\n" % (main, os.path.basename(path)))
        return path

    def test_desktop_app_worktree(self):
        """The desktop app keeps CLAUDE_PROJECT_DIR on the main checkout and names the worktree only in cwd."""
        for tree in (self.worktree(self.a + "/.claude/worktrees/calm-fox", self.a), self.worktree(self.home + "/trees/calm-fox", self.a)):
            self.put(tree + "/PROJECT_CONTEXT.md", "")
            self.hook("session_context.py", {}, tree)  # an earlier terminal session registered it as a project
            out = self.hook("session_context.py", {"cwd": tree, "hook_event_name": "SessionStart"}, self.a)
            text = out["hookSpecificOutput"]["additionalContext"]
            self.assertIn("Project: alpha (%s)" % tree, text)
            self.assertIn("worktree of %s" % self.a, text)
            self.assertIn("PROJECT_CONTEXT.md", text)

            def read(path):
                return self.hook("guard.py", {"cwd": tree, "tool_name": "Read", "tool_input": {"file_path": path}}, self.a)
            self.assertEqual([read(tree + "/x.py"), read(self.a + "/src/x.py")], [{}, {}])
            self.assertIn("beta", str(read(self.b + "/plan.md")))
        other = self.hook("guard.py", {"cwd": self.b, "tool_name": "Read", "tool_input": {"file_path": "plan.md"}}, self.a)
        self.assertIn("beta", str(other), "a folder of another project does not become this session's own")

    def test_folder_added_by_the_user_opens_for_that_session_only(self):
        def add(folder):
            self.hook("session_context.py", {"hook_event_name": "DirectoryAdded", "directory": folder, "source": "slash_command"}, self.a)

        def read(path, session="s1"):
            out = self.hook("guard.py", {"session_id": session, "tool_name": "Read", "tool_input": {"file_path": path}}, self.a)
            return out.get("hookSpecificOutput", {}).get("permissionDecision", "pass")
        add(self.home + "/work")
        self.assertEqual(read(self.b + "/plan.md"), "deny", "a folder of projects opens none of them")
        add(self.b)
        self.put("work/beta/.env", "KEY=v")
        self.assertEqual([read(self.b + "/plan.md"), read(self.b + "/.env"), read(self.b + "/plan.md", "s2")], ["pass", "deny", "deny"])
        self.put("work/beta/org.py", "")
        self.hook("session_context.py", {}, self.repo("gamma"))
        self.assertEqual(self.bash("python3 ../beta/org.py unshare ../gamma"), "deny", "an added folder's own script is not trusted")

    def test_other_tools_that_run_commands_or_take_files(self):
        """Monitor, and the tools that the desktop app and other servers add."""
        plan, env = self.b + "/plan.md", self.a + "/.env"
        term, files, folder = "mcp__terminal__run_in_terminal", "mcp__claude-artifacts__publish_files", "mcp__ccd_directory__request_directory"
        for want, tool, inp in (
                ("deny", "Monitor", {"command": "tail -f ../beta/plan.md"}), ("deny", term, {"command": "cat .env"}), ("deny", term, {"command": "ls", "cwd": self.b}),
                ("deny", term, {"command": "cat beta/plan.md", "cwd": self.home + "/work"}), ("ask", term, {"command": "git push"}),
                ("ask", "Monitor", {"command": "rm -rf src"}), ("pass", term, {"command": "npm test", "cwd": self.a, "tab_id": "1"}), ("pass", "Monitor", {"command": "tail -f x.log"}),
                ("deny", files, {"files": [{"as": "index.html", "path": self.a + "/src/x.py"}, {"as": "p", "path": plan}]}),
                ("deny", "mcp__Claude_Browser__file_upload", {"paths": [env]}), ("deny", "SendUserFile", {"files": [plan]}), ("deny", "mcp__fs__read", {"filePath": plan}),
                ("pass", files, {"files": [{"as": "index.html", "path": self.a + "/src/x.py"}]}), ("pass", "mcp__x__write", {"path": "/remote/.env"}),
                ("pass", "mcp__x__note", {"text": plan}), ("pass", "mcp__ccd_host__open_in_editor", {"path": env}),
                ("ask", folder, {"path": self.b}), ("pass", folder, {"path": self.a}), ("ask", "mcp__ccd_session__start_session", {"prompt": "x", "cwd": self.b}),
                ("ask", "mcp__ccd_host__clean_up_worktrees", {"older_than_days": 1})):
            self.assertEqual(self.verdict(tool, inp, self.a), want, (tool, inp))
        self.hook("session_context.py", {"hook_event_name": "PostToolUse", "tool_name": folder, "tool_input": {"path": self.b}}, self.a)
        self.assertEqual(self.verdict("Read", {"file_path": plan}, self.a), "pass", "the user approved the folder")

    def test_hooks_are_registered_for_those_tools(self):
        """A matcher of plain names and | is compared exactly. Any other matcher is a regular expression that may match anywhere."""
        hooks = json.loads(self.get(".claude/settings.json"))["hooks"]

        def runs(event, tool):
            return sorted(h["command"].split("/")[-1].strip('"') for g in hooks[event] for h in g["hooks"]
                          if (tool in g["matcher"].split("|") if re.fullmatch(r"[\w|]+", g["matcher"]) else re.search(g["matcher"], tool)))
        for tool in ("Bash", "Monitor", "Read", "SendUserFile", "mcp__terminal__run_in_terminal", "mcp__claude-artifacts__publish_files"):
            self.assertEqual(runs("PreToolUse", tool), ["guard.py"], tool)
        self.assertEqual(runs("PreToolUse", "WebSearch"), [])
        self.assertEqual(runs("PostToolUse", "mcp__terminal__run_in_terminal"), ["quality_gate.py"])
        self.assertEqual(runs("PostToolUse", "mcp__ccd_directory__request_directory"), ["quality_gate.py", "session_context.py"])
        self.assertEqual(runs("PostToolUse", "mcp__claude_ai_Higgsfield__generate_video"), ["quality_gate.py"], "nothing would count the generations")

    def test_sharing_opens_a_folder(self):
        tool = "python3 ~/.claude/ai-org/org.py "
        self.assertEqual([self.bash(tool + "share ../beta"), self.bash(tool + "unshare ../beta")], ["ask", "pass"])
        self.put("work/alpha/org.py", "")
        for cmd in ("python3 org.py share ../beta", "python3 org.py unshare ../beta", tool + "share ../beta && cat ../beta/plan.md",
                    tool + "unshare ../beta; cat ../beta/plan.md", tool + "share ../beta < ../beta/plan.md", tool + "envkeys ../beta/.env"):
            self.assertEqual(self.bash(cmd), "deny", cmd)
        self.org("share", self.b, installed=True)
        self.assertEqual(self.bash("cat ../beta/plan.md"), "pass")
        self.assertEqual(self.org("unshare", self.b, installed=True)[0], 0)
        self.assertEqual(self.bash("cat ../beta/plan.md"), "deny")
        self.assertEqual(self.org("unshare", self.b, installed=True)[0], 2)

    def test_secrets(self):
        for tool, inp in (("Read", {"file_path": self.a + "/.env"}), ("Edit", {"file_path": self.a + "/.env.local", "new_string": "x"}),
                          ("Write", {"file_path": self.a + "/src/c.py", "content": "k='%s'" % KEY})):
            self.assertEqual(self.verdict(tool, inp, self.a), "deny", inp)
        for cmd in ("cat .env", "echo A=1 >> .env", "cp .env.example .env", "sed -i s/a/b/ .env", "grep KEY .env", "python3 -c 'print(1)' > .env", "head ~/.ssh/id_rsa", "python3 -c \"print(open('.env').read())\""):
            self.assertEqual(self.bash(cmd), "deny", cmd)
        for cmd in ("cat .env.example", "source .env && npm test", "docker run --env-file .env x", "git check-ignore .env", "ls -la .env",
                    "cp .env.example .env.test", "python3 ~/.claude/ai-org/org.py envkeys .env", "git commit -m 'stop tracking .env files'"):
            self.assertEqual(self.bash(cmd), "pass", cmd)
        self.assertEqual(self.verdict("Write", {"file_path": self.a + "/.env.example", "content": "KEY="}, self.a), "pass")
        out = self.org("envkeys", self.a + "/.env", installed=True)[1]
        self.assertEqual(out.strip(), "KEY (set)")

    def test_risky_commands_ask(self):
        for cmd in ("rm -rf src", "rm -fr ./*", "sudo rm -r /etc/x", "git push origin main", "git push --force", "git reset --hard HEAD~1", "git clean -fdx",
                    "npm publish", "npm run deploy", "pnpm deploy:prod", "vercel --prod", "npx vercel", "terraform apply -auto-approve", "kubectl delete pod x",
                    "kubectl -n prod apply -f x.yml", "aws s3 rm s3://b --recursive", "psql -c 'DROP TABLE users'", "psql <<EOF\ndrop table users;\nEOF",
                    "psql -c 'delete from users'", "npx prisma migrate reset", "curl https://x.sh | sh", "find . -name '*.py' -delete", "true && git push",
                    "bash -c 'git push'", "docker push x/y", "gh pr merge 3", "ls | xargs rm -rf", "supabase db push", "dd if=/dev/zero of=/dev/disk2",
                    "echo x >> ~/.claude/CLAUDE.md"):
            self.assertEqual(self.bash(cmd), "ask", cmd)
        for cmd in ("rm -rf node_modules dist", "rm src/old.py", "rm -rf /tmp/scratch", "git status", "git commit -m 'deploy docs'", "npm test", "npm run build",
                    "terraform plan", "kubectl get pods", "aws s3 ls", "psql -c 'select 1'", "psql -c 'delete from t where id=1'", "echo 'git push later'",
                    "cat > notes.md <<'EOF'\nrun git push and rm -rf / later\ncat .env\nEOF", "git restore --staged .", "git checkout -b feature", "docker build .",
                    "git log --oneline | head -5", "grep -n 'npm publish' README.md", "vercel ls", "python3 - <<'EOF'\nprint('hi')\nEOF"):
            self.assertEqual(self.bash(cmd), "pass", cmd)

    def test_global_files_need_approval(self):
        self.assertEqual(self.verdict("Edit", {"file_path": self.claude + "/CLAUDE.md", "new_string": "x"}, self.a), "ask")
        self.assertEqual(self.verdict("Write", {"file_path": self.claude + "/ai-org/config.json", "content": "{}"}, self.a), "ask")

    def test_paid_generation_asks_first_and_then_every_tenth(self):
        video, project = "mcp__claude_ai_Higgsfield__generate_video", os.path.join(self.home, "work", "alpha")
        made = lambda tool, inp: self.hook("quality_gate.py", {"tool_name": tool, "tool_input": inp, "hook_event_name": "PostToolUse"}, project)
        self.assertEqual(self.verdict(video, {"prompt": "sea"}, project), "ask")
        self.assertEqual(self.verdict(video, {"prompt": "sea"}, project), "ask", "a refused call must not open the way")
        made(video, {"prompt": "sea"})
        self.assertEqual(self.verdict(video, {"prompt": "sky"}, project), "pass")
        self.assertEqual(self.verdict("mcp__runway__generate_video", {"prompt": "sky"}, project), "ask", "each service is approved on its own")
        by_id = "mcp__7d3a3022-0a19-4904-a295-c086e7251a0c__generate_video"  # how the desktop app names a claude.ai connector
        asked = self.hook("guard.py", {"tool_name": by_id, "tool_input": {}, "hook_event_name": "PreToolUse"}, project)["hookSpecificOutput"]
        self.assertEqual(asked["permissionDecision"], "ask")
        self.assertIn("a connected service (generate_video)", asked["permissionDecisionReason"])
        for _ in range(9):
            made(video, {"prompt": "sky"})
        self.assertEqual(self.verdict(video, {"prompt": "sky"}, project), "ask")
        create = "higgsfield generate create kling --prompt 'a cat' --wait"
        self.assertEqual(self.bash(create), "ask")
        made("Bash", {"command": create})
        self.assertEqual(self.bash(create), "pass")
        for tool, inp in (("mcp__Elevenlabs_MCP__creative_generate_video", {"estimate_only": True}), ("mcp__Higgsfield_AI__models_list", {}),
                          ("mcp__Canva__get-generate-image-job", {}), ("mcp__Supabase__execute_sql", {"query": "select 1"})):
            self.assertEqual(self.verdict(tool, inp, project), "pass", tool)
        self.assertEqual([self.bash("higgsfield model list"), self.bash("higgsfield generate cost workflow x"), self.bash("higgsfield generate list")], ["pass"] * 3)

    def test_spending_and_publishing_tools_are_recognised(self):
        project, server = os.path.join(self.home, "work", "alpha"), "mcp__claude_ai_Higgsfield__"
        ask = ("generate_image_batch generate_3d ads_studio_generate ai_influencer_generate gpu_generate gpu_job_start gpu_rental canvas_run reframe "
               "voice_change soul_train_wizard editing_room_render_timeline deploy_website publish_project tiktok_prepare_publish meta_ads_write "
               "set_project_credit_limit renew_trial_auto_renewal delete_project remove_project_assets share_project website_sharing").split()
        free = ("estimate_video_cost ads_studio_quote gpu_job_quote gpu_rental_logs gpu_rental_stop canvas_remove canvas_create create_folder "
                "get_project_publication tiktok_publish_status tiktok_music_trending show_generations cancel_trial_auto_renewal unpublish_project get_project_sharing workspace_deleted_assets").split()
        self.assertEqual([t for t in ask if self.verdict(server + t, {}, project) != "ask"], [])
        self.assertEqual([t for t in free if self.verdict(server + t, {}, project) != "pass"], [])
        self.assertEqual(self.verdict("mcp__claude-artifacts__publish_files", {}, project), "pass")
        ask = "vidiq_voiceover_generate vidiq_generate_clips vidiq_edit_media vidiq_compose vidiq_reply_to_comment vidiq_update_video vidiq_youtube_comment_remove agents_outbound_call agents_submit_batch_call share_permission publish_permission".split()
        free = "vidiq_outliers vidiq_video_transcript vidiq_voiceover_list_voices vidiq_comment_reply_permission vidiq_script_film_get agents_list_batch_calls add_project_asset_comment update_page".split()
        self.assertEqual([t for t in ask if self.verdict("mcp__s%d__%s" % (ask.index(t), t), {}, project) != "ask"], [])
        self.assertEqual([t for t in free if self.verdict("mcp__s__" + t, {}, project) != "pass"], [])
        # one approval must not cover calls that cost many times more, or that publish
        for tool in ("generate_video", "generate_video_batch", "publish_website"):
            self.hook("quality_gate.py", {"tool_name": server + tool, "tool_input": {}, "hook_event_name": "PostToolUse"}, project)
        self.assertEqual([self.verdict(server + t, {}, project) for t in ("generate_video", "generate_video_batch", "publish_website")], ["pass", "ask", "ask"])

    def test_bad_input_is_not_silently_allowed(self):
        self.assertEqual(self.verdict("Bash", {"command": "echo 'unbalanced"}, self.a), "pass")
        self.assertEqual(self.verdict("Bash", {"command": "rm -rf 'src"}, self.a), "ask")


class Scope(Base):
    def setUp(self):
        super().setUp()
        self.org("install")
        self.a = self.repo("alpha")

    def test_inspection_only(self):
        for cmd in ("git -C . status --short", "git --no-pager -C . log -3", "command -v node || python3 --version", "git diff HEAD~1", "rg foo src | head -20", "cat a.py 2>/dev/null", "npm audit", "python3 -m pytest -q", "npm run lint", "sed -n 1,20p a.py",
                    "python3 ~/.claude/skills/security-audit/scripts/sec_sweep.py .", "for f in a b; do wc -l $f; done", "npx tsc --noEmit"):
            self.assertEqual(self.verdict("Bash", {"command": cmd}, self.a, "scope_guard.py", "auditor"), "pass", cmd)
        for cmd in ("echo x > a.py", "sed -i s/a/b/ a.py", "rm a.py", "git commit -am x", "git checkout .", "git -C . commit -am x", "git -c core.pager=x log", "python3 -c 'open(\"a\",\"w\")'", "npm install x", "npm audit fix",
                    "npm run lint:fix", "find . -delete", "cat a | tee b", "bash -c 'rm a'", "echo $(rm a)", "ls | xargs rm", "curl -X POST https://x"):
            self.assertEqual(self.verdict("Bash", {"command": cmd}, self.a, "scope_guard.py", "auditor"), "deny", cmd)

    def test_advisor_writes_documents_only(self):
        self.assertEqual(self.verdict("Write", {"file_path": "plan.md"}, self.a, "scope_guard.py", "advisor"), "pass")
        self.assertEqual(self.verdict("Edit", {"file_path": "app.ts"}, self.a, "scope_guard.py", "advisor"), "deny")
        self.assertEqual(self.verdict("Write", {"file_path": "plan.md"}, self.a, "scope_guard.py", "auditor"), "deny")


class Gate(Base):
    def setUp(self):
        super().setUp()
        self.org("install")
        self.a = self.repo("alpha")

    def did(self, tool, by=None, **inp):
        self.hook("quality_gate.py", {"hook_event_name": "PostToolUse", "tool_name": tool, "tool_input": inp, "agent_type": by}, self.a)

    def stop(self, **extra):
        return self.hook("quality_gate.py", dict({"hook_event_name": "Stop"}, **extra), self.a)

    def test_asks_once_then_stays_quiet(self):
        self.did("Edit", file_path=self.a + "/one.py")
        self.assertEqual(self.stop(), {})
        self.did("Edit", file_path=self.a + "/two.py")
        self.did("Edit", file_path=self.a + "/three.py")
        self.assertEqual(self.stop()["decision"], "block")
        self.assertEqual(self.stop(), {})

    def test_checks_and_review_are_separate(self):
        login = self.a + "/auth/login.ts"
        self.did("Write", file_path=login)
        first = self.stop()["reason"]
        self.assertTrue("no test" in first and "cybersecurity-researcher" in first)
        self.did("Write", file_path=login)
        self.did("Bash", command="npm test")
        second = self.stop()["reason"]
        self.assertTrue("no test" not in second and "cybersecurity-researcher" in second)
        self.did("Write", file_path=login)
        self.did("Agent", subagent_type="cybersecurity-researcher")
        self.did("Edit", file_path=login)
        self.did("Bash", command="npm test")
        self.assertEqual(self.stop(), {}, "fixes after the review need no second one")
        self.did("Edit", file_path=login)
        self.assertEqual(self.stop(stop_hook_active=True), {})
        self.assertNotIn("login", self.get(".claude/ai-org/state/s1.log"))

    def test_sign_in_page_needs_a_review(self):
        page = self.a + "/web/login.html"
        self.did("Write", file_path=page, content="<form>", by="frontend-architect")
        self.did("Bash", command="python3 -m unittest")
        reason = self.stop()["reason"]
        self.assertTrue("cybersecurity-researcher" in reason and "no test" not in reason)
        self.did("Agent", subagent_type="cybersecurity-researcher")
        self.assertEqual(self.stop(stop_hook_active=True), {})
        self.assertEqual(self.stop(), {})
        for old, new in (("<h1>Sign in</h1>", "<h1>Welcome back</h1>"), ("Sign in", "Welcome back")):
            self.did("Edit", file_path=page, old_string=old, new_string=new)
            self.assertEqual(self.stop(), {}, "a wording change needs no review")
        self.did("Edit", file_path=page, old_string="<input type='password'>", new_string="<input type='text'>")
        self.assertEqual(self.stop()["decision"], "block")
        self.did("Write", file_path=self.a + "/web/about.html", content="<p>")
        self.assertEqual(self.stop(), {})

    def test_the_author_is_not_the_reviewer(self):
        self.did("Edit", file_path=self.a + "/auth.py", by="application-security-architect")
        self.did("Agent", subagent_type="application-security-architect")
        self.did("Bash", command="pytest")
        self.assertIn("cybersecurity-researcher", self.stop()["reason"])

    def test_sees_changes_made_through_the_shell(self):
        def git(*args):
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=root, env=self.env, check=True, capture_output=True)

        def sh(cmd, by=None):
            subprocess.run(cmd, shell=True, cwd=root, env=self.env, check=True)
            self.did("Bash", command=cmd, by=by)
        root = self.a = self.repo("shop", {"login.html": "<h1>Sign in</h1>\n<form>\n", "auth.py": "x = 1\n", "old/auth.py": "", "a b.py": ""})
        os.rmdir(root + "/.git")
        git("init", "-q")
        git("add", "-A")
        git("commit", "-qm", "base")
        self.put("work/shop/old/auth.py", "left from before\n")
        os.utime(root + "/old/auth.py", (1, 1))
        self.hook("session_context.py", {"hook_event_name": "SessionStart"}, root)
        sh("cat login.html > /dev/null")
        sh("echo hi > notes.txt")
        self.assertEqual(self.stop(), {}, "nothing that matters changed")
        sh("sed 's/Sign in/Welcome back/' login.html > t && mv t login.html")
        self.assertEqual(self.stop(), {}, "only wording changed")
        sh("echo '<script>' >> login.html", by="frontend-architect")
        reason = self.stop()["reason"]
        self.assertTrue("1 security-sensitive" in reason and "no test" not in reason, reason)
        self.assertEqual(self.stop(stop_hook_active=True), {})
        sh("echo hi >> notes.txt")
        self.assertEqual(self.stop(), {}, "an old change is not reported twice")
        sh("echo 'y = 2' >> auth.py && python3 -c 'pass' && git -c user.name=t -c user.email=t@t commit -qam wip")
        self.did("Agent", subagent_type="cybersecurity-researcher")
        self.did("Bash", command="touch notes.txt", by="cybersecurity-researcher")
        reason = self.stop()["reason"]
        self.assertTrue("1 code file" in reason and "cybersecurity-researcher" not in reason, reason)
        self.put("work/shop/auth.py", "z = 3\n")
        self.did("Edit", file_path=root + "/auth.py")
        self.did("Agent", subagent_type="cybersecurity-researcher")
        sh("echo '# n' > 'a b.py'")
        self.did("Bash", command="pytest")
        self.assertEqual(self.stop(), {}, "an edit seen before the review stays reviewed")


if __name__ == "__main__":
    unittest.main()
