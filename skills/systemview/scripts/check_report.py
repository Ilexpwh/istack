#!/usr/bin/env python3
"""Check an HTML report from systemview or techreport before it is handed over.

    python3 -I check_report.py REPORT.html [--repo ROOT]

Fails on: placeholders left, required sections missing or out of order, code references that do not
exist at --repo, diagrams over 15 nodes, broken in-page links, secrets, absolute local paths, and
resources loaded from anywhere but the allowed hosts. Warns on: missing captions, a long opening
section, few code references, no claim marked verified, inferred or unverified. Exit 1 on failure.
Python 3.10+, standard library only.
"""
from __future__ import annotations

import argparse
import importlib.util
from html.parser import HTMLParser
from pathlib import Path
import re
import subprocess
import sys

REQUIRED = {
    "systemview": ["overview", "map", "features", "modules", "flows", "data", "operations", "risks", "sources"],
    "analyse": ["verdict", "context", "findings", "plan", "decisions", "sources"],
    "research": ["verdict", "comparison", "candidates", "plan", "sources"],
    "plan": ["verdict", "context", "options", "design", "rollout", "risks", "decisions", "sources"],
}
MAX_NODES = 15
OPENING_WORDS = 250
ALLOWED = ("https://cdn.jsdelivr.net/npm/mermaid@", "https://fonts.googleapis.com/", "https://fonts.gstatic.com/")
LOCAL_PATH = re.compile(r"/(?:Users|home)/[A-Za-z0-9._-]+/|\b[A-Z]:\\(?:Users)\\")
REF = re.compile(r"^([^\s:]+?)/?(?::(\d+)(?:-(\d+))?)?$")
KEYWORDS = {"flowchart", "graph", "subgraph", "end", "classDef", "class", "style", "linkStyle", "click",
            "direction", "LR", "RL", "TB", "TD", "BT"}


