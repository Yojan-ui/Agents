"""Identify a repository's stack, commands and likely specialists from its manifests. Standard library only."""
import json
import os
import re

SKIP = {"node_modules", ".git", "dist", "build", ".next", "vendor", "__pycache__", ".venv", "venv", "target",
        "coverage", ".claude", ".idea", "Pods", ".terraform"}
# dependency name (or prefix ending in *) -> (label, specialist)
DEPS = {
    "next": ("Next.js", "frontend-architect"), "react": ("React", "frontend-architect"),
    "react-native": ("React Native", "frontend-architect"), "expo": ("Expo", "frontend-architect"),
    "vue": ("Vue", "frontend-architect"), "nuxt": ("Nuxt", "frontend-architect"),
    "svelte": ("Svelte", "frontend-architect"), "@angular/core": ("Angular", "frontend-architect"),
    "astro": ("Astro", "frontend-architect"), "three": ("Three.js", "frontend-architect"),
    "tailwindcss": ("Tailwind CSS", "frontend-architect"), "express": ("Express", "backend-architect"),
    "fastify": ("Fastify", "backend-architect"), "@nestjs/core": ("NestJS", "backend-architect"),
    "hono": ("Hono", "backend-architect"), "@prisma/client": ("Prisma", "backend-architect"),
    "drizzle-orm": ("Drizzle", "backend-architect"), "@supabase/supabase-js": ("Supabase", "backend-architect"),
    "pg": ("PostgreSQL", "backend-architect"), "mongoose": ("MongoDB", "backend-architect"),
    "mongodb": ("MongoDB", "backend-architect"), "redis": ("Redis", "backend-architect"),
    "ioredis": ("Redis", "backend-architect"), "ws": ("WebSockets", "backend-architect"),
    "socket.io": ("Socket.IO", "backend-architect"), "next-auth": ("NextAuth", "application-security-architect"),
    "@clerk/nextjs": ("Clerk", "application-security-architect"), "passport": ("Passport", "application-security-architect"),
    "stripe": ("Stripe", "application-security-architect"), "typescript": ("TypeScript", None),
    "vitest": ("Vitest", None), "jest": ("Jest", None), "@playwright/test": ("Playwright", None),
    "fastapi": ("FastAPI", "backend-architect"), "django": ("Django", "backend-architect"),
    "flask": ("Flask", "backend-architect"), "sqlalchemy": ("SQLAlchemy", "backend-architect"),
    "psycopg": ("PostgreSQL", "backend-architect"), "psycopg2": ("PostgreSQL", "backend-architect"),
    "psycopg2-binary": ("PostgreSQL", "backend-architect"), "asyncpg": ("PostgreSQL", "backend-architect"),
    "pymongo": ("MongoDB", "backend-architect"), "celery": ("Celery", "backend-architect"),
    "pytest": ("pytest", None), "torch": ("PyTorch", "deep-learning-architect"),
    "tensorflow": ("TensorFlow", "deep-learning-architect"), "jax": ("JAX", "deep-learning-architect"),
    "transformers": ("Transformers", "ai-model-training-engineer"), "peft": ("PEFT", "ai-model-training-engineer"),
    "scikit-learn": ("scikit-learn", "ml-research-scientist"), "xgboost": ("XGBoost", "ml-research-scientist"),
    "lightgbm": ("LightGBM", "ml-research-scientist"), "mlflow": ("MLflow", "mlops-engineer"),
    "pandas": ("pandas", "data-science-researcher"), "polars": ("Polars", "data-science-researcher"),
    "openai": ("OpenAI API", "ai-architecture-researcher"), "anthropic": ("Claude API", "ai-architecture-researcher"),
    "@anthropic-ai/sdk": ("Claude API", "ai-architecture-researcher"), "langchain": ("LangChain", "ai-architecture-researcher"),
    "qiskit": ("Qiskit", "quantum-quantitative-finance-researcher"),
    "pennylane": ("PennyLane", "quantum-quantitative-finance-researcher"),
    "cirq": ("Cirq", "quantum-quantitative-finance-researcher"), "cvxpy": ("CVXPY", "quantitative-research-scientist"),
    "backtrader": ("Backtrader", "quantitative-research-scientist"), "vectorbt": ("vectorbt", "quantitative-research-scientist"),
    "liboqs-python": ("liboqs", "pqc-research-specialist"), "@noble/post-quantum": ("noble post-quantum", "pqc-research-specialist"),
    "cryptography": ("cryptography", "application-security-architect"),
}
FILES = {
    "go.mod": ("Go", "backend-architect"), "Cargo.toml": ("Rust", "backend-architect"),
    "pom.xml": ("Java (Maven)", "backend-architect"), "build.gradle": ("Gradle", "backend-architect"),
    "build.gradle.kts": ("Gradle", "backend-architect"), "Gemfile": ("Ruby", "backend-architect"),
    "composer.json": ("PHP", "backend-architect"), "pubspec.yaml": ("Flutter/Dart", "frontend-architect"),
    "Package.swift": ("Swift", "frontend-architect"), "Dockerfile": ("Docker", "devops-infrastructure-engineer"),
    "docker-compose.yml": ("Docker Compose", "devops-infrastructure-engineer"),
    "compose.yaml": ("Docker Compose", "devops-infrastructure-engineer"),
    "vercel.json": ("Vercel", "devops-infrastructure-engineer"), "fly.toml": ("Fly.io", "devops-infrastructure-engineer"),
    "Chart.yaml": ("Helm", "devops-infrastructure-engineer"), "schema.prisma": ("Prisma", "backend-architect"),
}
# packages whose import name differs from the name in DEPS
IMPORTS = {"sklearn": "scikit-learn", "oqs": "liboqs-python"}
PROVIDERS = {"postgresql": "PostgreSQL", "mysql": "MySQL", "sqlite": "SQLite", "mongodb": "MongoDB"}


