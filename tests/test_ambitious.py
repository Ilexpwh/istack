"""The ambitious skill's document checker, and the ledger gates it relies on for the milestone ladder."""
from contextlib import redirect_stderr, redirect_stdout
import importlib.util
import io
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/ambitious"
sys.path.insert(0, str(ROOT / "skills/ledger/scripts"))
import ledger


def load(name):
    spec = importlib.util.spec_from_file_location(name, SKILL / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check_docs = load("check_docs")

ACS = ("- AC1: A saved page is searchable on the local service; check: `make smoke`; threshold: within 60 s, 20 of 20 runs\n"
       "- AC2: The right page is in the top 3; check: `make relevance`; threshold: 40 of 50 labelled questions\n"
       "- AC3: No page is lost when the process is killed mid-save; check: `make crash`; threshold: 0 lost in 100 kills\n")
PRD = f"""# PRD: Bookmark search

## Brief
Frozen once the charter is agreed.

### Outcome
- Stated: save links and search them
- 10x: every page ever saved, found by what it was about
- Building: 10,000 pages, found by meaning within a minute of saving

### Why
For one reader who saves more than they can remember. The goal beyond the goal is trusting the archive.

### Done means
{ACS}
### Guardrails
- Tier: T1, local only (you)
- Always: edit, test and commit locally
- Ask first: adding a paid service
- Never: push, or send saved pages anywhere

### Budget
- Appetite: five days; Milestone 0 due 2027-01-10
- Limits: three workers per wave, inventory 4, keep going off
- Cut first: the browser extension, then tags

### Non-goals
- Sharing or multi-user accounts

### Inputs
- Three open-source bookmark projects named by the user

### Piles
- Real constraints: a key for the embedding service
- Inherited steps dropped: sign-in before anything else, because there is one user
- Missing checks: no labelled questions and no fixed corpus

## Problem and users
Saved links are found only by title today. The R2 bucket and the C4 diagram are ordinary words here.

## Glossary
- page: one saved link with its fetched text

## Requirements
### R-001: Save a page (Must)
When a link is saved, the service shall fetch, store and index its text.
- R-001.1: The page is returned by an exact-title search. Verify: `make smoke` gives exit 0
Serves: AC1

### R-002: Find by meaning (Must)
When a question is asked, the service shall rank pages by meaning.
- R-002.1: The answer page is in the top 3. Verify: `make relevance` gives 40 of 50
Serves: AC2

### R-003: Tags (Should)
Where tags are enabled, the service shall filter results by tag.
- R-003.1: A tag filter narrows the result list. Verify: `make tags` gives exit 0
Serves: AC2

## Later
- R-003: waits for the first two milestones (D4)

## Open questions
- None.

## Changes
- None yet.
"""
ROADMAP = """# Roadmap: Bookmark search

## Order and why
Checks first, then saving, then meaning. Relevance is the riskiest part, so it comes right after the skeleton.

## M0: Checks and walking skeleton
Outcome: save and exact-title search through the real CLI, plus one check per AC
Covers: none
Exit checks:
- X-0.1: `make smoke` passes three times in a row on the local service
- X-0.2: every AC check exists and fails for the right reason: `make checks`
Appetite: 1 day. Due: 2027-01-10
Cut first: the crash check's kill matrix

## M1: Saved pages are searchable
Outcome: a saved page is found by its title within a minute
Covers: R-001
Exit checks:
- X-1.1: `make smoke` gives 20 of 20 under 60 s on the local service
Appetite: 2 days. Due: 2027-01-12
Cut first: retry on fetch errors

## M2: Found by meaning
Outcome: the right page is in the top 3 for most questions
Covers: R-002
Exit checks:
- X-2.1: `make relevance` gives 40 of 50
Appetite: 2 days. Due: 2027-01-14
Cut first: re-ranking
"""
RESEARCH = """# Research

## Questions
1. Who has built this, and how do they check relevance?

## Findings
- F-1: Labelled question sets are the usual relevance check (https://example.com/eval, 2026-11-02). verified

## Reuse
| Need | Candidate | Verdict | Ring |
|---|---|---|---|
| Full-text index | SQLite FTS5 | adopt | adopt |

## Not taking
- A hosted vector database: one user does not need it.

## Sources
- https://example.com/eval
"""
ARCHITECTURE = """# Architecture

## Context
One CLI, one local service, one SQLite file.

## Components
- fetcher: owns fetched text. A `Map<string, Page>` cache is fine to mention.

## Contracts
### C-1: save(url) -> PageId

## Key flows
Save: CLI, fetcher, store, index (R-001).

## Test strategy
Smoke, relevance and crash checks run from make.

## Risks
- Embedding cost.
"""
ADR = "# 0001. Use SQLite\n\nStatus: accepted\n\n## Context\nOne user.\n\n## Decision\nSQLite.\n\n## Consequences\nNo server.\n"
GOAL = f"# Goal\n## Objective\nBookmark search.\n## Constraints\n- Tier T1.\n- Playbook: ambitious\n## Acceptance criteria\n{ACS}"
VERIFIED = ("| Claim | {claim} |\n| Target | local, commit 1a2b3c4 |\n| Treatment | passed 3 of 3 runs |\n"
            "| Verdict | VERIFIED |\n| Checked at | 2026-12-07 10:15 UTC |\n\n```\nmake smoke\n```\n")


def run(*args):
    out = io.StringIO()
    with redirect_stdout(out):
        code = check_docs.main([str(a) for a in args])
    return code, out.getvalue()


class CheckDocsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="ambitious tests ")
        self.root = Path(self.tmp.name).resolve()
        self.docs = self.root / "docs"
        self.write(**{"PRD.md": PRD, "ROADMAP.md": ROADMAP, "RESEARCH.md": RESEARCH,
                      "ARCHITECTURE.md": ARCHITECTURE, "adr/0001-use-sqlite.md": ADR})

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, **files):
        for name, text in files.items():
            path = self.docs / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")

    def ledger_task(self):
        ledger.initialize(self.root, "bookmarks", GOAL)
        previous = None
        for name in ("M0", "M1", "M2", "OUTCOME"):
            ledger.track(self.root, "bookmarks", name, title=name, blocked_by=previous or "")
            previous = name
        return ("--root", self.root, "--task", "bookmarks")

    def test_filled_project_passes_brief_and_plan(self):
        for stage in ("brief", "plan"):
            code, out = run(self.docs, "--stage", stage)
            self.assertEqual(code, 0, out)
            self.assertIn(f"PASS {stage}", out)
        self.assertIn("3 AC, 3 requirements, 3 milestones", out)

    def test_shipped_skeletons_fail_until_filled(self):
        for name in ("PRD.md", "ROADMAP.md"):
            self.write(**{name: (SKILL / "assets" / name).read_text()})
            code, out = run(self.docs, "--stage", "plan")
            self.assertEqual(code, 1)
            self.assertIn(f"{name}: skeleton text left", out)
        self.write(**{"PRD.md": (SKILL / "assets/PRD.md").read_text()})
        self.assertIn("PRD.md Brief: skeleton text left", run(self.docs, "--stage", "brief")[1])

    def test_assets_use_angle_placeholders_only(self):
        for path in (SKILL / "assets").iterdir():
            text = path.read_text()
            self.assertNotIn("{{", text, path.name)
            self.assertNotIn("${", text, path.name)
            self.assertTrue(check_docs.SLOT.search(text), path.name)

    def test_brief_gate_catches_each_gap(self):
        faults = {
            "names no 'check:'": PRD.replace("; check: `make smoke`", ""),
            "needs 'threshold:' with a number": PRD.replace("threshold: 40 of 50 labelled questions", "threshold: good"),
            "write three to seven": PRD.replace(ACS, ACS.splitlines()[0] + "\n"),
            "Guardrails: no '- Never:' line": PRD.replace("- Never: push, or send saved pages anywhere\n", ""),
            "'### Budget' is missing": PRD.replace("### Budget\n", "### Money\n"),
            "Non-goals needs at least one line": PRD.replace("- Sharing or multi-user accounts\n", "None\n"),
            "Piles: no '- Missing checks:' line": PRD.replace("- Missing checks: no labelled questions and no fixed corpus\n", ""),
        }
        for message, text in faults.items():
            with self.subTest(message):
                self.write(**{"PRD.md": text})
                code, out = run(self.docs, "--stage", "brief")
                self.assertEqual(code, 1, out)
                self.assertIn(message, out)

    def test_plan_gate_catches_traceability_gaps(self):
        faults = {
            "R-001 is defined more than once": ("PRD.md", PRD.replace("### R-002: Find by meaning", "### R-001: Find by meaning")),
            "R-002 has no acceptance line": ("PRD.md", PRD.replace("Verify: `make relevance` gives 40 of 50", "It feels right")),
            "needs a priority": ("PRD.md", PRD.replace("Save a page (Must)", "Save a page")),
            "deferred without a decision id": ("PRD.md", PRD.replace(" (D4)", "")),
            "R-002 is in no milestone": ("ROADMAP.md", ROADMAP.replace("Covers: R-002", "Covers: R-001")),
            "R-001 is covered by M1, M2": ("ROADMAP.md", ROADMAP.replace("Covers: R-002", "Covers: R-001, R-002")),
            "covers R-009, which PRD.md does not define": ("ROADMAP.md", ROADMAP.replace("Covers: R-002", "Covers: R-002, R-009")),
            "M2: no exit check": ("ROADMAP.md", ROADMAP.replace("- X-2.1: `make relevance` gives 40 of 50\n", "")),
            "M1: needs 'Due:'": ("ROADMAP.md", ROADMAP.replace("Due: 2027-01-12", "Due: next week")),
            "the first milestone must be M0": ("ROADMAP.md", ROADMAP.replace("## M0:", "## M3:")),
            "M1: 'Covers:' must name": ("ROADMAP.md", ROADMAP.replace("Covers: R-001", "Covers: none")),
            "holds a Status line": ("ROADMAP.md", ROADMAP.replace("Cut first: re-ranking", "Cut first: re-ranking\nStatus: done")),
            "holds checkboxes": ("ROADMAP.md", ROADMAP + "\n- [x] M0 finished\n"),
            "RESEARCH.md: cites no source link": ("RESEARCH.md", RESEARCH.replace("https://", "")),
            "ARCHITECTURE.md: missing section(s): Test strategy": ("ARCHITECTURE.md", ARCHITECTURE.replace("## Test strategy", "## Testing")),
            "adr/0001-use-sqlite.md: needs a 'Status:' line": ("adr/0001-use-sqlite.md", ADR.replace("Status: accepted\n", "")),
        }
        originals = {"PRD.md": PRD, "ROADMAP.md": ROADMAP, "RESEARCH.md": RESEARCH, "ARCHITECTURE.md": ARCHITECTURE,
                     "adr/0001-use-sqlite.md": ADR}
        for message, (name, text) in faults.items():
            with self.subTest(message):
                self.write(**originals)
                self.write(**{name: text})
                code, out = run(self.docs, "--stage", "plan")
                self.assertEqual(code, 1, out)
                self.assertIn(message, out)
        self.write(**originals)
        (self.docs / "RESEARCH.md").unlink()
        self.assertIn("RESEARCH.md: missing", run(self.docs, "--stage", "plan")[1])

    def test_prose_and_fenced_ids_are_not_definitions(self):
        fenced = "\n```markdown\n### R-001: An example heading (Must)\n## M9: An example milestone\n```\n"
        self.write(**{"PRD.md": PRD.replace("## Later", fenced + "<!-- ### R-002: commented out (Must) -->\n\n## Later"),
                      "ROADMAP.md": ROADMAP + fenced})
        code, out = run(self.docs, "--stage", "plan")
        self.assertEqual(code, 0, out)

    def test_word_budgets_warn_then_fail(self):
        self.write(**{"ARCHITECTURE.md": ARCHITECTURE + "word " * 1300})
        code, out = run(self.docs, "--stage", "plan")
        self.assertEqual(code, 0, out)
        self.assertIn("warning: ARCHITECTURE.md", out)
        self.write(**{"ARCHITECTURE.md": ARCHITECTURE + "字" * 5000})
        code, out = run(self.docs, "--stage", "plan")
        self.assertEqual(code, 1)
        self.assertIn("more than twice its budget", out)
        self.assertEqual(check_docs.words("字" * 10 + " two words"), 7)

    def test_brief_must_match_the_goal_and_the_tracker(self):
        ledger.initialize(self.root, "bookmarks", GOAL)
        code, out = run(self.docs, "--stage", "plan", "--root", self.root, "--task", "bookmarks")
        self.assertEqual(code, 1)
        self.assertIn("tracker: no row for M0, M1, M2, OUTCOME", out)
        self.assertNotIn("differs from the ledger goal", out)
        self.write(**{"PRD.md": PRD.replace("40 of 50 labelled questions", "30 of 50 labelled questions")})
        code, out = run(self.docs, "--stage", "plan", "--root", self.root, "--task", "bookmarks")
        self.assertIn("differs from the ledger goal at AC2", out)
        self.assertEqual(run(self.docs, "--stage", "plan")[0], 0)  # without --task the ledger is not consulted

    def test_plan_passes_with_the_ledger_rows(self):
        code, out = run(self.docs, "--stage", "plan", *self.ledger_task())
        self.assertEqual(code, 0, out)

    def test_engine_holds_the_ladder(self):
        self.ledger_task()
        ledger.track(self.root, "bookmarks", "M1.W1-save", title="Save path")
        with self.assertRaisesRegex(ledger.LedgerError, r"M1.W1-save waits on M0 \(todo, via M1\)"):
            ledger.track(self.root, "bookmarks", "M1.W1-save", state="doing")
        evidence = ledger.run_dir(self.root, "bookmarks") / "evidence"
        (evidence / "M0.md").write_text(VERIFIED.format(claim="X-0.1"))
        ledger.track(self.root, "bookmarks", "M0", state="verified", evidence="evidence/M0.md")
        ledger.track(self.root, "bookmarks", "M1", state="doing")
        ledger.track(self.root, "bookmarks", "M1.W1-save", state="doing")
        (evidence / "M1.md").write_text(VERIFIED.format(claim="X-1.1 proves R-001"))
        with self.assertRaisesRegex(ledger.LedgerError, "M1 has unfinished children: M1.W1-save"):
            ledger.track(self.root, "bookmarks", "M1", state="verified", evidence="evidence/M1.md")

    def test_done_gate_needs_verified_evidence_per_requirement(self):
        args = self.ledger_task()
        evidence = ledger.run_dir(self.root, "bookmarks") / "evidence"
        (evidence / "M1.md").write_text(VERIFIED.format(claim="X-1.1 proves R-001.1"))
        (evidence / "M2.md").write_text("| Claim | X-2.1 proves R-002 |\n| Verdict | NOT VERIFIED |\n")
        code, out = run(self.docs, "--stage", "done", *args)
        self.assertEqual(code, 1)
        self.assertIn("R-002 is named in no VERIFIED evidence record", out)
        self.assertNotIn("R-001 is named", out)
        self.assertNotIn("R-003 is named", out)  # deferred under Later with a decision
        (evidence / "M2.md").write_text(VERIFIED.format(claim="X-2.1 proves R-002"))
        code, out = run(self.docs, "--stage", "done", *args)
        self.assertEqual(code, 0, out)
        with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
            run(self.docs, "--stage", "done")

    def test_engine_surface_used_by_the_checker_exists(self):
        for name in ("project_root", "slug", "load_goal", "section", "has_run", "run_counts", "run_dir",
                     "evidence_record", "LedgerError"):
            self.assertTrue(hasattr(ledger, name), name)


if __name__ == "__main__":
    unittest.main()
