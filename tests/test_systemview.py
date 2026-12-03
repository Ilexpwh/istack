"""systemview scripts: inventory of a codebase, report scaffolding, and the report check."""
import importlib.util
import io
import json
import re
from contextlib import redirect_stdout
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/systemview/scripts"


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


inventory = load("inventory")
new_report = load("new_report")
check_report = load("check_report")

TOKEN = "ghp_" + "Qx7" * 12  # assembled at runtime; no secret-shaped literal in the repository


def run(module, *args):
    out = io.StringIO()
    with redirect_stdout(out):
        code = module.main(list(args))
    return code, out.getvalue()


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "shop"
        files = {
            "api/app/__init__.py": "",
            "api/app/main.py": "from fastapi import FastAPI\nfrom app.orders import service\nimport os\n"
                               "app = FastAPI()\nDB = os.environ['DATABASE_URL']\n\n"
                               "@app.post('/orders')\ndef create():\n    return service.create()\n",
            "api/app/orders/__init__.py": "",
            "api/app/orders/service.py": "from ..models import Order\n\ndef create():\n    return Order()\n",
            "api/app/models.py": "class Order:\n    pass\n",
            "api/tests/test_orders.py": "from app.orders import service\n\ndef test_ok():\n    assert service\n",
            "api/pyproject.toml": "[project]\nname = \"shop-api\"\ndependencies = [\"fastapi>=0.110\", \"stripe>=8\"]\n",
            "web/src/index.ts": "import { get } from './client'\nconst key = process.env.STRIPE_PUBLIC_KEY\nget('/x')\n",
            "web/src/client.ts": "export function get(p: string) { return fetch(p) }\n",
            "web/package.json": json.dumps({"name": "shop-web", "scripts": {"dev": "vite"},
                                            "dependencies": {"stripe": "1", "react": "18"}}),
            "Dockerfile": "FROM python:3.12\n",
            ".github/workflows/ci.yml": "on: push\n",
            ".env": f"GITHUB_TOKEN={TOKEN}\n",
            ".env.example": "DATABASE_URL=\nSTRIPE_PUBLIC_KEY=\n",
            "README.md": "# Shop\n",
        }
        for name, text in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)

    def tearDown(self):
        self.tmp.cleanup()

    def scan(self):
        out = Path(self.tmp.name) / "inv.json"
        code, summary = run(inventory, str(self.root), "--json", str(out))
        self.assertEqual(code, 0)
        return json.loads(out.read_text()), summary

    def test_modules_routes_envs_and_integrations(self):
        data, summary = self.scan()
        modules = {m["module"] for m in data["modules"]}
        self.assertTrue({"api/app", "api/tests", "web"} <= modules, modules)  # api holds most code, so it opens
        self.assertIn({"method": "POST", "path": "/orders", "at": "api/app/main.py:7"}, data["routes"])
        names = {e["name"] for e in data["env_vars"]}
        self.assertTrue({"DATABASE_URL", "STRIPE_PUBLIC_KEY"} <= names, names)
        self.assertIn("stripe", data["integrations"].get("payments", []))
        self.assertIn("api/app/main.py", data["entry_points"])
        self.assertTrue(any(d["kind"] == "container image" for d in data["deploy"]))
        self.assertEqual(data["ci"], [".github/workflows/ci.yml"])
        self.assertIn("## Modules", summary)

    def test_never_reads_env_values(self):
        data, summary = self.scan()
        blob = json.dumps(data) + summary
        self.assertNotIn(TOKEN, blob)
        self.assertNotIn("GITHUB_TOKEN", {e["name"] for e in data["env_vars"]})

    def test_imports_between_modules(self):
        data, _ = self.scan()
        self.assertIn({"from": "api/tests", "to": "api/app", "imports": 1}, data["edges"])
        self.assertEqual(next(m for m in data["modules"] if m["module"] == "api/app")["imported_by"], 1)
        self.assertGreaterEqual(data["totals"]["test_files"], 1)


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.repo = self.dir / "repo"
        (self.repo / "src").mkdir(parents=True)
        (self.repo / "src/app.py").write_text("line\n" * 20)
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        subprocess.run(["git", "-C", str(self.repo), "add", "."], check=True)
        subprocess.run(["git", "-C", str(self.repo), "-c", "user.name=t", "-c", "user.email=t@example.com",
                        "commit", "-qm", "init"], check=True)

    def tearDown(self):
        self.tmp.cleanup()

    def page(self, sections, kind="analyse"):
        fragment = self.dir / "sections.html"
        fragment.write_text(sections)
        out = self.dir / "report.html"
        code, text = run(new_report, "--kind", kind, "--sections", str(fragment), "--title", "T",
                         "--out", str(out), "--repo", str(self.repo), "--force")
        self.assertEqual(code, 0, text)
        out.write_text(re.sub(r"\{\{(LEDE|CHIPS)[^}]*\}\}", "filled", out.read_text()))
        return out

    def check(self, path):
        return run(check_report, str(path), "--repo", str(self.repo))

    @staticmethod
    def sections(ids, body=""):
        return "\n".join(f'<section id="{i}"><h2>{i}</h2>{body if n == 0 else ""}</section>'
                         for n, i in enumerate(ids))

    def test_shipped_skeletons_fail_until_filled(self):
        kinds = {"systemview": ROOT / "skills/systemview/assets/systemview.html"}
        kinds.update({k: ROOT / f"skills/techreport/assets/{k}.html" for k in ("analyse", "research", "plan")})
        for kind, fragment in kinds.items():
            for section in check_report.REQUIRED[kind]:
                self.assertIn(f'id="{section}"', fragment.read_text(), f"{fragment.name} lacks {section}")
            out = self.dir / f"{kind}.html"
            run(new_report, "--kind", kind, "--sections", str(fragment), "--title", "T", "--out", str(out),
                "--repo", str(self.repo), "--force")
            code, text = self.check(out)
            self.assertEqual(code, 1)
            self.assertIn("placeholders left", text)
            self.assertNotIn("missing sections", text)

    def test_filled_report_passes(self):
        body = ('<p>Answer <code class="ref">src/app.py:3-5</code> <span class="tag verified">verified</span></p>'
                '<figure><div class="frame"><pre class="mermaid">flowchart LR\n  a["api"] -- "call" --> b["db"]\n'
                '</pre></div><figcaption>Fig</figcaption></figure><a href="#context">context</a>')
        code, text = self.check(self.page(self.sections(check_report.REQUIRED["analyse"], body)))
        self.assertEqual(code, 0, text)
        self.assertIn("PASS", text)

    def test_catches_bad_refs_order_secrets_paths_and_big_diagrams(self):
        nodes = "\n".join(f"  n{i} --> n{i + 1}" for i in range(20))
        body = ('<code class="ref">src/missing.py:3</code><code class="ref">src/app.py:99</code>'
                f'<pre class="mermaid">flowchart TD\n{nodes}\n</pre><p>{TOKEN}</p>'
                '<p>/Users/someone/project/x.py</p><script src="https://cdn.example.com/x.js"></script>'
                '<a href="#nowhere">x</a>')
        ids = list(reversed(check_report.REQUIRED["analyse"]))
        code, text = self.check(self.page(self.sections(ids, body)))
        self.assertEqual(code, 1)
        for expected in ("out of order", "no such path", "line out of range", "nodes", "secret-shaped",
                         "absolute local paths", "outside the allowed hosts", "missing ids"):
            self.assertIn(expected, text)

    def test_diagram_sizes(self):
        self.assertEqual(check_report.diagram_size('flowchart LR\n  a["x y"] -- "z" --> b[(db)]\n  b --> c'), 3)
        self.assertEqual(check_report.diagram_size("sequenceDiagram\n  participant A\n  A->>B: hi\n  B-->>C: ok"), 3)
        self.assertEqual(check_report.diagram_size("erDiagram\n  CUSTOMER ||--o{ ORDER : places"), 2)

    def test_web_url_drops_credentials_and_unknown_hosts(self):
        self.assertEqual(new_report.web_url("git@github.com:acme/shop.git"), "https://github.com/acme/shop")
        self.assertEqual(new_report.web_url("https://user:" + "pw123" + "@gitlab.com/acme/shop.git"),
                         "https://gitlab.com/acme/shop")
        self.assertEqual(new_report.web_url("git@my-alias:acme/shop.git"), "")


if __name__ == "__main__":
    unittest.main()
