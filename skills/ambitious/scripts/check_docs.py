#!/usr/bin/env python3
"""Check the document set of an ambitious run. Stages are cumulative.

    python3 -I check_docs.py DOCS --stage brief
    python3 -I check_docs.py DOCS --stage plan [--root WORKSPACE --task TASK]
    python3 -I check_docs.py DOCS --stage done --root WORKSPACE --task TASK

brief: PRD.md opens with a Brief whose Done-means lines each carry a check and a numeric threshold, plus
guardrails, a budget, non-goals and the three piles, with no skeleton text left.
plan: RESEARCH.md, ARCHITECTURE.md and ROADMAP.md exist with their headings; requirement ids are unique and
each has an acceptance line with a Verify command; every requirement sits in exactly one milestone or under
Later with a decision; every milestone has an outcome, an exit check and a due date; no document holds
checkboxes or status; word budgets hold. With --task: the Done-means lines equal the ledger goal, and the
tracker has one row per milestone plus OUTCOME.
done: every requirement not under Later is named in an evidence record whose verdicts are all VERIFIED.

Exit 0 on PASS, 1 on FAIL. Python 3.10+, standard library only.
"""
from __future__ import annotations

import argparse
from datetime import date
import importlib.util
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
STAGES = ("brief", "plan", "done")
BUDGETS = {"PRD.md": 1200, "RESEARCH.md": 1200, "ARCHITECTURE.md": 1200, "ROADMAP.md": 700}
ADR_BUDGET, BRIEF_BUDGET = 300, 600
BRIEF_PARTS = ("Outcome", "Why", "Done means", "Guardrails", "Budget", "Non-goals", "Inputs", "Piles")
LABELS = {"Outcome": ("Stated", "10x", "Building"), "Guardrails": ("Tier", "Always", "Ask first", "Never"),
          "Budget": ("Appetite", "Limits", "Cut first"),
          "Piles": ("Real constraints", "Inherited steps dropped", "Missing checks")}
HEADINGS = {"RESEARCH.md": ("Questions", "Findings", "Reuse", "Not taking", "Sources"),
            "ARCHITECTURE.md": ("Context", "Components", "Contracts", "Key flows", "Test strategy", "Risks")}
ADR_HEADINGS = ("Context", "Decision", "Consequences")

FENCE = re.compile(r"^[ \t]*(`{3,}|~{3,})[^\n]*\n.*?^[ \t]*\1[ \t]*$", re.M | re.S)
COMMENT = re.compile(r"<!--.*?-->", re.S)
SLOT = re.compile(r"<[^<>\n]+>")
CJK = "぀-ヿ㐀-鿿가-힯"
AC_LINE = re.compile(r"^- (AC[1-9][0-9]*):[ \t]+(.+)$", re.M)
REQUIREMENT = re.compile(r"^### (R-\d{3}):[ \t]*(.*)$", re.M)
ACCEPTANCE = re.compile(r"^- (R-\d{3})\.\d+:[ \t]*(.+)$", re.M)
MILESTONE = re.compile(r"^## (M\d+):[ \t]*(.*)$", re.M)
EXIT_CHECK = re.compile(r"^- X-(\d+)\.\d+:[ \t]*(.+)$", re.M)
R_REF = re.compile(r"(?<![\w.-])R-\d{3}(?![\w-])")
CHECKBOX = re.compile(r"^[ \t]*[-*+] \[[ xX]\]", re.M)
ADR_NAME = re.compile(r"\d{4}-[a-z0-9][a-z0-9-]*\.md\Z")