def load_guard():
    path = Path(__file__).resolve().parents[2] / "istack-mode" / "scripts" / "guard.py"
    if not path.exists():
        return None
    spec = importlib.util.spec_from_file_location("istack_guard", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lang = self.kind = self.commit = None
        self.sections, self.ids, self.anchors, self.resources = [], set(), [], []
        self.refs, self.mermaid, self.tags, self.svgs = [], [], [], []
        self.figures = []  # [has caption, has diagram]
        self.opening = []
        self._stack, self._capture, self._in_section = [], None, 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = (a.get("class") or "").split()
        if a.get("id"):
            self.ids.add(a["id"])
        if tag == "html":
            self.lang = a.get("lang")
        elif tag == "body":
            self.kind, self.commit = a.get("data-kind"), a.get("data-commit")
        elif tag == "section" and a.get("id"):
            self.sections.append(a["id"])
        elif tag == "a" and (a.get("href") or "").startswith("#") and len(a["href"]) > 1:
            self.anchors.append(a["href"][1:])
        if tag in ("script", "img", "iframe", "audio", "video", "source", "embed") and a.get("src"):
            self.resources.append(a["src"])
        if tag == "link" and a.get("href") and (a.get("rel") or "") != "canonical":
            self.resources.append(a["href"])
        if tag == "figure":
            self.figures.append([False, False])
        if tag == "figcaption" and self.figures:
            self.figures[-1][0] = True
        if tag == "svg":
            self.svgs.append(bool(a.get("aria-label") or a.get("aria-labelledby")) and a.get("role") == "img")
            if self.figures:
                self.figures[-1][1] = True
        if tag == "pre" and "mermaid" in classes:
            self._capture = ("mermaid", [])
            if self.figures:
                self.figures[-1][1] = True
        elif tag == "code" and "ref" in classes:
            self._capture = ("ref", [])
        if tag == "span" and "tag" in classes:
            self.tags += [c for c in classes if c in ("verified", "inferred", "unverified")]
        if tag == "section":
            self._in_section += 1
        self._stack.append(tag)

    def handle_endtag(self, tag):
        if self._capture and ((tag == "pre" and self._capture[0] == "mermaid") or
                              (tag == "code" and self._capture[0] == "ref")):
            kind, parts = self._capture
            (self.mermaid if kind == "mermaid" else self.refs).append("".join(parts).strip())
            self._capture = None
        if tag == "section":
            self._in_section -= 1
        if self._stack and self._stack[-1] == tag:
            self._stack.pop()

    def handle_data(self, data):
        if self._capture:
            self._capture[1].append(data)
        if self._in_section and len(self.sections) == 1 and not (self._stack and self._stack[-1] == "script"):
            self.opening.append(data)


def diagram_size(source):
    """Approximate count of nodes, participants or entities in one mermaid diagram."""
    lines = [l.strip() for l in source.splitlines() if l.strip() and not l.strip().startswith("%%")]
    if not lines:
        return 0
    kind = lines[0].split()[0]
    body = "\n".join(lines[1:])
    if kind == "sequenceDiagram":
        names = set(re.findall(r"^(?:participant|actor)\s+([^\s]+)", body, re.M))
        for a, b in re.findall(r"^([^\s:-]+)\s*-[-)x>]+[+-]?\s*([^\s:]+)\s*:", body, re.M):
            names |= {a, b}
        return len(names)
    if kind == "erDiagram":
        names = set(re.findall(r"^([A-Za-z_][\w-]*)\s*\{", body, re.M))
        for a, b in re.findall(r"^([A-Za-z_][\w-]*)\s*[|}o]{2}[-.]{2}[|{o]{2}\s*([A-Za-z_][\w-]*)", body, re.M):
            names |= {a, b}
        return len(names)
    if kind.startswith("stateDiagram"):
        names = set()
        for a, b in re.findall(r"^(\[\*\]|[\w-]+)\s*-->\s*(\[\*\]|[\w-]+)", body, re.M):
            names |= {a, b}
        return len(names - {"[*]"})
    if kind not in ("flowchart", "graph"):
        return 0
    text = re.sub(r'"[^"]*"', "", body)
    text = re.sub(r"\|[^|]*\|", "", text)
    text = re.sub(r"--\s[^\n]*?\s-->|-\.\s[^\n]*?\s\.->|==\s[^\n]*?\s==>", "-->", text)
    text = re.sub(r"\[\[[^\]]*\]\]|\[\([^)]*\)\]|\(\([^)]*\)\)|\(\[[^\]]*\]\)|\[[^\]]*\]|\([^)]*\)|\{[^}]*\}|>[^\]\n]*\]", "", text)
    names = set()
    for line in text.splitlines():
        words = line.split()
        if not words or words[0] in KEYWORDS:
            continue
        names |= {w for w in re.findall(r"[A-Za-z_][\w-]*", line) if w not in KEYWORDS and not w.startswith("-")}
    return len(names)


def check_ref(ref, repo):
    if ref.startswith(("http://", "https://", "#")):
        return None
    match = REF.match(ref)
    if not match:
        return f"not a path or path:line: {ref!r}"
    path = (repo / match.group(1)).resolve()
    if repo not in path.parents and path != repo:
        return f"outside the repository: {ref}"
    if not path.exists():
        return f"no such path: {ref}"
    if match.group(2):
        if not path.is_file():
            return f"line given for a folder: {ref}"
        count = len(path.read_bytes().splitlines())
        last = int(match.group(3) or match.group(2))
        if int(match.group(2)) < 1 or last > count:
            return f"line out of range ({count} lines): {ref}"
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("report")
    parser.add_argument("--repo", help="repository root to resolve code references against")
    args = parser.parse_args(argv)
    raw = Path(args.report).read_text(encoding="utf-8", errors="replace")
    page = Page()
    page.feed(raw)
    errors, warnings = [], []

    left = re.findall(r"\{\{[^}]{0,60}", raw)
    if left:
        errors.append(f"{len(left)} placeholders left, first: {left[0]}}}}}")
    required = REQUIRED.get(page.kind or "")
    if not required:
        errors.append(f"<body data-kind> must be one of {', '.join(REQUIRED)}; found {page.kind!r}")
    else:
        missing = [s for s in required if s not in page.sections]
        if missing:
            errors.append(f"missing sections for {page.kind}: {', '.join(missing)}")
        order = [s for s in page.sections if s in required]
        if not missing and order != required:
            errors.append(f"sections out of order: {', '.join(order)}; expected {', '.join(required)}")
        if page.sections and page.sections[0] != required[0]:
            errors.append(f"the first section must be '{required[0]}'")
    if len(set(page.sections)) != len(page.sections):
        errors.append("duplicate section ids")
    broken = sorted(set(a for a in page.anchors if a not in page.ids))
    if broken:
        errors.append(f"links to missing ids: {', '.join(broken[:10])}")
    outside = sorted(set(r for r in page.resources if not r.startswith(ALLOWED) and not r.startswith("data:")))
    if outside:
        errors.append(f"loads resources from outside the allowed hosts: {', '.join(outside[:5])}")
    for i, source in enumerate(page.mermaid, 1):
        size = diagram_size(source)
        if size > MAX_NODES:
            errors.append(f"diagram {i} has about {size} nodes; split it (at most {MAX_NODES})")
    guard = load_guard()
    secrets = guard.find_secrets(raw, include_weak=False) if guard else []
    if secrets:
        errors.append(f"secret-shaped text: {', '.join(sorted(set(secrets)))}")
    local = sorted(set(LOCAL_PATH.findall(raw)))
    if local:
        errors.append(f"absolute local paths: {', '.join(local[:5])}; use paths relative to the repository")

    if args.repo:
        repo = Path(args.repo).resolve()
        bad = [problem for ref in page.refs if (problem := check_ref(ref, repo))]
        if bad:
            errors.append(f"{len(bad)} of {len(page.refs)} code references fail: " + "; ".join(bad[:8]))
        head = subprocess.run(["git", "-C", str(repo), "rev-parse", "--short", "HEAD"], capture_output=True,
                              text=True).stdout.strip()
        if head and page.commit and page.commit != "no-commit" and not head.startswith(page.commit[:7]):
            warnings.append(f"report is pinned to {page.commit} but the repository is at {head}")
    elif page.refs:
        warnings.append("code references not checked; pass --repo")

    if not page.lang:
        warnings.append("<html> has no lang")
    uncaptioned = sum(1 for caption, diagram in page.figures if diagram and not caption)
    if uncaptioned:
        warnings.append(f"{uncaptioned} diagrams without a figcaption")
    if page.svgs.count(False):
        warnings.append(f"{page.svgs.count(False)} inline SVGs without role=img and an aria-label")
    words = len(" ".join(page.opening).split())
    if words > OPENING_WORDS:
        warnings.append(f"the opening section has {words} words; the bottom line should fit in {OPENING_WORDS}")
    if page.kind == "systemview" and len(page.refs) < 15:
        warnings.append(f"only {len(page.refs)} code references; a system map should point at the code")
    if not page.tags:
        warnings.append("no claim is tagged verified, inferred or unverified")
    if len(raw) > 400_000:
        warnings.append(f"page is {len(raw) // 1000} KB; split it or cut repeated data")

    tags = {t: page.tags.count(t) for t in ("verified", "inferred", "unverified")}
    print(f"{'FAIL' if errors else 'PASS'} {args.report}: kind {page.kind}, {len(page.sections)} sections, "
          f"{len(page.refs)} code refs, {len(page.mermaid)} diagrams, tags {tags}, {len(raw) // 1000} KB")
    for e in errors:
        print(f"  error: {e}")
    for w in warnings:
        print(f"  warning: {w}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