def _text(path, limit=400000):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read(limit)
    except OSError:
        return ""


def _python_deps(name, text):
    if name == "pyproject.toml":
        found = re.findall(r"""["']([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:\[[^\]]*\])?\s*(?:[<>=!~;@ ][^"']*)?["']""", text)
        return found + re.findall(r"^([A-Za-z0-9][A-Za-z0-9._-]*)\s*=", text, re.M)
    return re.findall(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)", text, re.M)


def detect(root, max_depth=3, max_entries=6000):
    labels, agents, commands, manifests, seen, scripts = [], [], {}, [], 0, []

    def add(label, agent=None):
        if label not in labels:
            labels.append(label)
        if agent and agent not in agents:
            agents.append(agent)

    for d, dirs, files in os.walk(root):
        depth = 0 if d == root else os.path.relpath(d, root).count(os.sep) + 1
        dirs[:] = sorted(x for x in dirs if x not in SKIP and not (x.startswith(".") and x != ".github"))
        if depth >= max_depth:
            dirs[:] = []
        seen += len(files) + len(dirs)
        if seen > max_entries:
            break
        rel = os.path.relpath(d, root)
        for f in sorted(files):
            path, where = os.path.join(d, f), "" if rel == "." else rel + "/"
            deps = []
            if f == "package.json":
                manifests.append(where + f)
                try:
                    pkg = json.loads(_text(path))
                except ValueError:
                    continue
                if not isinstance(pkg, dict):
                    continue
                names = {}
                for k in ("dependencies", "devDependencies"):
                    names.update(pkg.get(k) or {})
                deps = list(names)
                if "typescript" not in names:
                    add("JavaScript")
                lock = {"pnpm-lock.yaml": "pnpm", "yarn.lock": "yarn", "bun.lockb": "bun", "bun.lock": "bun"}
                runner = next((v for k, v in lock.items()
                               if os.path.exists(os.path.join(d, k)) or os.path.exists(os.path.join(root, k))), "npm")
                for s in ("test", "lint", "typecheck", "type-check", "build", "dev"):
                    if s in (pkg.get("scripts") or {}):
                        prefix = "" if not where else "cd %s && " % where.rstrip("/")
                        commands.setdefault("typecheck" if s == "type-check" else s, []).append("%s%s run %s" % (prefix, runner, s))
            elif f == "pyproject.toml" or re.match(r"requirements[\w.-]*\.txt$", f):
                manifests.append(where + f)
                add("Python")
                text = _text(path)
                deps = _python_deps(f, text)
                prefix = "" if not where else "cd %s && " % where.rstrip("/")
                low = {x.lower() for x in deps}
                if "pytest" in low or "[tool.pytest" in text:
                    commands.setdefault("test", []).append(prefix + "python -m pytest")
                if "ruff" in low or "[tool.ruff" in text:
                    commands.setdefault("lint", []).append(prefix + "ruff check .")
                if "mypy" in low or "[tool.mypy" in text:
                    commands.setdefault("typecheck", []).append(prefix + "mypy .")
            elif f in FILES:
                manifests.append(where + f)
                add(*FILES[f])
                if f == "schema.prisma":
                    m = re.search(r'provider\s*=\s*"(postgresql|mysql|sqlite|mongodb)"', _text(path))
                    if m:
                        add(PROVIDERS[m.group(1)], "backend-architect")
                if f == "go.mod":
                    commands.setdefault("test", []).append("go test ./...")
                if f == "Cargo.toml":
                    commands.setdefault("test", []).append("cargo test")
            elif f.endswith(".tf"):
                add("Terraform", "cloud-security-specialist")
            elif f.endswith(".ipynb"):
                add("Jupyter", "data-science-researcher")
            elif f.endswith((".yml", ".yaml")) and rel.endswith(".github/workflows".replace("/", os.sep)):
                add("GitHub Actions", "devops-infrastructure-engineer")
            elif f.endswith(".py") and depth <= 2 and len(scripts) < 40:
                scripts.append(path)
            elif f.endswith(".html") and depth <= 2:
                add("HTML", "frontend-architect")
            for dep in deps:
                hit = DEPS.get(dep) or DEPS.get(dep.lower())
                if hit:
                    add(*hit)
    if scripts and "Python" not in labels:  # no manifest, so go by what the files import
        add("Python")
        test_dirs, pytest = [], False
        for path in scripts:
            names = set(re.findall(r"^\s*(?:from|import)\s+([A-Za-z_]\w*)", _text(path, 20000), re.M))
            for n in sorted(names):
                hit = DEPS.get(IMPORTS.get(n, n))
                if hit:
                    add(*hit)
            if names & {"http", "socketserver", "wsgiref"}:
                add("Python", "backend-architect")
            if re.match(r"test_.*\.py$|.*_test\.py$", os.path.basename(path)):
                test_dirs.append(os.path.relpath(os.path.dirname(path), root))
                pytest = pytest or "pytest" in names
        if test_dirs:
            at = "" if "." in test_dirs else " discover -s " + test_dirs[0].replace(os.sep, "/")
            commands.setdefault("test", []).append("python3 -m pytest" if pytest else "python3 -m unittest" + at)
    for k in commands:
        commands[k] = list(dict.fromkeys(commands[k]))[:3]
    return {"stack": labels, "specialists": agents, "commands": commands, "manifests": manifests[:12]}
