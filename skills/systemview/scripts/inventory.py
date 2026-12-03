#!/usr/bin/env python3
"""Inventory a codebase for a system map: modules, languages, manifests, entry points, routes,
environment variable names, deploy and CI files, module-to-module imports and recent churn.

    python3 -I inventory.py [ROOT] [--json FILE] [--since "6 months ago"]

Prints a short Markdown summary and, with --json, writes the full inventory. Patterns, not parsers:
every item carries the file it came from, so a reader can check it. Environment variable values, and
the dotenv files that hold them, are never read. Python 3.10+, standard library only.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys

SKIP_DIRS = {".git", "node_modules", "vendor", "dist", "build", "out", "target", ".venv", "venv", "__pycache__",
             ".next", ".nuxt", ".turbo", ".cache", "coverage", ".tox", ".mypy_cache", ".pytest_cache", ".gradle",
             ".idea", ".vscode", "Pods", "DerivedData", ".terraform", ".serverless", ".context-ledger", "work",
             ".npm", ".yarn", ".pnpm-store", ".parcel-cache", ".svelte-kit", ".angular", ".eggs", ".ruff_cache",
             ".hypothesis", ".nox", ".bundle", ".dart_tool"}
LANGUAGES = {
    ".py": "Python", ".js": "JavaScript", ".jsx": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript",
    ".ts": "TypeScript", ".tsx": "TypeScript", ".mts": "TypeScript", ".go": "Go", ".rs": "Rust", ".java": "Java",
    ".kt": "Kotlin", ".kts": "Kotlin", ".scala": "Scala", ".rb": "Ruby", ".php": "PHP", ".cs": "C#", ".fs": "F#",
    ".swift": "Swift", ".m": "Objective-C", ".mm": "Objective-C", ".c": "C", ".h": "C", ".cc": "C++",
    ".cpp": "C++", ".hpp": "C++", ".dart": "Dart", ".ex": "Elixir", ".exs": "Elixir", ".erl": "Erlang",
    ".clj": "Clojure", ".lua": "Lua", ".r": "R", ".jl": "Julia", ".sol": "Solidity", ".vue": "Vue",
    ".svelte": "Svelte", ".sql": "SQL", ".sh": "Shell", ".bash": "Shell", ".zsh": "Shell", ".ps1": "PowerShell",
    ".tf": "Terraform", ".hcl": "HCL", ".proto": "Protobuf", ".graphql": "GraphQL", ".gql": "GraphQL",
    ".html": "HTML", ".css": "CSS", ".scss": "CSS", ".yaml": "YAML", ".yml": "YAML", ".json": "JSON",
    ".toml": "TOML", ".md": "Markdown", ".nix": "Nix",
}
NOT_CODE = {"YAML", "JSON", "TOML", "Markdown", "HTML", "CSS"}
TEST_PATH = re.compile(r"(^|/)(tests?|__tests__|spec|specs|e2e)(/|$)|(^|/)test_[^/]+\.py$|_test\.(py|go)$|"
                       r"\.(test|spec)\.[jt]sx?$|Tests?\.(java|kt|cs|swift)$")
ENV_FILE = re.compile(r"(^|/)\.env(\.[^/]*)?$")
ENV_EXAMPLE = re.compile(r"(^|/)\.env\.(example|sample|template|dist)$")
MAX_READ = 1_000_000

MANIFESTS = {"package.json": "npm", "pyproject.toml": "python", "setup.py": "python", "setup.cfg": "python",
             "requirements.txt": "python", "Pipfile": "python", "go.mod": "go", "Cargo.toml": "rust",
             "pom.xml": "maven", "build.gradle": "gradle", "build.gradle.kts": "gradle", "Gemfile": "ruby",
             "composer.json": "php", "mix.exs": "elixir", "pubspec.yaml": "dart", "Package.swift": "swift",
             "deno.json": "deno", "pnpm-workspace.yaml": "pnpm workspace", "turbo.json": "turborepo",
             "nx.json": "nx", "lerna.json": "lerna"}
DEPLOY = [
    (re.compile(r"(^|/)(Dockerfile[^/]*|[^/]+\.dockerfile)$"), "container image"),
    (re.compile(r"(^|/)(docker-)?compose[^/]*\.ya?ml$"), "compose"),
    (re.compile(r"(^|/)Chart\.yaml$"), "helm chart"),
    (re.compile(r"(^|/)kustomization\.ya?ml$"), "kustomize"),
    (re.compile(r"\.tf$"), "terraform"),
    (re.compile(r"(^|/)(Pulumi\.ya?ml|cdk\.json|serverless\.ya?ml|samconfig\.toml)$"), "infrastructure as code"),
    (re.compile(r"(^|/)(Procfile|fly\.toml|vercel\.json|netlify\.toml|render\.yaml|app\.yaml|railway\.json)$"),
     "platform config"),
]
K8S_KIND = re.compile(r"^kind:\s*(Deployment|StatefulSet|DaemonSet|CronJob|Job|Service|Ingress)\s*$", re.M)
CI = re.compile(r"(^|/)(\.github/workflows/[^/]+\.ya?ml|\.gitlab-ci\.yml|Jenkinsfile|\.circleci/config\.yml|"
                r"azure-pipelines\.yml|bitbucket-pipelines\.yml|\.buildkite/[^/]+)$")
BUILD = re.compile(r"(^|/)(Makefile|justfile|Taskfile\.ya?ml)$")
ENTRY = re.compile(r"(^|/)(main\.(py|go|rs|ts|js|java|kt|c|cc|cpp|swift|dart)|__main__\.py|manage\.py|wsgi\.py|"
                   r"asgi\.py|app\.(py|ts|js)|server\.(py|ts|js|go)|Program\.cs|[A-Z]\w*Application\.(java|kt)|"
                   r"cmd/[^/]+/main\.go)$")
DOCS = re.compile(r"(^|/)(README(\.\w+)?|ARCHITECTURE(\.\w+)?|CONTRIBUTING(\.\w+)?|AGENTS\.md|CLAUDE\.md|"
                  r"(adr|adrs|decisions)/[^/]+\.md)$", re.I)
SCHEMA = re.compile(r"(^|/)(migrations?/|schema\.prisma$|[^/]*\.proto$|[^/]*\.graphql$|[^/]*\.sql$|"
                    r"(openapi|swagger)[^/]*\.(ya?ml|json)$|models?\.py$|models?/|entities?/|schema\.rb$)", re.I)

ROUTE_PATTERNS = [  # (pattern, only in files ending with)
    (re.compile(r"@(?:\w+\.)+(get|post|put|patch|delete|route|websocket|api_route)\(\s*[\"']([^\"']*)", re.I), None),
    (re.compile(r"\b(?:app|router|server|api|fastify|r|e|g|mux)\.(get|post|put|patch|delete|all|route|"
                r"HandleFunc|Handle|GET|POST|PUT|PATCH|DELETE|Get|Post|Put|Patch|Delete)\(\s*[\"'`](/[^\"'`]*)"), None),
    (re.compile(r"@(Get|Post|Put|Patch|Delete|Request)Mapping\(\s*(?:value\s*=\s*|path\s*=\s*)?\{?\s*\"([^\"]*)"), None),
    (re.compile(r"@(Get|Post|Put|Patch|Delete|All)\(\s*['\"]([^'\"]*)"), None),
    (re.compile(r"^\s*(get|post|put|patch|delete|resources?)\s+['\":]([\w/:.-]+)", re.M), "routes.rb"),
    (re.compile(r"\b(?:re_)?path\(\s*r?[\"']([^\"']*)[\"']"), "urls.py"),
]
ENV_PATTERNS = [
    re.compile(r"process\.env\.([A-Z][A-Z0-9_]+)"), re.compile(r"process\.env\[[\"']([A-Z][A-Z0-9_]+)"),
    re.compile(r"import\.meta\.env\.([A-Z][A-Z0-9_]+)"),
    re.compile(r"os\.environ(?:\.get)?[\[(]\s*[\"']([A-Z][A-Z0-9_]+)"), re.compile(r"getenv\(\s*[\"']([A-Z][A-Z0-9_]+)"),
    re.compile(r"os\.(?:Getenv|LookupEnv)\(\s*\"([A-Z][A-Z0-9_]+)"), re.compile(r"ENV(?:\.fetch\(|\[)\s*[\"']([A-Z][A-Z0-9_]+)"),
    re.compile(r"System\.getenv\(\s*\"([A-Z][A-Z0-9_]+)"), re.compile(r"env::var\(\s*\"([A-Z][A-Z0-9_]+)"),
    re.compile(r"GetEnvironmentVariable\(\s*\"([A-Z][A-Z0-9_]+)"),
]
INTEGRATIONS = [
    ("database", r"^(pg|postgres|psycopg2?|asyncpg|mysql2?|pymysql|sqlite3|better-sqlite3|sqlalchemy|prisma|"
                 r"@prisma/client|typeorm|sequelize|knex|drizzle-orm|mongoose|mongodb|pymongo|gorm|diesel|sqlx|"
                 r"django|peewee|tortoise-orm|dynamodb|@aws-sdk/client-dynamodb)$"),
    ("cache", r"^(redis|ioredis|aioredis|memcached|pymemcache|@upstash/redis)$"),
    ("queue or stream", r"^(kafkajs|kafka-python|confluent-kafka|amqplib|pika|celery|rq|bull|bullmq|nats|"
                        r"@aws-sdk/client-sqs|@aws-sdk/client-sns|temporalio|@temporalio/client|sidekiq)$"),
    ("cloud SDK", r"^(boto3|botocore|aws-sdk|@aws-sdk/.+|google-cloud-.+|@google-cloud/.+|azure-.+|@azure/.+|"
                  r"firebase|firebase-admin)$"),
    ("payments", r"^(stripe|@stripe/.+|braintree|adyen|paypal.*)$"),
    ("messaging", r"^(twilio|@sendgrid/.+|sendgrid|nodemailer|resend|postmark|slack_sdk|@slack/.+)$"),
    ("auth", r"^(passport.*|next-auth|@auth/.+|authlib|python-jose|pyjwt|jsonwebtoken|jose|@clerk/.+|"
             r"auth0|@auth0/.+|keycloak.*)$"),
    ("AI model API", r"^(openai|anthropic|@anthropic-ai/sdk|langchain.*|@langchain/.+|llama-index.*|"
                     r"google-generativeai|@google/genai|cohere|mistralai)$"),
    ("observability", r"^(sentry.*|@sentry/.+|dd-trace|ddtrace|datadog.*|@opentelemetry/.+|opentelemetry-.+|"
                      r"prometheus.*|prom-client|newrelic|pino|winston|structlog)$"),
    ("search", r"^(elasticsearch|@elastic/elasticsearch|opensearch-py|@opensearch-project/.+|meilisearch|"
               r"typesense|algoliasearch)$"),
    ("RPC or API layer", r"^(grpcio|@grpc/grpc-js|graphql|apollo-server|@apollo/server|trpc|@trpc/server|"
                         r"fastapi|flask|express|koa|fastify|@nestjs/core|hono|gin|echo|fiber|actix-web|axum)$"),
]
INTEGRATIONS = [(kind, re.compile(pattern, re.I)) for kind, pattern in INTEGRATIONS]


def git(root, *args):
    try:
        result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout if result.returncode == 0 else None


def list_files(root):
    listed = git(root, "-c", "core.quotepath=off", "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    if listed is not None:
        files = [p for p in listed.split("\0") if p]
    else:
        files = []
        for directory, dirs, names in os.walk(root):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            rel = Path(directory).relative_to(root)
            files += [str(PurePosixPath(*rel.parts, n)) for n in names]
    return sorted(p for p in files if not set(PurePosixPath(p).parts[:-1]) & SKIP_DIRS and (root / p).is_file())


def read_text(path):
    try:
        if path.stat().st_size > MAX_READ:
            return None
        data = path.read_bytes()
    except OSError:
        return None
    if b"\0" in data[:8192]:
        return None
    return data.decode("utf-8", errors="replace")


def language(path):
    name = PurePosixPath(path).name
    if name.startswith("Dockerfile"):
        return "Dockerfile"
    return LANGUAGES.get(PurePosixPath(path).suffix.lower())


def choose_units(code_files):
    """Split the tree into module units: start at the top level, open any unit holding most of the code."""
    total = len(code_files) or 1
    units = {""}
    for _ in range(4):
        changed = False
        for unit in sorted(units):
            inside = [f for f in code_files if f.startswith(unit + "/" if unit else "")]
            children = Counter(PurePosixPath(f[len(unit) + 1 if unit else 0:]).parts[0] for f in inside
                               if len(PurePosixPath(f[len(unit) + 1 if unit else 0:]).parts) > 1)
            if (unit == "" or len(inside) / total > 0.5) and len(children) >= 2:
                units.discard(unit)
                units |= {f"{unit}/{child}" if unit else child for child in children}
                if any(len(PurePosixPath(f).parts) == len(PurePosixPath(unit).parts) + 1 for f in inside if unit):
                    units.add(unit + "/(files)")
                changed = True
        if not changed:
            break
    return sorted(units)


def unit_of(path, units):
    parent = str(PurePosixPath(path).parent)
    best, best_len = "(root)", -1
    for unit in units:
        if unit.endswith("/(files)"):
            base = unit[:-len("/(files)")]
            if parent == base and len(base) > best_len:
                best, best_len = unit, len(base)
        elif path.startswith(unit + "/") and len(unit) > best_len:
            best, best_len = unit, len(unit)
    return best


def manifest_info(path, text):
    info = {"file": path, "kind": MANIFESTS.get(PurePosixPath(path).name, "python")}
    deps = []
    if path.endswith("package.json"):
        try:
            data = json.loads(text)
        except ValueError:
            return info
        info["name"] = data.get("name")
        info["scripts"] = sorted((data.get("scripts") or {}).keys())[:20]
        for key in ("bin", "main"):
            if data.get(key):
                info[key] = data[key] if isinstance(data[key], str) else sorted(data[key])
        for key in ("dependencies", "devDependencies", "peerDependencies"):
            deps += list((data.get(key) or {}).keys())
        info["workspaces"] = data.get("workspaces") if isinstance(data.get("workspaces"), list) else None
    elif path.endswith(("pyproject.toml", "Cargo.toml")):
        match = re.search(r"^\s*name\s*=\s*[\"']([^\"']+)", text, re.M)
        info["name"] = match.group(1) if match else None
        deps = re.findall(r"^\s*[\"']?([A-Za-z0-9_.-]+)(?:\[[^\]]*\])?\s*(?:[<>=~!^]|\"|=\s*\{|=\s*\")", text, re.M)
        deps = [d for d in deps if d not in {"name", "version", "description", "requires-python", "python",
                                             "edition", "license", "readme", "authors", "build-backend"}]
        scripts = re.search(r"^\[(?:project\.scripts|tool\.poetry\.scripts)\]\n((?:[^\[\n].*\n?)*)", text, re.M)
        if scripts:
            info["scripts"] = re.findall(r"^\s*([\w.-]+)\s*=", scripts.group(1), re.M)
    elif path.endswith("requirements.txt"):
        deps = [re.split(r"[<>=~!\[; ]", line.strip())[0] for line in text.splitlines()
                if line.strip() and not line.startswith(("#", "-"))]
    elif path.endswith("go.mod"):
        match = re.search(r"^module\s+(\S+)", text, re.M)
        info["name"] = match.group(1) if match else None
        deps = re.findall(r"^\s+([\w.-]+\.[\w./-]+)\s+v", text, re.M)
    info["dependency_count"] = len(deps)
    info["_deps"] = deps
    return {k: v for k, v in info.items() if v not in (None, [], "")}


def python_index(files):
    """Map dotted import names to files, starting only outside packages, so `models` alone never matches."""
    packages = {str(PurePosixPath(f).parent) for f in files if f.endswith("/__init__.py")}
    index = {}
    for f in files:
        if f.endswith(".py"):
            parts = PurePosixPath(f).with_suffix("").parts
            for start in range(len(parts)):
                if start and "/".join(parts[:start]) in packages:
                    break
                dotted = ".".join(p for p in parts[start:] if p != "__init__")
                if dotted:
                    index.setdefault(dotted, f)
    return index


def resolve_js(source, spec, fileset):
    base = PurePosixPath(source).parent
    target = os.path.normpath(str(base / spec)).replace(os.sep, "/")
    for candidate in (target, *(target + ext for ext in (".ts", ".tsx", ".js", ".jsx", ".mjs", ".vue", ".svelte")),
                      *(target + "/index" + ext for ext in (".ts", ".tsx", ".js", ".jsx"))):
        if candidate in fileset:
            return candidate
    return None


def scan(root, files, units, args):
    fileset = set(files)
    pyindex = python_index(files)
    gomod = {}
    js_packages = {}
    routes, envs, edges = [], {}, Counter()
    for f in files:
        if f.endswith("go.mod"):
            match = re.search(r"^module\s+(\S+)", read_text(root / f) or "", re.M)
            if match:
                parent = str(PurePosixPath(f).parent)
                gomod[match.group(1)] = "" if parent == "." else parent
        if f.endswith("package.json") and "/" in f:
            try:
                name = json.loads(read_text(root / f) or "{}").get("name")
            except ValueError:
                name = None
            if name:
                js_packages[name] = str(PurePosixPath(f).parent)
    scanned = 0
    for f in files:
        lang = language(f)
        if not lang or lang in NOT_CODE or ENV_FILE.search(f) or scanned >= args.max_files:
            continue
        text = read_text(root / f)
        if text is None:
            continue
        scanned += 1
        src_unit = unit_of(f, units)
        for pattern, only in ROUTE_PATTERNS:
            if len(routes) >= 400 or (only and not f.endswith(only)):
                continue
            for match in pattern.finditer(text):
                groups = match.groups()
                method, route = (groups[0], groups[1]) if len(groups) > 1 else ("", groups[0])
                line = text.count("\n", 0, match.start()) + 1
                routes.append({"method": method.upper(), "path": route or "/", "at": f"{f}:{line}"})
        for pattern in ENV_PATTERNS:
            for match in pattern.finditer(text):
                entry = envs.setdefault(match.group(1), {"count": 0, "first": None})
                entry["count"] += 1
                entry["first"] = entry["first"] or f"{f}:{text.count(chr(10), 0, match.start()) + 1}"
        targets = []
        if lang == "Python":
            for match in re.finditer(r"^\s*(?:from\s+(\.*[\w.]*)\s+import|import\s+([\w.]+))", text, re.M):
                name = match.group(1) or match.group(2)
                if name.startswith("."):
                    dots = len(name) - len(name.lstrip("."))
                    base = PurePosixPath(f).parents[dots - 1] if dots <= len(PurePosixPath(f).parents) else None
                    rest = name.lstrip(".").replace(".", "/")
                    if base is not None:
                        options = (f"{base}/{rest}.py", f"{base}/{rest}/__init__.py") if rest else ()
                        for candidate in (*options, f"{base}/__init__.py"):
                            if os.path.normpath(candidate) in fileset:
                                targets.append(os.path.normpath(candidate))
                                break
                else:
                    parts = name.split(".")
                    for n in range(len(parts), 0, -1):
                        if ".".join(parts[:n]) in pyindex:
                            targets.append(pyindex[".".join(parts[:n])])
                            break
        elif lang in ("JavaScript", "TypeScript", "Vue", "Svelte"):
            for match in re.finditer(r"(?:from\s*|import\s*\(\s*|require\(\s*|import\s+)[\"']([^\"']+)[\"']", text):
                spec = match.group(1)
                if spec.startswith("."):
                    hit = resolve_js(f, spec, fileset)
                    if hit:
                        targets.append(hit)
                else:
                    name = "/".join(spec.split("/")[:2]) if spec.startswith("@") else spec.split("/")[0]
                    if name in js_packages:
                        targets.append(js_packages[name] + "/package.json")
        elif lang == "Go":
            for match in re.finditer(r"\"([\w.-]+\.[\w./-]+)\"", text):
                for module, prefix in gomod.items():
                    if match.group(1).startswith(module + "/"):
                        rel = match.group(1)[len(module) + 1:]
                        targets.append(f"{prefix}/{rel}/x.go".lstrip("/"))
        for target in targets:
            dst_unit = unit_of(target, units)
            if dst_unit != src_unit:
                edges[(src_unit, dst_unit)] += 1
    return routes, envs, edges, scanned


def churn(root, since):
    log = git(root, "log", f"--since={since}", "--name-only", "--format=@@%ct")
    if log is None:
        return None
    files, commits, last = Counter(), 0, None
    for line in log.splitlines():
        if line.startswith("@@"):
            commits += 1
            last = last or int(line[2:])
        elif line.strip():
            files[line.strip()] += 1
    return {"since": since, "commits": commits,
            "last_commit": datetime.fromtimestamp(last, timezone.utc).date().isoformat() if last else None,
            "hot_files": [{"file": f, "commits": n} for f, n in files.most_common(15)]}


def inventory(root, args):
    files = list_files(root)
    langs, lines_by = Counter(), Counter()
    code_files, line_count = [], {}
    for f in files:
        lang = language(f)
        if not lang:
            continue
        langs[lang] += 1
        if lang in NOT_CODE or ENV_FILE.search(f):
            continue
        text = read_text(root / f)
        n = text.count("\n") + 1 if text else 0
        line_count[f] = n
        lines_by[lang] += n
        code_files.append(f)
    units = choose_units(code_files)
    modules = defaultdict(lambda: {"files": 0, "lines": 0, "tests": 0, "languages": Counter()})
    for f in code_files:
        m = modules[unit_of(f, units)]
        m["files"] += 1
        m["lines"] += line_count[f]
        m["tests"] += bool(TEST_PATH.search(f))
        m["languages"][language(f)] += line_count[f]
    manifests, deps = [], []
    for f in files:
        if PurePosixPath(f).name in MANIFESTS or re.search(r"(^|/)requirements[^/]*\.txt$", f):
            info = manifest_info(f, read_text(root / f) or "")
            deps += info.pop("_deps", [])
            manifests.append(info)
    deploy = []
    for f in files:
        for pattern, kind in DEPLOY:
            if pattern.search(f):
                deploy.append({"file": f, "kind": kind})
                break
        else:
            if f.endswith((".yaml", ".yml")) and not CI.search(f):
                kinds = sorted(set(K8S_KIND.findall(read_text(root / f) or "")))
                if kinds:
                    deploy.append({"file": f, "kind": "kubernetes " + ", ".join(kinds)})
    routes, envs, edges, scanned = scan(root, files, units, args)
    for f in files:
        if ENV_EXAMPLE.search(f):
            for name in re.findall(r"^\s*(?:export\s+)?([A-Z][A-Z0-9_]+)\s*=", read_text(root / f) or "", re.M):
                envs.setdefault(name, {"count": 0, "first": f})["count"] += 1
    integrations = defaultdict(set)
    for dep in deps:
        for kind, pattern in INTEGRATIONS:
            if pattern.match(dep):
                integrations[kind].add(dep)
    fan_in = Counter(b for (a, b) in edges)
    head = git(root, "rev-parse", "--short", "HEAD")
    return {
        "name": root.name,
        "commit": head.strip() if head else None,
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        "totals": {"files": len(files), "code_files": len(code_files), "code_lines": sum(lines_by.values()),
                   "test_files": sum(m["tests"] for m in modules.values()), "content_scanned": scanned},
        "languages": [{"language": k, "files": langs[k], "lines": lines_by.get(k, 0)}
                      for k, _ in sorted(langs.items(), key=lambda kv: -lines_by.get(kv[0], 0) or -kv[1])],
        "modules": [{"module": k, "files": v["files"], "lines": v["lines"], "tests": v["tests"],
                     "imported_by": fan_in.get(k, 0),
                     "main_language": v["languages"].most_common(1)[0][0] if v["languages"] else None}
                    for k, v in sorted(modules.items(), key=lambda kv: (-fan_in.get(kv[0], 0), -kv[1]["lines"]))],
        "manifests": manifests,
        "integrations": {k: sorted(v) for k, v in sorted(integrations.items())},
        "entry_points": [f for f in files if ENTRY.search(f) and not TEST_PATH.search(f)][:60],
        "routes": routes,
        "env_vars": [{"name": k, **v} for k, v in sorted(envs.items())],
        "deploy": deploy,
        "ci": [f for f in files if CI.search(f)],
        "build": [f for f in files if BUILD.search(f)],
        "docs": [f for f in files if DOCS.search(f)][:60],
        "data_model": [f for f in files if SCHEMA.search(f) and not TEST_PATH.search(f)][:80],
        "edges": [{"from": a, "to": b, "imports": n} for (a, b), n in edges.most_common(80)],
        "churn": churn(root, args.since),
        "limits": ["Routes, imports and environment names come from text patterns, not parsers; check them in code.",
                   f"Content scanned in at most {args.max_files} code files, each under {MAX_READ:,} bytes."],
    }


def summary(data):
    t = data["totals"]
    out = [f"# Inventory: {data['name']} at {data['commit'] or 'no git'}",
           f"{t['files']} files, {t['code_files']} code files, {t['code_lines']:,} code lines, "
           f"{t['test_files']} test files.", "", "## Languages (by lines)"]
    out += [f"- {l['language']}: " + (f"{l['lines']:,} lines in " if l["lines"] else "") + f"{l['files']} files"
            for l in data["languages"][:10]]
    out += ["", "## Modules (most imported first, then by lines)",
            "| Module | Imported by | Files | Lines | Tests | Language |", "|---|---|---|---|---|---|"]
    out += [f"| `{m['module']}` | {m['imported_by']} | {m['files']} | {m['lines']:,} | {m['tests']} | {m['main_language']} |"
            for m in data["modules"][:40]]
    sections = [("Manifests", [f"`{m['file']}` ({m['kind']}{', ' + m['name'] if m.get('name') else ''})"
                               for m in data["manifests"]]),
                ("Integrations", [f"{k}: {', '.join(v)}" for k, v in data["integrations"].items()]),
                ("Entry points", [f"`{e}`" for e in data["entry_points"][:20]]),
                ("Routes", [f"{r['method'] or 'ANY'} {r['path']} at `{r['at']}`" for r in data["routes"][:30]]),
                ("Environment variable names", [f"{e['name']} ({e['count']}, first at `{e['first']}`)"
                                                for e in data["env_vars"][:40]]),
                ("Deploy", [f"`{d['file']}` ({d['kind']})" for d in data["deploy"][:30]]),
                ("CI and build", [f"`{c}`" for c in data["ci"] + data["build"]]),
                ("Data model hints", [f"`{d}`" for d in data["data_model"][:30]]),
                ("Docs", [f"`{d}`" for d in data["docs"][:20]]),
                ("Module imports", [f"`{e['from']}` -> `{e['to']}` ({e['imports']})" for e in data["edges"][:30]])]
    for title, items in sections:
        if items:
            out += ["", f"## {title}"] + [f"- {i}" for i in items]
    if data["churn"]:
        c = data["churn"]
        out += ["", f"## Churn since {c['since']}: {c['commits']} commits, last {c['last_commit']}"]
        out += [f"- `{h['file']}`: {h['commits']}" for h in c["hot_files"][:10]]
    out += ["", "## Limits"] + [f"- {l}" for l in data["limits"]]
    return "\n".join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("--json", help="write the full inventory as JSON to this file")
    parser.add_argument("--since", default="6 months ago", help="window for churn (git log --since)")
    parser.add_argument("--max-files", type=int, default=20000, help="cap on code files whose content is scanned")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    if not root.is_dir():
        parser.error(f"{args.root} is not a directory")
    data = inventory(root, args)
    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(json.dumps(data, indent=1) + "\n")
    print(summary(data))
    return 0


if __name__ == "__main__":
    sys.exit(main())
