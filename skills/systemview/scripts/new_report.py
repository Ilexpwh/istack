#!/usr/bin/env python3
"""Start an HTML report from the shared shell and one section skeleton.

    python3 -I new_report.py --kind systemview --sections ../assets/systemview.html \
        --title "Acme system map" --out work/systemview-acme.html [--repo .] [--repo-url URL]

Fills the title, kind, date, subject, commit and repository web address, and leaves every {{...}}
for the writer. check_report.py fails while any remain. Python 3.10+, standard library only.
"""
from __future__ import annotations

import argparse
from datetime import date
import html
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
SHELL = HERE.parent / "assets" / "shell.html"
LABELS = {"systemview": "System map", "analyse": "Analysis", "research": "Research report", "plan": "Design proposal"}


def git(root, *args):
    try:
        result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def web_url(remote):
    """Turn a well-known remote into its https address, dropping any credentials. Unknown hosts give ""."""
    if not remote:
        return ""
    match = re.match(r"^(?:https?://(?:[^@/]+@)?|ssh://(?:[^@/]+@)?|[^@/\s]+@)"
                     r"(github\.com|gitlab\.com|bitbucket\.org)[:/](.+?)(?:\.git)?/?$", remote)
    return f"https://{match.group(1)}/{match.group(2)}" if match else ""


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--kind", required=True, choices=sorted(LABELS))
    parser.add_argument("--sections", required=True, help="section skeleton to place in the shell")
    parser.add_argument("--title", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--repo", default=".", help="repository the report is about (for commit and address)")
    parser.add_argument("--subject", help="what the report is about; defaults to the repository folder name")
    parser.add_argument("--repo-url", help="https address of the repository; detected for well-known hosts")
    parser.add_argument("--force", action="store_true", help="overwrite an existing file")
    args = parser.parse_args(argv)

    out = Path(args.out)
    if out.exists() and not args.force:
        parser.error(f"{out} exists; pass --force to overwrite it")
    repo = Path(args.repo).resolve()
    commit = git(repo, "rev-parse", "--short", "HEAD") or "no-commit"
    url = args.repo_url if args.repo_url is not None else web_url(git(repo, "remote", "get-url", "origin"))
    if url and not url.startswith("https://"):
        parser.error("--repo-url must start with https://")
    values = {
        "TITLE": args.title, "KIND": args.kind, "KIND_LABEL": LABELS[args.kind], "COMMIT": commit,
        "DATE": date.today().isoformat(), "SUBJECT": args.subject or repo.name, "REPO_URL": url,
    }
    page = SHELL.read_text()
    for key, value in values.items():
        page = page.replace("{{" + key + "}}", html.escape(value, quote=True))
    page = page.replace("{{SECTIONS}}", Path(args.sections).read_text().strip())
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page)
    left = len(re.findall(r"\{\{", page))
    print(f"wrote {out} ({args.kind}, commit {commit}); {left} placeholders to fill")
    if git(repo, "status", "--porcelain"):
        print("note: the working tree has uncommitted changes; say so in the Method section")
    return 0


if __name__ == "__main__":
    sys.exit(main())