def load_ledger():
    path = HERE.parents[1] / "ledger" / "scripts" / "ledger.py"
    spec = importlib.util.spec_from_file_location("istack_ledger", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def prose(text):
    """The text without fenced code and comments, so examples are never read as definitions."""
    return COMMENT.sub("", FENCE.sub("", text))


def part(text, name, level=2):
    """Body of the heading `name` at this level, up to the next heading of the same or a higher level."""
    marks = "#" * level
    match = re.search(rf"^{marks}[ \t]+{re.escape(name)}[ \t]*\n(.*?)(?=^#{{1,{level}}}[ \t]|\Z)", text,
                      re.M | re.S | re.I)
    return match.group(1) if match else None


def labelled(body, name, bullet=True):
    match = re.search(rf"^{'- ' if bullet else ''}{re.escape(name)}:[ \t]*(.*)$", body or "", re.M | re.I)
    return match.group(1).strip() if match else None


def words(text):
    text = prose(text)
    return len(re.findall(rf"[^\s{CJK}]+", text)) + len(re.findall(rf"[{CJK}]", text)) // 2


def slots(name):
    """Placeholder tokens of the shipped skeleton; a document passes only when none of them is left."""
    path = HERE.parent / "assets" / name
    return set(SLOT.findall(path.read_text(encoding="utf-8"))) if path.exists() else set()


def left_over(text, name):
    return sorted(token for token in slots(name) if token in text)


def squash(value):
    return " ".join(value.split())


class Check:
    def __init__(self, docs):
        self.docs = Path(docs)
        self.errors, self.warnings, self.texts = [], [], {}

    def read(self, name):
        if name not in self.texts:
            path = self.docs / name
            self.texts[name] = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else None
            if self.texts[name] is None:
                self.errors.append(f"{name}: missing")
        return self.texts[name]

    def budget(self, name, text, limit):
        count = words(text)
        if count > 2 * limit:
            self.errors.append(f"{name}: {count} words, more than twice its budget of {limit}; cut or split it")
        elif count > limit:
            self.warnings.append(f"{name}: {count} words, over its budget of {limit}")
        return count

    def brief(self):
        raw = self.read("PRD.md")
        if raw is None:
            return {}
        body = part(prose(raw), "Brief")
        if body is None:
            self.errors.append("PRD.md: no '## Brief' section")
            return {}
        for name in BRIEF_PARTS:
            section = part(body, name, 3)
            if section is None or not section.strip():
                self.errors.append(f"PRD.md Brief: '### {name}' is missing or empty")
                continue
            for label in LABELS.get(name, ()):
                if not labelled(section, label):
                    self.errors.append(f"PRD.md Brief, {name}: no '- {label}:' line with content")
        criteria = AC_LINE.findall(part(body, "Done means", 3) or "")
        ids = [key for key, _ in criteria]
        if not 3 <= len(criteria) <= 7:
            self.errors.append(f"PRD.md Brief: Done means has {len(criteria)} AC lines; write three to seven")
        if len(set(ids)) != len(ids):
            self.errors.append("PRD.md Brief: AC ids repeat")
        for key, line in criteria:
            check = re.search(r"\bcheck:[ \t]*([^;]+)", line, re.I)
            threshold = re.search(r"\bthreshold:[ \t]*(.+)$", line, re.I)
            if not check or not check.group(1).strip():
                self.errors.append(f"PRD.md Brief: {key} names no 'check:'")
            if not threshold or not re.search(r"\d", threshold.group(1)):
                self.errors.append(f"PRD.md Brief: {key} needs 'threshold:' with a number")
        if not re.search(r"^- \S", part(body, "Non-goals", 3) or "", re.M):
            self.errors.append("PRD.md Brief: Non-goals needs at least one line")
        start = raw.find("## Brief")
        end = raw.find("\n## ", start + 1)
        stale = left_over(raw[start:end if end > 0 else len(raw)], "PRD.md")
        if stale:
            self.errors.append(f"PRD.md Brief: skeleton text left, first: {stale[0]}")
        count = words(body)
        if count > 2 * BRIEF_BUDGET:
            self.errors.append(f"PRD.md Brief: {count} words, more than twice its budget of {BRIEF_BUDGET}")
        elif count > BRIEF_BUDGET:
            self.warnings.append(f"PRD.md Brief: {count} words, over its budget of {BRIEF_BUDGET}")
        return {key: squash(line) for key, line in criteria}

    def requirements(self):
        raw = self.read("PRD.md")
        if raw is None:
            return [], set()
        text = prose(raw)
        body = part(text, "Requirements") or ""
        found = REQUIREMENT.findall(body)
        ids = [key for key, _ in found]
        if not ids:
            self.errors.append("PRD.md: Requirements defines no '### R-001: name (Must)' heading")
        for key in sorted(set(k for k in ids if ids.count(k) > 1)):
            self.errors.append(f"PRD.md: {key} is defined more than once")
        for key, title in found:
            if not re.search(r"\((?:Must|Should)\)\s*$", title):
                self.errors.append(f"PRD.md: {key} needs a priority, (Must) or (Should), at the end of its heading")
        proven = {key for key, line in ACCEPTANCE.findall(body)
                  if re.search(r"\bVerify:[ \t]*\S", line)}
        for key in ids:
            if key not in proven:
                self.errors.append(f"PRD.md: {key} has no acceptance line with a 'Verify:' command")
        later = set()
        for line in (part(text, "Later") or "").splitlines():
            named = R_REF.findall(line)
            if named and not re.search(r"\bD\d+\b", line):
                self.errors.append(f"PRD.md Later: {named[0]} is deferred without a decision id such as (D4)")
            later.update(named)
        stale = left_over(raw, "PRD.md")
        if stale:
            self.errors.append(f"PRD.md: skeleton text left, first: {stale[0]}")
        self.budget("PRD.md", raw, BUDGETS["PRD.md"])
        return ids, later

    def roadmap(self, ids, later):
        raw = self.read("ROADMAP.md")
        if raw is None:
            return []
        text = prose(raw)
        marks = list(MILESTONE.finditer(text))
        names = [m.group(1) for m in marks]
        if len(names) < 2:
            self.errors.append("ROADMAP.md: needs M0 and at least one more milestone ('## M1: outcome')")
        if names and names[0] != "M0":
            self.errors.append("ROADMAP.md: the first milestone must be M0, the checks and the walking skeleton")
        if len(set(names)) != len(names):
            self.errors.append("ROADMAP.md: milestone ids repeat")
        if len(names) > 8:
            self.warnings.append(f"ROADMAP.md: {len(names)} milestones; three to seven is easier to verify")
        covered = {}
        for index, mark in enumerate(marks):
            name = mark.group(1)
            body = text[mark.end():marks[index + 1].start() if index + 1 < len(marks) else len(text)]
            for label in ("Outcome", "Cut first"):
                if not labelled(body, label, bullet=False):
                    self.errors.append(f"ROADMAP.md {name}: no '{label}:' line with content")
            checks = [line for number, line in EXIT_CHECK.findall(body) if number == name[1:]]
            if not any(len(line.split()) >= 3 for line in checks):
                self.errors.append(f"ROADMAP.md {name}: no exit check ('- X-{name[1:]}.1: command and threshold')")
            due = re.search(r"\bDue:[ \t]*(\S+)", body)
            try:
                if not due:
                    raise ValueError
                date.fromisoformat(due.group(1).rstrip("."))
            except ValueError:
                self.errors.append(f"ROADMAP.md {name}: needs 'Due:' with a date as YYYY-MM-DD")
            covers = labelled(body, "Covers", bullet=False)
            refs = R_REF.findall(covers or "")
            if covers is None or (not refs and name != "M0"):
                self.errors.append(f"ROADMAP.md {name}: 'Covers:' must name at least one requirement")
            for ref in refs:
                if ref not in ids:
                    self.errors.append(f"ROADMAP.md {name}: covers {ref}, which PRD.md does not define")
                covered.setdefault(ref, []).append(name)
            if re.search(r"^[ \t]*(?:[-*] )?Status:", body, re.M | re.I):
                self.errors.append(f"ROADMAP.md {name}: holds a Status line; status lives in the ledger tracker")
        for key in ids:
            homes = covered.get(key, [])
            if len(homes) > 1:
                self.errors.append(f"{key} is covered by {', '.join(homes)}; give it to exactly one milestone")
            elif not homes and key not in later:
                self.errors.append(f"{key} is in no milestone and not under Later with a decision")
            elif homes and key in later:
                self.errors.append(f"{key} is both in {homes[0]} and under Later")
        stale = left_over(raw, "ROADMAP.md")
        if stale:
            self.errors.append(f"ROADMAP.md: skeleton text left, first: {stale[0]}")
        self.budget("ROADMAP.md", raw, BUDGETS["ROADMAP.md"])
        return names

    def companions(self):
        for name, headings in HEADINGS.items():
            raw = self.read(name)
            if raw is None:
                continue
            text = prose(raw)
            missing = [h for h in headings if part(text, h) is None]
            if missing:
                self.errors.append(f"{name}: missing section(s): {', '.join(missing)}")
            self.budget(name, raw, BUDGETS[name])
        research = self.texts.get("RESEARCH.md")
        if research and not re.search(r"https?://\S+", research):
            self.errors.append("RESEARCH.md: cites no source link")
        folder = self.docs / "adr"
        for path in sorted(folder.glob("*.md")) if folder.is_dir() else []:
            label = f"adr/{path.name}"
            raw = path.read_text(encoding="utf-8", errors="replace")
            self.texts[label] = raw
            if not ADR_NAME.fullmatch(path.name):
                self.errors.append(f"{label}: name it NNNN-short-title.md")
            missing = [h for h in ADR_HEADINGS if part(prose(raw), h) is None]
            if missing or not re.search(r"^Status:[ \t]*\S", raw, re.M | re.I):
                self.errors.append(f"{label}: needs a 'Status:' line and the sections "
                                   f"{', '.join(ADR_HEADINGS)}")
            self.budget(label, raw, ADR_BUDGET)
        for name, raw in self.texts.items():
            if raw and CHECKBOX.search(prose(raw)):
                self.errors.append(f"{name}: holds checkboxes; tasks and status live in the ledger tracker")

    def against_ledger(self, ledger, root, task, criteria, milestones):
        goal = ledger.load_goal(root, task)[0]
        wanted = {key: squash(line) for key, line in AC_LINE.findall(ledger.section(goal, "Acceptance criteria"))}
        if wanted != criteria:
            differ = sorted(set(wanted) ^ set(criteria)) or sorted(k for k in wanted if wanted[k] != criteria[k])
            self.errors.append(f"PRD.md Brief: Done means differs from the ledger goal at {', '.join(differ)}; "
                               "the goal wins, so copy its AC lines word for word or revise the goal")
        rows = ledger.run_counts(root, task)[0] if ledger.has_run(root, task) else {}
        absent = [name for name in milestones + ["OUTCOME"] if name not in rows]
        if absent:
            self.errors.append(f"tracker: no row for {', '.join(absent)}; add each with `track --id`")

    def proven(self, ledger, root, task, ids, later):
        folder = ledger.run_dir(root, task) / "evidence"
        seen = set()
        for path in sorted(folder.glob("*.md")) if folder.is_dir() else []:
            if ledger.evidence_record(root, task, f"evidence/{path.name}") is None:
                seen.update(R_REF.findall(path.read_text(encoding="utf-8", errors="replace")))
        for key in ids:
            if key not in later and key not in seen:
                self.errors.append(f"{key} is named in no VERIFIED evidence record; prove it, or move it to "
                                   "Later in PRD.md with its decision id")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("docs", help="folder that holds PRD.md and, from the plan stage, the other documents")
    parser.add_argument("--stage", choices=STAGES, required=True)
    parser.add_argument("--root", default=".", help="workspace that holds the ledger (with --task)")
    parser.add_argument("--task", help="ledger task; compares the documents with the goal and the tracker")
    args = parser.parse_args(argv)
    check = Check(args.docs)
    stage = STAGES.index(args.stage)
    if args.stage == "done" and not args.task:
        parser.error("--stage done needs --task")

    criteria = check.brief()
    ids, later, milestones = [], set(), []
    if stage >= 1:
        ids, later = check.requirements()
        milestones = check.roadmap(ids, later)
        check.companions()
    if stage >= 1 and args.task:
        ledger = load_ledger()
        try:
            root = ledger.project_root(args.root)
            task = ledger.slug(args.task)
            check.against_ledger(ledger, root, task, criteria, milestones)
            if stage >= 2:
                check.proven(ledger, root, task, ids, later)
        except (ledger.LedgerError, OSError, ValueError, KeyError) as exc:
            check.errors.append(f"ledger: {exc}")

    total = sum(words(text) for text in check.texts.values() if text)
    if check.errors:
        print(f"FAIL {args.stage}: {check.docs}")
        for number, line in enumerate(check.errors, 1):
            print(f"  {number}. {line}")
    else:
        print(f"PASS {args.stage}: {check.docs} ({len(criteria)} AC, {len(ids)} requirements, "
              f"{len(milestones)} milestones, {total} words)")
    for line in check.warnings:
        print(f"  warning: {line}")
    return 1 if check.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
