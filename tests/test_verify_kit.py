import contextlib
import importlib.util
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "skills/verify-kit/assets"


def load(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


kit = load("check_kit_cli", "skills/verify-kit/scripts/check_kit.py")
cards = kit.cards


def filled(name, values):
    """A template with each of its `<fill: ...>` markers replaced, in order, by the values given."""
    parts = re.split(r"<fill:[^>]*>", (ASSETS / name).read_text())
    assert len(parts) == len(values) + 1, (name, len(parts) - 1, len(values))
    return "".join(before + value for before, value in zip(parts, [*values, ""]))


README = filled("kit-readme.md", [
    "notes", "many", "Notes",
    "`python3 -m notes serve --port 8791 --data \"$NOTES_DATA\"`. Ready when it prints `listening on 8791`. Stop it with Ctrl-C.",
    "`helpers/doctor.sh` prints `ok notes <commit>` and exits 0; anything else is a failure.",
    "`helpers/drive.sh <journey>` sends each request to `$TARGET_URL` and checks the reply.",
    "The request, the reply and the note store afterwards, under `.verify/evidence/<journey>-<date>/`.",
    "Stop the server by the process id `helpers/drive.sh` printed. Remove `$NOTES_DATA`. Evidence stays.",
    "- `helpers/doctor.sh`: is this instance worth driving?\n- `helpers/drive.sh <journey>`: drive one journey.",
    "`helpers/drive.sh smoke`", "exit 0 and `smoke ok`", "notes/"])
INDEX = filled("features-readme.md", [
    "Notes",
    "A launched instance that passes Doctor, started on an empty `$NOTES_DATA`.",
    "One request, then read the store, then assert.",
    "Nothing more.",
    "- [add a note](add-note.md): a user saves a note and sees it listed.\n"
    "- [search](search.md): a user finds a note by a word in it."])


def journey(stem, covers, title="A user does it"):
    return filled("feature.md", [stem, covers, title, "- the plain case", "`POST /notes` from a launched instance.",
                                 "`helpers/drive.sh " + stem + "` posts one note and reads the store back.\n\n"
                                 "```sh\n## a comment in a recipe is not a heading\nhelpers/drive.sh " + stem + "\n```",
                                 "None seen."])


class KitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="kit tests ")
        self.repo = Path(self.tmp.name).resolve() / "notes-app"
        self.repo.mkdir()
        self.git("init", "-q")
        self.write({
            "notes/app.py": "def add(store, text):\n    store.append(text)\n    return len(store)\n",
            "notes/store.py": "def load(path):\n    return []\n",
            "notes/search/index.py": "def find(store, word):\n    return [note for note in store if word in note]\n",
            "docs/guide.md": "# Guide\n",
            "AGENTS.md": "# Notes\n\n- Verification kit: .verify/README.md. Run its Doctor before you drive the product.\n",
            "CLAUDE.md": "@AGENTS.md\n",
            ".verify/README.md": README,
            ".verify/.gitignore": (ASSETS / "gitignore").read_text(),
            ".verify/features/README.md": INDEX,
            ".verify/features/add-note.md": journey("add-note", "notes/app.py, notes/store.py"),
            ".verify/features/search.md": journey("search", "notes/search/"),
            ".verify/helpers/doctor.sh": "#!/bin/sh\necho ok\n",
            ".verify/helpers/drive.sh": "#!/bin/sh\necho driven\n"})
        for name in ("doctor.sh", "drive.sh"):
            (self.repo / ".verify/helpers" / name).chmod(0o755)
        self.commit("fixture")
        self.settle()

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args, check=True):
        return subprocess.run(["git", "-C", str(self.repo), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                               *args], capture_output=True, text=True, check=check)

    def write(self, files):
        for path, text in files.items():
            target = self.repo / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-qm", message)

    def settle(self, seconds=1000):
        """Give every file in the working tree a time well in the past, so a test says what is newer than what."""
        then = time.time() - seconds
        for folder, names, files in os.walk(self.repo):
            if ".git" in names:
                names.remove(".git")
            for name in files:
                os.utime(Path(folder) / name, (then, then), follow_symlinks=False)  # a link has a time of its own

    def cli(self, *args):
        buffer, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(errors):
            try:
                code = kit.main([args[0], str(self.repo), *args[1:]])
            except SystemExit as stop:
                code = stop.code
        return code, buffer.getvalue() + errors.getvalue()

    def evidence(self, name="add-note", text="request, reply and store\n", ago=10):
        path = self.repo / ".verify/evidence" / name / "run.txt"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        os.utime(path, (time.time() - ago, time.time() - ago))
        return path

    def stamp(self, name="add-note", **how):
        return self.cli("stamp", name, "--evidence", str(self.evidence(name, **how)))

    def stamp_all(self):
        for name in ("add-note", "search"):
            self.assertEqual(self.stamp(name)[0], 0, name)
        self.commit("stamps")
        self.settle()

    def findings(self):
        code, output = self.cli("check")
        return code, [line for line in output.splitlines() if not re.fullmatch(r"\d+ (journey|finding)\(s\).*", line)]

    def state(self, name):
        return kit.stand(self.repo)[0][name]["state"]

    def edit(self, path, change):
        target = self.repo / path
        target.write_text(change(target.read_text()))

    # The format.

    def test_the_templates_fail_until_every_marker_is_replaced(self):
        for name, target in (("kit-readme.md", ".verify/README.md"), ("features-readme.md", ".verify/features/README.md"),
                             ("feature.md", ".verify/features/add-note.md")):
            before = (self.repo / target).read_text()
            (self.repo / target).write_text((ASSETS / name).read_text())
            code, found = self.findings()
            self.assertEqual(code, 1, name)
            self.assertTrue(any(target in line and "marker is still here" in line for line in found) or name == "feature.md", found)
            (self.repo / target).write_text(before)
        (self.repo / ".verify/features/add-note.md").write_text((ASSETS / "feature.md").read_text())
        self.assertEqual(self.stamp()[0], 1)  # and no stamp goes on a template

    def test_a_filled_kit_is_clean_once_its_journeys_are_stamped(self):
        code, found = self.findings()
        self.assertEqual(code, 1)
        self.assertEqual(found, [".verify/features/add-note.md: never driven and stamped (`stamp` writes its `checked:` line "
                                 "after a drive)", ".verify/features/search.md: never driven and stamped (`stamp` writes its "
                                 "`checked:` line after a drive)"])
        self.stamp_all()
        self.assertEqual(self.cli("check"), (0, "2 journey(s) mapped\n0 finding(s)\n"))
        code, output = self.cli("stale")
        self.assertEqual(code, 0, output)
        self.assertIn("fresh     add-note: 2 file(s), stamped", output)
        self.assertIn("Drive in an audit: nothing is due; and the oldest stamps: add-note, search", output)

    def test_each_rule_of_the_readme(self):
        cases = [
            (lambda text: text.replace("kit: 1\n", ""), "needs the line `kit: 1`"),
            (lambda text: text.replace("app: notes", "app: Notes App"), "needs `app:`"),
            (lambda text: text.replace("instances: many", "instances: several"), "needs `instances: one` or `instances: many`"),
            (lambda text: text.replace("app: notes", "app: notes\napp: other"), ".verify/README.md:4: a key is given a second time"),
            (lambda text: text.replace("---\nkit", "kit", 1), ".verify/README.md:1: the file must open with a block of keys"),
            (lambda text: text.replace("## Doctor", "## Health"), "its `## ` headings must be, in this order and with no others: Launch, Doctor"),
            (lambda text: text.replace("## Cleanup", "## Extra\nmore\n\n## Cleanup"), "its `## ` headings must be"),
            (lambda text: re.sub(r"## Doctor\n[^\n]*\n", "## Doctor\n\n", text), "nothing is written under `## Doctor`"),
            (lambda text: text + "more\n" * (151 - len(text.splitlines())), "151 lines; at most 150"),
            (lambda text: text.replace("Evidence stays.", "Evidence stays. " + "gh" + "p_" + "A" * 36), "holds a secret-shaped string"),
            (lambda text: text.replace("| Check | Command |", "| Name | Command |"), "must open with the row | Check | Command | Passes when | Files | Locked |"),
            (lambda text: text.replace("| smoke |", "| quick |"), "has no `smoke` row"),
            (lambda text: text.replace("| notes/ | - |", "| - |"), "a check's row needs 5 cells"),
            (lambda text: text.replace("| notes/ | - |", "| notes/ | later |"), "`Locked` holds a commit, a dash or nothing"),
            (lambda text: text.replace("- `helpers/doctor.sh`: is this instance worth driving?\n", ""), "helpers/doctor.sh: is not named under `## Helpers`"),
            (lambda text: text.replace("drive one journey.", "drive one journey. See also helpers/reset.sh."), "names helpers/reset.sh, which is not a file there"),
        ]
        original = (self.repo / ".verify/README.md").read_text()
        self.stamp_all()
        for change, expected in cases:
            (self.repo / ".verify/README.md").write_text(change(original))
            code, found = self.findings()
            self.assertEqual(code, 1, expected)
            self.assertTrue(any(expected in line for line in found), (expected, found))
        ok = original.replace("`helpers/drive.sh smoke`", "`helpers/drive.sh smoke \\| grep ok`").replace("| notes/ | - |", "| notes/ | `0123abc` |")
        (self.repo / ".verify/README.md").write_text(ok)  # a bar inside a cell is written with a backslash; a commit locks
        self.assertEqual(self.findings(), (0, []))
        full = original.replace("Evidence stays.", "Evidence stays.\n" + "more\n" * (150 - len(original.splitlines()) - 1) + "last")
        self.assertEqual(len(full.splitlines()), 150)
        (self.repo / ".verify/README.md").write_text(full)  # 150 lines are allowed, with or without a last line feed
        self.assertEqual(self.findings(), (0, []))
        inline = original.replace("Evidence stays.", "Evidence stays.\n\n```sh helpers/drive.sh``` drives one.\n")
        (self.repo / ".verify/README.md").write_text(inline)  # code on one line is not the start of a fenced block
        self.assertEqual(self.findings(), (0, []))
        (self.repo / ".verify/README.md").write_text(ok)
        (self.repo / ".verify/helpers/drive.sh").chmod(0o644)
        self.assertTrue(any("helpers/drive.sh: is not executable" in line for line in self.findings()[1]))

    def test_a_secret_is_reported_by_its_line_and_never_printed(self):
        secret = "gh" + "p_" + "B" * 36
        self.edit(".verify/features/search.md", lambda text: text.replace("None seen.", "Token " + secret))
        for command in (("check",), ("stale",), ("stamp", "search", "--evidence", str(self.evidence("search")))):
            output = self.cli(*command)[1]
            self.assertNotIn(secret, output, command)
        self.assertTrue(any(re.fullmatch(r"\.verify/features/search\.md:\d+: holds a secret-shaped string.*", line)
                            for line in self.findings()[1]))
        self.assertIn("refused  search: its file still holds a template's marker or a secret-shaped string", self.stamp("search")[1])

    def test_each_rule_of_the_journey_index(self):
        cases = [
            (lambda text: text.replace("## Conventions", "## Habits"), "its `## ` headings must be, in this order and with no others: Baseline"),
            (lambda text: text.replace("- [search](search.md): a user finds a note by a word in it.", ""), "exactly one line under `## Features` must name `search.md` (0 do)"),
            (lambda text: text + "- [search again](./search.md)\n", "exactly one line under `## Features` must name `search.md` (2 do)"),
            (lambda text: text + "- [export](export.md)\n", "names export.md, which is not a file there"),
            (lambda text: text.replace("Nothing more.", "<fill: later>"), "marker is still here"),
        ]
        original = (self.repo / ".verify/features/README.md").read_text()
        self.stamp_all()
        for change, expected in cases:
            (self.repo / ".verify/features/README.md").write_text(change(original))
            code, found = self.findings()
            self.assertEqual(code, 1, expected)
            self.assertTrue(any(".verify/features/README.md" in line and expected in line for line in found), (expected, found))

    def test_each_rule_of_a_journeys_file(self):
        cases = [
            (lambda text: text.replace("feature: search", "feature: find"), "its `feature:` must be the file's own name"),
            (lambda text: text.replace("covers: notes/search/\n", ""), "it has no `covers:` line"),
            (lambda text: text.replace("covers: notes/search/", "covers: ../elsewhere"), "`covers:` must name files and folders below this one"),
            (lambda text: text.replace("covers: notes/search/", "covers: ."), "`covers:` must name files and folders below this one"),
            (lambda text: text.replace("covers: notes/search/", "covers: /etc"), "`covers:` must name files and folders below this one"),
            (lambda text: text.replace("covers: notes/search/", "covers: notes/serach/"), "covers notes/serach, which is no committed file or folder"),
            (lambda text: text.replace("covers: notes/search/", "covers: notes/search/, .verify/features"), "`covers:` names the kit itself"),
            (lambda text: text.replace("---\n# ", "checked: yesterday\n---\n# ", 1), "its `checked:` line is not one `stamp` wrote"),
        ]
        prose = [
            (lambda text: text.replace("## Gotchas", "## Notes"), "its `## ` headings must be, in this order and with no others: Sub-features, How to get to it, Driving it, Gotchas"),
            (lambda text: text.replace("## Sub-features\n- the plain case", "## Sub-features\n"), "nothing is written under `## Sub-features`"),
            (lambda text: text + "\n ## Secrets\nkept here\n", "its `## ` headings must be"),  # a heading with a blank before it
            (lambda text: text + "\n<!--\n## Hidden\n-->\n", "its `## ` headings must be"),  # and one inside a comment: the rule is plain
        ]
        original = (self.repo / ".verify/features/search.md").read_text()
        for change, expected in cases:  # what is wrong with the block of keys: no stamp, and `stale` says broken
            (self.repo / ".verify/features/search.md").write_text(change(original))
            code, found = self.findings()
            self.assertTrue(any(".verify/features/search.md" in line and expected in line for line in found), (expected, found))
            self.assertEqual(self.stamp("search")[0], 1, expected)
            self.assertNotIn("checked: 2", (self.repo / ".verify/features/search.md").read_text(), expected)
            self.assertEqual(self.state("search"), "broken", expected)
        for change, expected in prose:  # what `check` says of the prose is advice: it holds no stamp back
            (self.repo / ".verify/features/search.md").write_text(change(original))
            code, found = self.findings()
            self.assertTrue(any(".verify/features/search.md" in line and expected in line for line in found), (expected, found))
            self.assertEqual(self.stamp("search")[0], 0, expected)
            self.assertEqual(self.state("search"), "fresh", expected)
        (self.repo / ".verify/features/search.md").write_text(original)
        (self.repo / ".verify/features/Search_Notes.md").write_text(original)
        os.symlink(self.repo / "docs/guide.md", self.repo / ".verify/features/linked.md")
        found = self.findings()[1]
        self.assertIn(".verify/features/Search_Notes.md: not read as a journey: its name must be 1 to 64 lower-case letters, "
                      "digits and dashes, and not start with a dash", found)
        self.assertIn(".verify/features/linked.md: not read as a journey: it is a link, cannot be read, or is over 64,000 "
                      "bytes", found)
        self.assertEqual(sorted(kit.read_kit(self.repo)["features"]), ["add-note", "search"])

    def test_a_folder_named_like_a_pattern_is_a_folder(self):
        self.write({"notes/routes/[id]/page.py": "PAGE = 1\n", "notes/routes/(admin)/page.py": "PAGE = 2\n",
                    ".verify/features/open-note.md": journey("open-note", "notes/routes/[id], notes/routes/(admin)/page.py")})
        self.edit(".verify/features/README.md", lambda text: text + "- [open a note](open-note.md)\n")
        self.commit("routes")
        self.settle()
        self.assertEqual(self.stamp("open-note")[0], 0)
        self.assertEqual(self.state("open-note"), "fresh")
        self.write({"notes/routes/[id]/page.py": "PAGE = 3\n"})
        self.commit("the page changed")
        self.assertEqual(self.state("open-note"), "stale")

    def test_the_evidence_folder_and_the_pointer_line(self):
        self.stamp_all()
        self.assertEqual(self.findings(), (0, []))
        for rules in ("", "*.txt\n", "evidence/*.log\n"):  # ignoring some kinds of file is not ignoring the folder
            (self.repo / ".verify/.gitignore").write_text(rules)
            self.assertTrue(any(".verify/evidence: is not ignored by git" in line for line in self.findings()[1]), rules)
        self.git("add", "-A")  # with the rule gone, the two drives' files are staged like any other
        self.assertTrue(any(".verify/evidence: 2 file(s) in it are committed or staged" in line for line in self.findings()[1]))
        self.git("reset", "-q")
        (self.repo / ".verify/.gitignore").write_text("evidence/\n")
        self.assertEqual(self.findings(), (0, []))
        agents = (self.repo / "AGENTS.md").read_text()
        for text, expected in ((agents.replace("- Verification kit:", "- Kit:"), "AGENTS.md: needs exactly one line that starts `- Verification kit: .verify/README.md`"),
                               (agents + "- Verification kit: .verify/README.md.\n", "AGENTS.md: needs exactly one line"),
                               (agents.replace(".verify/README.md", "docs/verify.md"), "AGENTS.md: needs exactly one line")):
            (self.repo / "AGENTS.md").write_text(text)
            self.assertTrue(any(expected in line for line in self.findings()[1]), expected)
        (self.repo / "AGENTS.md").unlink()
        self.assertTrue(any("AGENTS.md: missing, unreadable, over 400,000 bytes or a link out of this folder" in line for line in self.findings()[1]))
        (self.repo / "AGENTS.md").write_text(agents)
        (self.repo / "CLAUDE.md").write_text("# Notes for Claude\n\nThis file stands alone.\n")
        self.assertTrue(any("CLAUDE.md: needs exactly one line" in line for line in self.findings()[1]))
        (self.repo / "CLAUDE.md").write_text("# Notes for Claude\n\n- Verification kit: .verify/README.md.\n")
        self.assertEqual(self.findings(), (0, []))
        # The pointer skill is optional; when it is there, it is read like the rest of the kit.
        pointer = self.repo / ".claude/skills/verify-notes/SKILL.md"
        pointer.parent.mkdir(parents=True)
        pointer.write_text((ASSETS / "pointer-SKILL.md").read_text())
        found = self.findings()[1]
        self.assertTrue(any(line.startswith(".claude/skills/verify-notes/SKILL.md:2: a template's `<fill: ...>` marker is still here")
                            for line in found), found)
        self.assertIn(".claude/skills/verify-notes/SKILL.md: its block of keys must hold the line name: verify-notes", found)
        good = filled("pointer-SKILL.md", ["notes", "Notes", "Notes", "Notes"])
        pointer.write_text(good)
        self.assertEqual(self.findings(), (0, []))
        pointer.write_text(good.replace(".verify/README.md", "the kit"))
        self.assertIn(".claude/skills/verify-notes/SKILL.md: does not name .verify/README.md, so it leads nowhere", self.findings()[1])
        pointer.unlink()
        os.symlink(self.repo / "docs/guide.md", pointer)
        self.assertIn(".claude/skills/verify-notes/SKILL.md: unreadable, a link, or too large", self.findings()[1])

    def test_a_kit_that_is_a_link_or_is_missing(self):
        self.assertEqual(kit.check(self.repo / "docs"), [".verify: no kit here"])
        self.assertEqual(self.cli("stale")[0], 1)
        elsewhere = Path(self.tmp.name) / "elsewhere"
        (self.repo / ".verify").rename(elsewhere)
        os.symlink(elsewhere, self.repo / ".verify")
        self.assertEqual(self.findings(), (1, [".verify: must be a folder of this repository's own, not a link"]))
        self.assertEqual(self.stamp()[0], 1)
        self.assertNotIn("checked:", (elsewhere / "features/add-note.md").read_text())

    # What the code has moved under.

    def test_a_change_to_covered_code_and_only_that_makes_a_journey_stale(self):
        self.stamp_all()
        self.write({"docs/guide.md": "# Guide\n\nMore.\n", "notes/unrelated.py": "X = 1\n"})
        self.commit("outside what either covers")
        self.assertEqual((self.state("add-note"), self.state("search")), ("fresh", "fresh"))
        self.write({"notes/app.py": "def add(store, text):\n    store.append(text.strip())\n    return len(store)\n"})
        self.assertEqual(self.state("add-note"), "stale")  # an edit not yet committed
        self.assertIn("uncommitted edits in notes/app.py", kit.stand(self.repo)[0]["add-note"]["why"])
        self.commit("notes are stripped")
        code, output = self.cli("stale")
        self.assertEqual(code, 1)
        self.assertRegex(output, r"stale     add-note: covered files changed since [0-9a-f]{7}: notes/app\.py\n")
        self.assertIn("fresh     search", output)
        self.assertIn("Drive in an audit: add-note; and the oldest stamps: search", output)
        self.assertEqual(self.cli("stale", "search")[0], 0)  # asked about one journey, it answers for that one
        self.write({"notes/search/rank.py": "def rank(found):\n    return sorted(found)\n"})
        self.assertEqual(self.state("search"), "stale")  # a new file in a covered folder, before it is committed
        self.commit("ranking")
        self.assertEqual(self.state("search"), "stale")  # and after
        self.assertEqual(self.findings(), (0, []))  # `check` reads the format: a stale journey is not a finding

    def test_what_a_journey_can_be_besides_fresh_and_stale(self):
        self.write({".verify/features/billing-page.md": journey("billing-page", "")})
        self.edit(".verify/features/README.md", lambda text: text + "- [billing page](billing-page.md)\n")
        self.commit("a journey that tracks no code")
        self.settle()
        self.assertEqual(self.state("billing-page"), "untracked")
        self.assertEqual(self.stamp("billing-page")[0], 0)  # it can be dated,
        self.assertEqual(self.state("billing-page"), "untracked")  # and is never called fresh
        self.assertEqual(self.state("search"), "unstamped")
        self.stamp_all()
        code, output = self.cli("stale")
        self.assertEqual(code, 0, output)  # untracked is the kit's choice, not a failure
        self.assertIn("Drive in an audit: billing-page; and the oldest stamps: add-note, search", output)
        self.git("rm", "-rq", "notes/search")
        self.commit("search removed")
        self.assertEqual(self.state("search"), "broken")
        self.assertEqual(self.cli("stale")[0], 1)
        self.assertEqual(self.cli("stale", "nowhere")[1].splitlines()[0], "no file   nowhere: no journey of that name under .verify/features")

    def test_a_stamp_from_elsewhere_or_edited_by_hand_is_stale(self):
        self.stamp_all()
        stamped = (self.repo / ".verify/features/add-note.md").read_text()
        self.edit(".verify/features/add-note.md", lambda text: re.sub(r"checked: (\S+) [0-9a-f]+ ", r"checked: \1 " + "0" * 12 + " ", text))
        self.write({"notes/app.py": "def add(store, text):\n    return 0\n"})
        self.commit("changed, and the stamp names a commit nobody has")
        self.assertIn("its commit (0000000) cannot be read in this repository", kit.stand(self.repo)[0]["add-note"]["why"])
        self.git("revert", "--no-edit", "HEAD")
        (self.repo / ".verify/features/add-note.md").write_text(stamped.replace("notes/app.py, notes/store.py", "notes/app.py"))
        self.assertEqual(self.state("add-note"), "stale")
        self.assertIn("its stamp is not the one `stamp` wrote for this journey, this day and these covered files",
                      kit.stand(self.repo)[0]["add-note"]["why"])

    def test_no_answer_from_git_is_unknown_and_never_fresh(self):
        self.stamp_all()
        with mock.patch.object(cards, "git", return_value=None):
            self.assertEqual(self.state("add-note"), "unknown")
            code, output = self.cli("stale")
            self.assertEqual(code, 3, output)
            self.assertTrue(any("git gave no answer here" in line for line in self.findings()[1]))
            self.assertEqual(self.stamp()[0], 1)
        bare = Path(self.tmp.name) / "no-repository"
        (bare / ".verify/features").mkdir(parents=True)
        (bare / ".verify/features/add-note.md").write_text(journey("add-note", "notes/app.py"))
        self.assertEqual(kit.stand(bare)[0]["add-note"]["state"], "unknown")

    def test_a_kit_in_a_package_folder_reads_that_folder(self):
        package = self.repo / "packages/web"
        self.write({"packages/web/src/page.js": "export const page = 1;\n", "packages/web/AGENTS.md": (self.repo / "AGENTS.md").read_text(),
                    "packages/web/.verify/README.md": README, "packages/web/.verify/.gitignore": "evidence/\n",
                    "packages/web/.verify/features/README.md": INDEX.replace("- [search](search.md): a user finds a note by a word in it.", ""),
                    "packages/web/.verify/features/add-note.md": journey("add-note", "src/page.js"),
                    "packages/web/.verify/helpers/doctor.sh": "#!/bin/sh\n", "packages/web/.verify/helpers/drive.sh": "#!/bin/sh\n"})
        for name in ("doctor.sh", "drive.sh"):
            (package / ".verify/helpers" / name).chmod(0o755)
        self.commit("a package with a kit of its own")
        self.settle()
        proof = package / ".verify/evidence/run.txt"
        proof.parent.mkdir()
        proof.write_text("driven\n")
        self.assertEqual(kit.stamp(package, "add-note", str(proof))[0], True)
        self.assertEqual(kit.check(package), [])
        self.assertEqual(kit.stand(package)[0]["add-note"]["state"], "fresh")
        self.write({"notes/app.py": "X = 1\n"})
        self.commit("a change outside the package")
        self.assertEqual(kit.stand(package)[0]["add-note"]["state"], "fresh")
        self.write({"packages/web/src/page.js": "export const page = 2;\n"})
        self.commit("a change inside it")
        result = kit.stand(package)[0]["add-note"]
        self.assertEqual(result["state"], "stale")
        self.assertIn("src/page.js", result["why"])
        self.assertEqual(kit.stamp(package, "add-note", str(proof))[1].split(":")[0], "the evidence is older than src/page.js on disk")
        (package / "src/page.js").write_text("export const page = 3;\n")
        self.assertEqual(kit.stand(package)[0]["add-note"]["why"].split(": ")[-1], "src/page.js")  # written from the package,
        self.assertTrue(kit.stamp(package, "add-note", str(proof))[1].startswith("uncommitted edits in src/page.js:"))  # here too

    # The one command that writes.

    def test_a_stamp_writes_one_line_and_keeps_every_other_byte(self):
        path = self.repo / ".verify/features/add-note.md"
        path.write_bytes(b"\xef\xbb\xbf" + path.read_text().replace("\n", "\r\n").encode())
        path.chmod(0o640)
        self.commit("a journey's file with a byte-order mark and CRLF")
        self.settle()
        before = path.read_bytes()
        code, output = self.stamp()
        self.assertEqual(code, 0, output)
        self.assertRegex(output, r"^stamped  add-note at [0-9a-f]{12}, 2 covered file\(s\)\n$")
        after = path.read_bytes()
        head = self.git("rev-parse", "HEAD").stdout.strip()[:12]
        self.assertRegex(after.decode("utf-8-sig"), r"covers: notes/app\.py, notes/store\.py\r\nchecked: \d{4}-\d{2}-\d{2} " + head + r" sha256:[0-9a-f]{12}\r\n---\r\n")
        self.assertEqual(re.sub(rb"checked: [^\r]+\r\n", b"", after), before)
        self.assertEqual(path.stat().st_mode & 0o777, 0o640)
        self.assertEqual(sorted(entry.name for entry in path.parent.iterdir()), ["README.md", "add-note.md", "search.md"])
        self.assertEqual(self.stamp()[0], 0)  # stamping again replaces the line, it does not add one
        self.assertEqual(path.read_bytes().count(b"checked:"), 1)

    def test_the_evidence_must_be_a_file_in_the_kit_newer_than_the_code(self):
        outside = Path(self.tmp.name) / "run.txt"
        outside.write_text("driven\n")
        cases = [
            (str(self.repo / ".verify/evidence/none.txt"), "the evidence file is missing or cannot be read"),
            (str(outside), "the evidence must lie inside .verify/evidence"),
            (str(self.evidence("empty", text="")), "the evidence must be a regular file with something in it"),
            (str(self.evidence("add-note").parent), "the evidence must be a regular file with something in it"),
            (str(self.evidence("old", ago=5000)), "the evidence is older than notes/app.py on disk: drive the journey again"),
        ]
        link = self.repo / ".verify/evidence/link.txt"
        os.symlink(outside, link)  # a link that leaves the folder,
        cases.append((str(link), "the evidence must lie inside .verify/evidence"))
        inner = self.repo / ".verify/evidence/inner.txt"
        os.symlink(self.evidence("target"), inner)  # and one that stays in it
        cases.append((str(inner), "the evidence must be a regular file with something in it"))
        twin = self.repo / ".verify/evidence/twin.txt"
        os.link(outside, twin)  # a second name for a file that lives elsewhere
        cases.append((str(twin), "the evidence has a second name somewhere (a hard link)"))
        for given, expected in cases:
            code, output = self.cli("stamp", "add-note", "--evidence", given)
            self.assertEqual(code, 1, expected)
            self.assertTrue(output.startswith("refused  add-note: " + expected), (expected, output))
        self.assertNotIn("checked:", (self.repo / ".verify/features/add-note.md").read_text())
        good = self.evidence("add-note")
        here = os.getcwd()
        os.chdir(self.tmp.name)  # run from elsewhere, a path written from the repository's root is found
        try:
            self.assertEqual(self.cli("stamp", "search", "--evidence", ".verify/evidence/add-note/run.txt")[0], 0)
        finally:
            os.chdir(here)
        os.utime(self.repo / "notes/store.py", None)  # the code was touched after the drive
        self.assertIn("the evidence is older than notes/store.py on disk", self.cli("stamp", "add-note", "--evidence", str(good))[1])
        self.assertEqual(self.cli("stamp", "search", "--evidence", str(good))[0], 0)  # another journey's code was not
        self.assertEqual(self.cli("stamp", "add-note")[0], 2)  # no evidence named: a usage error

    def test_no_stamp_over_uncommitted_or_hidden_edits(self):
        self.write({"notes/app.py": "def add(store, text):\n    return 1\n"})
        self.settle()
        code, output = self.stamp()
        self.assertEqual((code, output), (1, "refused  add-note: uncommitted edits in notes/app.py: commit them first, so the stamp "
                                             "names the code that was driven\n"))
        self.commit("committed")
        self.git("update-index", "--assume-unchanged", "notes/store.py")
        (self.repo / "notes/store.py").write_text("def load(path):\n    return [1]\n")
        self.settle()
        self.assertIn("uncommitted edits in notes/store.py", self.stamp()[1])  # git was told not to look; the script looks
        self.git("update-index", "--no-assume-unchanged", "notes/store.py")
        self.git("checkout", "-q", "notes/store.py")
        self.settle()
        self.assertEqual(self.stamp()[0], 0)

    def test_a_stamp_goes_into_the_folder_that_was_read_and_no_other(self):
        elsewhere = Path(self.tmp.name) / "other-features"
        real_open = kit.workspace.open_folder

        def swapped(folder, judged):  # the features folder is replaced by a link between the reading and the write
            (self.repo / ".verify/features").rename(Path(self.tmp.name) / "kept")
            elsewhere.mkdir()
            (elsewhere / "add-note.md").write_text(journey("add-note", "notes/app.py"))
            os.symlink(elsewhere, self.repo / ".verify/features")
            return real_open(folder, judged)

        with mock.patch.object(kit.workspace, "open_folder", swapped):
            code, output = self.stamp()
        self.assertEqual((code, output), (1, "refused  add-note: .verify/features cannot be written to: it is a link, or was "
                                             "replaced while this ran\n"))
        self.assertNotIn("checked:", (elsewhere / "add-note.md").read_text())

    def test_the_command_line_never_shows_a_traceback(self):
        with mock.patch.object(kit, "check", side_effect=RuntimeError("boom")):
            code, output = self.cli("check")
        self.assertEqual(code, 2)
        self.assertEqual(output, "check_kit.py: could not finish check: RuntimeError: boom\n")
        self.assertEqual(self.cli("stale", "--nonsense")[0], 2)
        missing = subprocess.run([sys.executable, "-I", str(ROOT / "skills/verify-kit/scripts/check_kit.py"), "check",
                                  str(self.repo / "no such folder")], capture_output=True, text=True)
        self.assertEqual(missing.returncode, 2)
        self.assertNotIn("Traceback", missing.stderr)
        copy = Path(self.tmp.name) / "pack"  # run from a copy, the commands leave no bytecode beside the scripts they load
        shutil.copytree(ROOT / "skills", copy / "skills", ignore=shutil.ignore_patterns("__pycache__"))
        for command in (["check"], ["stale"], ["stamp", "add-note", "--evidence", str(self.evidence("add-note"))]):
            ran = subprocess.run([sys.executable, "-I", str(copy / "skills/verify-kit/scripts/check_kit.py"), command[0],
                                  str(self.repo), *command[1:]], capture_output=True, text=True)
            self.assertIn(ran.returncode, (0, 1), ran.stderr)
        self.assertEqual([str(found) for found in copy.rglob("__pycache__")], [])

    def test_the_script_and_its_reference_agree_on_the_format(self):
        reference = (ROOT / "skills/verify-kit/references/contract.md").read_text()
        for heading in (*kit.README_H2, *kit.INDEX_H2, *kit.FEATURE_H2):
            self.assertIn("`" + heading + "`", reference, heading)
        self.assertIn("| " + " | ".join(kit.CHECKS_HEADER) + " |", reference)
        self.assertIn(kit.POINTER, reference)
        for state in ("fresh", "stale", "unstamped", "untracked", "broken", "unknown"):
            self.assertIn("`" + state + "`", reference, state)
        self.assertIn(kit.MARKER, reference)

    # Findings of the adversarial review, each kept as a test.

    def test_the_stamp_goes_into_the_block_that_was_judged_or_nowhere(self):
        """A closing line that is not exactly `---` is no closing line, for `check` and for `stamp` alike: a stamp
        never lands below it, removes a line of the body, or is reported without being written."""
        path = self.repo / ".verify/features/add-note.md"
        original = path.read_text()
        sample = "\n```yaml\nchecked: the reply is 201\n---\n```\n"
        for closing in ("--- ", "---\t", " ---", "----"):
            for tail in ("", sample):
                path.write_text(original.replace("\n---\n# ", "\n" + closing + "\n# ", 1) + tail)
                before = path.read_bytes()
                found = [line for line in self.findings()[1] if line.startswith(".verify/features/add-note.md:")]
                # With no exact `---` below, the block never closes. With one in a recipe further down, the block
                # runs to it, and the lines in between are not keys. Either way the file is refused, not stamped.
                self.assertTrue(found and all("must open with a block of keys" in line or "not a `key: value` line" in line
                                              or "marker" in line for line in found), (closing, found))
                code, output = self.stamp()
                self.assertEqual((code, output.startswith("refused  add-note: line ")), (1, True), output)
                self.assertEqual(path.read_bytes(), before, closing)
        path.write_text(original + sample)  # a well-formed block with `---` and `checked:` lower down, in a recipe
        self.assertEqual(self.stamp()[0], 0)
        after = path.read_text()
        self.assertEqual(after.count("checked: 2"), 1)
        self.assertTrue(after.endswith(sample))
        self.assertLess(after.index("checked: 2"), after.index("\n---\n# "))
        self.assertEqual(self.state("add-note"), "fresh")

    def test_what_git_was_told_not_to_look_at_is_looked_at(self):
        self.stamp_all()
        for switch, undo in (("--assume-unchanged", "--no-assume-unchanged"), ("--skip-worktree", "--no-skip-worktree")):
            self.git("update-index", switch, "notes/app.py")
            (self.repo / "notes/app.py").write_text("def add(store, text):\n    return -1\n")
            self.assertEqual(self.git("status", "--porcelain").stdout, "")  # git's own answer: nothing changed
            result = kit.stand(self.repo)[0]["add-note"]
            self.assertEqual((result["state"], result["why"]), ("stale", "uncommitted edits in notes/app.py"), switch)
            self.assertEqual(self.cli("stale")[0], 1)
            self.git("update-index", undo, "notes/app.py")
            self.git("checkout", "-q", "notes/app.py")
        self.git("update-index", "--skip-worktree", "notes/app.py")
        (self.repo / "notes/app.py").unlink()  # left out of the checkout, as a sparse checkout leaves files out
        result = kit.stand(self.repo)[0]["add-note"]
        self.assertEqual(result["state"], "unknown")
        self.assertIn("notes/app.py is not checked out here", result["why"])
        self.assertEqual(self.stamp()[0], 1)
        self.git("update-index", "--no-skip-worktree", "notes/app.py")
        self.git("checkout", "-q", "notes/app.py")
        self.settle()
        self.assertEqual(self.state("add-note"), "fresh")

    def test_what_git_could_not_look_at_is_never_fresh(self):
        if os.geteuid() == 0:
            self.skipTest("the superuser opens every folder")
        self.stamp_all()
        (self.repo / "notes/app.py").write_text("def add(store, text):\n    return -1\n")
        os.chmod(self.repo / "notes", 0)
        try:
            result = kit.stand(self.repo)[0]["add-note"]
            self.assertEqual(result["state"], "unknown")  # what cannot be read cannot be vouched for
            self.assertIn("cannot be read on disk", result["why"])
            self.assertEqual(self.cli("stale")[0], 3)
        finally:
            os.chmod(self.repo / "notes", 0o755)
        with mock.patch.object(cards, "git", side_effect=lambda repo, *args, **how: None if "hash-object" in args else real_git(repo, *args, **how)):
            self.assertEqual(self.state("search"), "unknown")  # no answer about the files on disk is not an answer of "same"

    def test_git_configuration_cannot_hide_a_change(self):
        self.stamp_all()
        self.write({"notes/search/override.py": "FOUND = []\n"})  # an untracked file in a covered folder
        for name, value in (("status.showUntrackedFiles", "no"), ("status.relativePaths", "false"), ("status.short", "true"),
                            ("core.untrackedCache", "true"), ("color.status", "always")):
            self.git("config", name, value)
            self.assertEqual(self.state("search"), "stale", name)
            self.assertIn("uncommitted edits in notes/search/override.py", self.stamp("search")[1], name)
            self.git("config", "--unset", name)
        with mock.patch.dict(os.environ, {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "status.showUntrackedFiles",
                                          "GIT_CONFIG_VALUE_0": "no"}):
            self.assertEqual(self.state("search"), "stale")
            self.assertEqual(self.stamp("search")[0], 1)
        (self.repo / "notes/search/override.py").unlink()
        self.assertEqual(self.state("search"), "fresh")
        elsewhere = Path(self.tmp.name) / "clean-copy"  # git told to look at another working tree than this folder
        shutil.copytree(self.repo, elsewhere, ignore=shutil.ignore_patterns(".git"))
        self.git("config", "core.worktree", str(elsewhere))
        (self.repo / "notes/app.py").write_text("def add(store, text):\n    return -1\n")
        self.assertEqual(self.state("add-note"), "unknown")
        self.assertIn("git gave no answer here", self.stamp()[1])
        self.assertTrue(any("git gave no answer here" in line for line in self.findings()[1]))
        self.git("config", "--unset", "core.worktree")
        self.assertEqual(self.state("add-note"), "stale")

    def test_a_files_mode_is_part_of_what_was_stamped(self):
        self.stamp_all()
        (self.repo / "notes/store.py").chmod(0o755)
        self.commit("a covered file became executable")
        self.assertEqual(self.state("add-note"), "stale")

    def test_no_monitor_is_asked_or_started(self):
        self.stamp_all()
        plain_place = tempfile.TemporaryDirectory(prefix="kithook")  # git runs the monitor through a shell: no blanks
        self.addCleanup(plain_place.cleanup)
        ran = Path(plain_place.name) / "monitor-ran"
        hook = Path(plain_place.name) / "monitor.sh"
        hook.write_text("#!/bin/sh\necho ran >> '" + str(ran) + "'\nprintf '\\0'\n")
        hook.chmod(0o755)
        self.git("config", "core.fsmonitor", str(hook))
        self.git("status", "--porcelain")  # the control: plain git does run it
        if not ran.exists():
            self.skipTest("this git does not run a file-system monitor hook")
        self.git("update-index", "--fsmonitor-valid", "notes/app.py")
        (self.repo / "notes/app.py").write_text("def add(store, text):\n    return -1\n")
        ran.unlink()
        inside = sorted(str(entry.relative_to(self.repo)) for entry in (self.repo / ".git").iterdir())
        self.assertEqual(self.state("add-note"), "stale")  # the edit is seen, whatever the monitor would have said
        self.assertEqual(self.cli("check")[0], 0)
        self.assertEqual(self.stamp()[0], 1)
        self.assertFalse(ran.exists())  # and the monitor was never run
        self.assertEqual(sorted(str(entry.relative_to(self.repo)) for entry in (self.repo / ".git").iterdir()), inside)
        self.git("config", "--unset", "core.fsmonitor")
        self.git("update-index", "--no-fsmonitor-valid", "notes/app.py")
        self.git("checkout", "-q", "notes/app.py")
        self.assertEqual(self.state("add-note"), "fresh")

    def test_a_stamp_written_or_copied_by_hand_is_stale(self):
        self.write({".verify/features/delete-note.md": journey("delete-note", "notes/app.py, notes/store.py")})
        self.edit(".verify/features/README.md", lambda text: text + "- [delete a note](delete-note.md)\n")
        self.stamp_all()
        stamped = re.search(r"checked: (\S+) (\S+) sha256:(\S+)", (self.repo / ".verify/features/add-note.md").read_text())
        self.edit(".verify/features/delete-note.md", lambda text: text.replace("---\n# ", stamped.group(0) + "\n---\n# ", 1))
        self.assertEqual(self.state("delete-note"), "stale")  # another journey's stamp, though it covers the same files
        self.assertIn("its stamp is not the one `stamp` wrote for this journey", kit.stand(self.repo)[0]["delete-note"]["why"])
        self.edit(".verify/features/add-note.md", lambda text: text.replace(stamped.group(1), "2031-01-01"))
        self.assertEqual(self.state("add-note"), "stale")  # its own stamp, with the day changed by hand
        self.edit(".verify/features/add-note.md", lambda text: text.replace("2031-01-01", stamped.group(1)).replace(stamped.group(2), "deadbeef0000"))
        self.assertEqual(self.state("add-note"), "stale")  # or the commit
        self.edit(".verify/features/add-note.md", lambda text: text.replace("deadbeef0000", stamped.group(2)))
        self.assertEqual(self.state("add-note"), "fresh")

    def test_a_helper_named_in_the_readme_is_printed_only_when_its_name_is_plain(self):
        self.stamp_all()
        token = "gh" + "p_" + "C" * 36
        self.edit(".verify/README.md", lambda text: text.replace(
            "drive one journey.", "drive one journey. See helpers/" + token + " and otherhelpers/the-codename-is-bluebird.txt."))
        code, output = self.cli("check")
        self.assertEqual(code, 1)
        self.assertNotIn(token, output)
        self.assertNotIn("bluebird", output)  # a word that only ends in `helpers/` names no helper
        self.assertIn(".verify/README.md: the Helpers section names helpers/(a path not shown), which is not a file there", output)

    def test_a_journey_that_cannot_be_read_stays_on_the_list(self):
        self.stamp_all()
        big = self.repo / ".verify/features/search.md"
        big.write_text(big.read_text() + "x" * 70_000)
        self.write({"notes/search/index.py": "def find(store, word):\n    return []\n"})
        self.commit("search changed, and its journey's file grew past what is read")
        code, output = self.cli("stale")
        self.assertEqual(code, 1, output)
        self.assertIn("broken    search.md: it is a link, cannot be read, or is over 64,000 bytes", output)
        self.assertIn("Drive in an audit: search.md; and the oldest stamps: add-note", output)
        self.assertEqual(self.cli("stale", "search")[0], 1)
        features = self.repo / ".verify/features"
        features.rename(Path(self.tmp.name) / "moved-features")
        os.symlink(Path(self.tmp.name) / "moved-features", features)
        self.assertEqual(self.cli("stale"), (1, ".verify/features: missing, unreadable, or not a folder of the kit's own, so no "
                                                "journey can be read\n"))

    def test_a_reader_that_goes_away_is_not_a_failure(self):
        self.stamp_all()
        script = str(ROOT / "skills/verify-kit/scripts/check_kit.py")
        for command, expected in ((["check", str(self.repo)], 0), (["stale", str(self.repo)], 0), (["stale", str(self.repo), "nowhere"], 1)):
            child = subprocess.Popen([sys.executable, "-I", script, *command], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            child.stdout.close()  # nobody reads what it prints
            errors = child.stderr.read().decode()
            self.assertEqual((child.wait(), errors), (expected, ""), command)

    def test_time_and_output_are_bounded(self):
        self.stamp_all()
        features = self.repo / ".verify/features"
        os.mkfifo(features / "Never_Opened.md")  # a name is judged before its file is opened
        for number in range(30):
            (features / f"Not_A_Journey_{number}.md").write_text("x\n")
        started = time.monotonic()
        code, output = self.cli("check")
        self.assertLess(time.monotonic() - started, 5)
        self.assertEqual(sum("not read as a journey:" in line for line in output.splitlines()), 20)  # 20 named, the rest counted
        self.assertIn(".verify/features: and 11 more files that are not read as journeys", output)
        for entry in features.glob("N*_*.md"):
            entry.unlink()
        os.mkfifo(self.repo / "notes/search/.gitignore")  # git waits on a pipe where an ignore file should be,
        (self.repo / "notes/search/scratch.txt").write_text("x\n")  # once it is asked whether this file is ignored
        with mock.patch.object(kit, "BUDGET", 2):
            started = time.monotonic()
            code, output = self.cli("stale")
            self.assertLess(time.monotonic() - started, 8, output)
            self.assertNotEqual(code, 0)
            self.assertNotIn("fresh     search", output)
        (self.repo / "notes/search/.gitignore").unlink()
        (self.repo / "notes/search/scratch.txt").unlink()
        slow = Path(self.tmp.name) / "slow-git"  # a git that takes a second over every call
        slow.mkdir()
        (slow / "git").write_text("#!/bin/sh\nsleep 1\nexec '" + shutil.which("git") + "' \"$@\"\n")
        (slow / "git").chmod(0o755)
        with mock.patch.object(kit, "BUDGET", 2), mock.patch.dict(os.environ, {"PATH": str(slow) + os.pathsep + os.environ["PATH"]}):
            started = time.monotonic()
            code, output = self.cli("stale")
            self.assertLess(time.monotonic() - started, 4.5, output)  # all its calls together have the two seconds, not each
            self.assertEqual(code, 3, output)
            self.assertNotIn("fresh", output)
        many = ", ".join(f"notes/file{number}.py" for number in range(101))
        self.edit(".verify/features/search.md", lambda text: text.replace("covers: notes/search/", "covers: " + many))
        self.assertTrue(any("`covers:` names 101 paths; name folders, 100 paths at most" in line for line in self.findings()[1]))

    def test_malformed_kits_the_first_draft_let_through(self):
        self.stamp_all()
        token = "AK" + "IA" + "D" * 16
        helper = self.repo / ".verify/helpers/drive.sh"
        helper.write_text(helper.read_text() + "# <fill: the real command>\nKEY=" + token + "\n")
        found = self.findings()[1]
        self.assertTrue(any(re.fullmatch(r"\.verify/helpers/drive\.sh:\d+: a template's `<fill: \.\.\.>` marker is still here.*", line)
                            for line in found), found)
        self.assertTrue(any(re.fullmatch(r"\.verify/helpers/drive\.sh:\d+: holds a secret-shaped string.*", line) for line in found), found)
        helper.write_text("#!/bin/sh\necho driven\n")
        self.edit(".verify/features/search.md", lambda text: text.replace("None seen.", "x" * 4100 + " " + token))
        self.assertTrue(any("search.md" in line and "holds a secret-shaped string" in line for line in self.findings()[1]))  # far along a line
        self.git("checkout", "-q", ".verify/features/search.md")
        for whole in ("./", ".", "notes/..", "/"):
            self.edit(".verify/features/search.md", lambda text: re.sub(r"covers: .*", "covers: " + whole, text))
            self.assertTrue(any("`covers:` must name files and folders below this one" in line for line in self.findings()[1]), whole)
            self.assertEqual(self.stamp("search")[0], 1, whole)
        self.git("checkout", "-q", ".verify/features/search.md")
        (self.repo / ".verify/.gitignore").unlink()  # ignored on this machine alone is not ignored in a clone
        (self.repo / ".git/info").mkdir(exist_ok=True)
        (self.repo / ".git/info/exclude").write_text(".verify/evidence/\n")
        self.assertIn(".verify/.gitignore: must be a file with the line `evidence/`, so that every clone leaves evidence out",
                      self.findings()[1])
        os.mkfifo(self.repo / ".verify/.gitignore")  # and a pipe where the file should be is not waited on
        started = time.monotonic()
        self.assertEqual(self.findings()[0], 1)
        self.assertLess(time.monotonic() - started, 5)

    def test_a_journey_that_covers_nothing_needs_evidence_from_today(self):
        self.write({".verify/features/billing-page.md": journey("billing-page", "")})
        self.edit(".verify/features/README.md", lambda text: text + "- [billing page](billing-page.md)\n")
        self.commit("a journey that tracks no code")
        code, output = self.stamp("billing-page", ago=2 * 86400)
        self.assertEqual((code, "the evidence was written more than a day ago" in output), (1, True), output)
        self.assertEqual(self.stamp("billing-page")[0], 0)

    def test_reasonable_kits_the_first_draft_refused(self):
        self.stamp_all()
        self.assertEqual(self.findings(), (0, []))
        lib = self.repo / ".verify/helpers/lib"
        lib.mkdir()
        (lib / "common.sh").write_text("# shared by the helpers\n")
        (self.repo / ".verify/helpers/_env.sh").write_text("#!/bin/sh\n")
        (self.repo / ".verify/helpers/_env.sh").chmod(0o755)
        (self.repo / ".verify/helpers/.DS_Store").write_text("x")
        self.edit(".verify/README.md", lambda text: text.replace(
            "drive one journey.", "drive one journey.\n- `helpers/_env.sh`: the variables a drive reads; it sources `helpers/lib/common.sh`."))
        self.edit(".verify/features/add-note.md", lambda text: text
                  .replace("covers: notes/app.py, notes/store.py", "covers: \"notes/app.py\", 'notes/store.py'")
                  .replace("## Gotchas", "## Gotchas ##")
                  .replace("None seen.", "Sign in with `token=$NOTES_TOKEN` and `PASSWORD=$NOTES_DB_PASSWORD`, never the values.\n\n"
                                         "~~~sh `drive`\n## not a heading\n~~~\n\nThe page source opens with `<!--`.\n"))
        self.edit(".verify/features/README.md", lambda text: text
                  .replace("- [add a note](add-note.md)", '- [add a note](add-note.md "saving")')
                  .replace("- [search](search.md)", "- [search](search.md#driving-it)") + "- Back to [this index](README.md).\n")
        self.assertEqual(self.findings(), (0, []))
        self.assertEqual(self.stamp()[0], 0)

    def test_a_read_only_file_and_an_edit_made_meanwhile_are_left_alone(self):
        path = self.repo / ".verify/features/add-note.md"
        path.chmod(0o444)
        before = path.read_bytes()
        self.assertEqual(self.stamp(), (1, "refused  add-note: its file is read-only\n"))
        self.assertEqual(path.read_bytes(), before)
        path.chmod(0o644)
        real_read, calls = kit.workspace.card_bytes, []

        def edited_meanwhile(folder, name, limit=None):
            raw, mode = real_read(folder, name, limit)
            if not calls:  # someone saves the file just after it was read
                path.write_bytes(before + b"\nA line someone added.\n")
            calls.append(name)
            return raw, mode

        with mock.patch.object(kit.workspace, "card_bytes", edited_meanwhile):
            code, output = self.stamp()
        self.assertEqual((code, output), (1, "refused  add-note: its file could not be written, or changed while this ran\n"))
        self.assertEqual(path.read_bytes(), before + b"\nA line someone added.\n")
        self.assertEqual(sorted(entry.name for entry in path.parent.iterdir()), ["README.md", "add-note.md", "search.md"])

    def test_evidence_written_from_the_repository_is_found_from_anywhere(self):
        proof = self.evidence("add-note")
        other = Path(self.tmp.name) / "other-repository"  # another folder with a file at the same relative path
        (other / ".verify/evidence/add-note").mkdir(parents=True)
        (other / ".verify/evidence/add-note/run.txt").write_text("")  # empty, so taking it for the evidence would be refused
        here = os.getcwd()
        os.chdir(other)
        try:
            self.assertEqual(self.cli("stamp", "add-note", "--evidence", str(proof.relative_to(self.repo)))[0], 0)
        finally:
            os.chdir(here)

    # Findings of the second adversarial review.

    def test_the_index_names_each_journey_on_one_line_however_it_is_written(self):
        self.stamp_all()
        index = self.repo / ".verify/features/README.md"
        head = index.read_text().split("## Features\n")[0] + "## Features\n"
        for listed in ("- [add a note][1]\n- [search](search.md 'finding')\n\n[1]: add-note.md\n",  # a reference, a title in quotes
                       "- [add [v2] a note](add-note.md)\n- `search.md`: finding notes.\n",  # brackets in a link's words, plain words
                       "- [add-note.md](add-note.md)\n- <a href=\"./search.md\">search</a>\n",  # the name twice on its line, HTML
                       "- [add a note](add-note.md#driving-it) and then [search](search.md).\n"):  # two journeys, one each... on one line
            index.write_text(head + listed)
            self.assertEqual(self.findings(), (0, []), listed)
        index.write_text(head + "- [add a note](add-note.md)\n- see [the guide](../../docs/search.md)\n")
        self.assertEqual(self.findings()[1], [".verify/features/README.md: exactly one line under `## Features` must name `search.md` (0 do)"])

    def test_reasonable_kits_the_second_draft_refused(self):
        self.stamp_all()
        agents = (self.repo / "AGENTS.md").read_text()
        (self.repo / "CLAUDE.md").write_text("@AGENTS.md\n\nWrite in British spelling.\n")  # it imports the other, and adds a line
        self.assertEqual(self.findings(), (0, []))
        (self.repo / "CLAUDE.md").write_text(agents)  # one file under two names
        (self.repo / "AGENTS.md").unlink()
        os.symlink("CLAUDE.md", self.repo / "AGENTS.md")
        self.assertEqual(self.findings(), (0, []))
        (self.repo / "AGENTS.md").unlink()
        outside = Path(self.tmp.name) / "agents-elsewhere.md"
        outside.write_text(agents)
        os.symlink(outside, self.repo / "AGENTS.md")  # a link that leaves the folder is not followed
        self.assertTrue(any("AGENTS.md: missing, unreadable, over 400,000 bytes or a link out of this folder" in line for line in self.findings()[1]))
        (self.repo / "AGENTS.md").unlink()
        (self.repo / "AGENTS.md").write_text(agents)
        (self.repo / "CLAUDE.md").write_text("@AGENTS.md\n")
        pointer = self.repo / ".claude/skills/verify-notes/SKILL.md"
        pointer.parent.mkdir(parents=True)
        pointer.write_text("---\nname: \"verify-notes\"\ndescription: >\n  Drive Notes as a user would.\n  Use when a change has to be seen working.\n"
                           "---\n# Verify Notes\n\nThe kit is `.verify/README.md`.\n")  # a host's own way of writing keys
        self.assertEqual(self.findings(), (0, []))
        readme = self.repo / ".verify/README.md"
        text = readme.read_text()
        readme.write_text(text.replace("| notes/ | - |", "| notes/ ||"))  # an empty last cell
        self.assertEqual(self.findings(), (0, []))
        padded = text.replace("Evidence stays.", "Evidence stays.\n" + "more\n" * (150 - len(text.splitlines()) - 1) + "a form feed \x0c and a line separator   here")
        self.assertEqual(padded.count("\n"), 150)
        readme.write_text(padded)  # 150 lines as line feeds count them
        self.assertEqual(self.findings(), (0, []))
        readme.write_text(text)
        long_name = self.repo / ".verify/features" / ("a" * 65 + ".md")
        long_name.write_text(journey("a" * 65, "notes/app.py"))
        self.assertTrue(any("its name must be 1 to 64 lower-case letters, digits and dashes" in line for line in self.findings()[1]))

    def test_malformed_kits_the_second_draft_let_through(self):
        self.stamp_all()
        helper = self.repo / ".verify/helpers/drive.sh"
        helper.write_text("#!/bin/sh\n" + "# padding\n" * 7000)
        self.assertIn(".verify/helpers/drive.sh: cannot be read, or is over 64,000 bytes, so it was not looked at for markers and "
                      "secrets", self.findings()[1])
        helper.write_text("#!/bin/sh\necho driven\n")
        readme = self.repo / ".verify/README.md"
        text = readme.read_text()
        readme.write_text(text.replace("| `helpers/drive.sh smoke` | exit 0 and `smoke ok` |", "| | |"))
        self.assertTrue(any("a check needs a name, a command and what passing looks like" in line for line in self.findings()[1]))
        readme.write_text(text)
        self.write({".verify/run/instance.db": "scratch state\n"})
        self.git("add", "-f", ".verify/run/instance.db")
        self.assertTrue(any(".verify/run: 1 file(s) in it are committed or staged" in line for line in self.findings()[1]))
        self.git("reset", "-q")
        self.edit(".verify/README.md", lambda text: text.replace("app: notes", "app: notes\ncodename-bluebird: one\ncodename-bluebird: two"))
        code, output = self.cli("check")
        self.assertEqual((code, "bluebird" in output), (0, False), output)  # keys of someone's own are left alone
        self.edit(".verify/README.md", lambda text: text.replace("codename-bluebird: one", "the codename is bluebird"))
        output = self.cli("check")[1]
        self.assertIn(".verify/README.md:4: not a `key: value` line", output)  # what is no key at all is no block of keys
        self.assertNotIn("bluebird", output)  # and a line someone wrote is not printed back

    def test_a_file_git_ignores_is_not_seen(self):
        """A stated limit, held here so that the reference and the script keep saying the same."""
        self.stamp_all()
        self.write({".gitignore": "local_settings.py\n"})
        self.commit("an ignore rule")
        (self.repo / "notes/search/local_settings.py").write_text("DEBUG = True\n")
        self.assertEqual(self.state("search"), "fresh")
        self.assertIn("A file git ignores is not seen", (ROOT / "skills/verify-kit/references/contract.md").read_text())

    def test_nothing_is_fetched_in_a_partial_clone(self):
        self.stamp_all()
        self.assertNotIn("GIT_NO_LAZY_FETCH", os.environ)  # what a command sets for its own git calls, it takes back
        stamped = re.search(r"checked: \S+ ([0-9a-f]+) ", (self.repo / ".verify/features/add-note.md").read_text()).group(1)
        old_tree = self.git("rev-parse", stamped + "^{tree}").stdout.strip()
        self.write({"notes/app.py": "def add(store, text):\n    return 2\n"})
        self.commit("the covered code changed")
        self.git("config", "uploadpack.allowFilter", "true")
        clone = Path(self.tmp.name) / "partial"
        made = subprocess.run(["git", "clone", "-q", "--filter=tree:0", "file://" + str(self.repo), str(clone)], capture_output=True)
        there = subprocess.run(["git", "-C", str(clone), "cat-file", "-e", old_tree], capture_output=True,
                               env={**os.environ, "GIT_NO_LAZY_FETCH": "1"})
        if made.returncode != 0 or there.returncode == 0:
            self.skipTest("no partial clone could be made here, or this git fetches what it lacks whatever it is told")
        packs = lambda: sorted(entry.name for entry in (clone / ".git/objects/pack").iterdir())
        before, buffer = packs(), io.StringIO()
        with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(io.StringIO()):
            code = kit.main(["stale", str(clone)])
        self.assertEqual(packs(), before)  # the older commit's files were not fetched to word the reason
        self.assertEqual(code, 1)
        self.assertIn("stale     add-note: its stamp does not match the covered files as committed", buffer.getvalue())
        self.assertNotIn("GIT_NO_LAZY_FETCH", os.environ)

    def test_an_interrupt_leaves_no_draft(self):
        real_read, calls = kit.workspace.card_bytes, []

        def interrupted(folder, name, limit=None):
            calls.append(name)
            if len(calls) == 2:  # the look just before the rename
                raise KeyboardInterrupt
            return real_read(folder, name, limit)

        with mock.patch.object(kit.workspace, "card_bytes", interrupted):
            with self.assertRaises(KeyboardInterrupt):
                self.stamp()
        self.assertEqual(sorted(entry.name for entry in (self.repo / ".verify/features").iterdir()), ["README.md", "add-note.md", "search.md"])
        self.assertNotIn("checked:", (self.repo / ".verify/features/add-note.md").read_text())

    def test_the_command_line_takes_whatever_is_typed(self):
        script = [sys.executable, "-I", str(ROOT / "skills/verify-kit/scripts/check_kit.py")]
        nobody = subprocess.run([*script, "check", "~nosuchuser-zz/x"], capture_output=True, text=True)
        self.assertEqual((nobody.returncode, "Traceback" in nobody.stderr, nobody.stdout), (2, False, ""), nobody.stderr)
        loud = subprocess.run([*script, "stale", str(self.repo), "--x\x1b[31mRED\x1b]0;title\x07"], capture_output=True, text=True)
        self.assertEqual((loud.returncode, "\x1b" in loud.stderr, "\x07" in loud.stderr), (2, False, False), loud.stderr)
        self.assertIn("unrecognized arguments: --x?[31mRED?]0;title?", loud.stderr)
        closed = subprocess.run([*script, "check", str(self.repo)], stderr=subprocess.PIPE, text=True, preexec_fn=lambda: os.close(1))
        self.assertEqual((closed.returncode, closed.stderr), (1, ""))  # its findings are its exit code, with nowhere to print

    def test_git_is_asked_once_how_the_tree_lies_however_many_journeys(self):
        self.stamp_all()
        asked = []

        def counted(repo, *args, **how):
            asked.append([word for word in args if word in ("status", "hash-object", "check-ignore", "ls-tree")])
            return real_git(repo, *args, **how)

        with mock.patch.object(cards, "git", counted):
            self.assertEqual(self.cli("stale")[0], 0)
        self.assertEqual((asked.count(["hash-object"]), asked.count(["ls-tree"]), asked.count(["status"])), (1, 1, 0))
        (self.repo / "notes/app.py").write_text("def add(store, text):\n    return 3\n")
        self.assertEqual((self.state("add-note"), self.state("search")), ("stale", "fresh"))  # and each journey gets its own rows

    # Findings of the third adversarial review.

    def test_another_spelling_of_a_folder_hides_nothing(self):
        self.stamp_all()
        (self.repo / "notes").rename(self.repo / "notes-tmp")
        (self.repo / "notes-tmp").rename(self.repo / "Notes")  # the same folder, in another casing
        (self.repo / "Notes/search/new_untracked.py").write_text("X = 1\n")
        for asked in ((), ("search",)):  # asked about every journey, and about the one
            code, output = self.cli("stale", *asked)
            self.assertEqual(code, 1, output)
            self.assertIn("stale     search: uncommitted edits in ", output)
        (self.repo / "Notes").rename(self.repo / "notes-tmp")
        (self.repo / "notes-tmp").rename(self.repo / "notes")
        (self.repo / "notes/search/new_untracked.py").unlink()
        decomposed = "café"  # an accent written as a letter and a combining mark
        self.write({decomposed + "/menu.py": "MENU = []\n", ".verify/features/menu.md": journey("menu", decomposed)})
        self.edit(".verify/features/README.md", lambda text: text + "- [the menu](menu.md)\n")
        self.git("config", "core.precomposeunicode", "false")  # committed as it is written here,
        self.commit("a folder with a decomposed name")
        self.git("config", "core.precomposeunicode", "true")  # and then read by a git that composes names
        self.settle()
        self.assertEqual(self.stamp("menu")[0], 0)
        self.assertEqual(self.state("menu"), "fresh")
        (self.repo / decomposed / "new_untracked.py").write_text("X = 1\n")
        self.assertEqual(self.state("menu"), "stale")
        self.assertEqual(self.stamp("menu")[0], 1)

    def test_a_file_changed_behind_gits_back_is_seen(self):
        self.stamp_all()
        target = self.repo / "notes/app.py"
        before, times = target.read_text(), target.stat()
        self.git("config", "core.trustctime", "false")
        self.git("status")  # git notes the file's size and times
        target.write_text(before.replace("store.append(text)", "store.append(TEXT)"))  # the same size
        os.utime(target, ns=(times.st_atime_ns, times.st_mtime_ns))  # and its times put back
        self.assertEqual(len(target.read_text()), len(before))
        self.assertEqual(self.state("add-note"), "stale")  # what the file holds is what counts, not what git remembers of it
        self.assertEqual(self.stamp()[0], 1)

    def test_a_submodule_is_not_covered(self):
        self.stamp_all()
        commit = self.git("rev-parse", "HEAD").stdout.strip()
        self.git("update-index", "--add", "--cacheinfo", "160000," + commit + ",notes/search/vendor")
        self.git("commit", "-qm", "a submodule under a covered folder")
        code, found = self.findings()
        self.assertTrue(any(".verify/features/search.md: covers a submodule, notes/search/vendor" in line for line in found), found)
        self.assertEqual(self.state("search"), "broken")
        self.assertEqual(self.stamp("search")[0], 1)

    def test_a_stamp_never_grows_a_file_past_what_is_read(self):
        path = self.repo / ".verify/features/add-note.md"
        path.write_text(path.read_text() + "x" * (63_990 - len(path.read_text())))
        self.assertEqual(path.stat().st_size, 63_990)
        code, output = self.stamp()
        self.assertEqual((code, output), (1, "refused  add-note: its file would pass 64,000 bytes with the stamp, and would no longer "
                                             "be read: shorten it\n"))
        self.assertEqual(path.stat().st_size, 63_990)

    def test_a_request_to_end_leaves_no_draft_and_an_old_draft_is_cleared(self):
        import signal
        real_read, calls, ending = kit.workspace.card_bytes, [], kit.workspace.ENDING
        features, kept = self.repo / ".verify/features", ["README.md", "add-note.md", "search.md"]

        def ended_meanwhile(folder, name, limit=None):
            calls.append(name)
            if len(calls) == 2:  # the look just before the rename, when SIGTERM arrives
                kit.workspace.ended(signal.SIGTERM, None)
            return real_read(folder, name, limit)

        ending.clear()
        with mock.patch.object(kit.workspace, "card_bytes", ended_meanwhile):
            code = self.stamp()[0]
        self.assertEqual((code, sorted(entry.name for entry in features.iterdir())), (128 + signal.SIGTERM, kept))
        self.assertNotIn("checked:", (features / "add-note.md").read_text())
        kit.workspace.ended(signal.SIGHUP, None)  # a second request is not heard: it must not cut the putting away short
        self.assertEqual(ending, [signal.SIGTERM, signal.SIGHUP])
        ending.clear()
        real_open = os.open

        def made_then_ended(target, flags, *rest, **how):
            handle = real_open(target, flags, *rest, **how)
            if flags & os.O_EXCL:  # the draft exists, and the request to end arrives before anything is noted of it
                os.close(handle)
                raise SystemExit(128 + signal.SIGTERM)
            return handle

        with mock.patch.object(os, "open", made_then_ended):
            code = self.stamp()[0]
        self.assertEqual((code, sorted(entry.name for entry in features.iterdir())), (128 + signal.SIGTERM, kept))
        old, young = features / ".add-note.md.4242.draft", features / ".add-note.md.4343.draft"  # what a kill -9 would leave
        other = features / ".search.md.77.draft"  # and what one left of another journey
        mine = [features / ".add-note.md.keep.draft", features / ".add-note.md.v2.final.draft", features / ".ideas.draft"]
        for entry in (old, other, *mine):  # names of someone's own are not drafts, whatever they end in
            entry.write_text("half a stamp\n")
        young.write_text("another stamp, under way\n")
        (features / ".add-note.md.7.draft").mkdir()  # and neither is a folder or a link with a draft's name
        os.symlink("README.md", features / ".add-note.md.6.draft")
        then = time.time() - 3600
        for entry in (old, other, *mine, features / ".add-note.md.6.draft"):
            os.utime(entry, (then, then), follow_symlinks=False)  # each an hour old, the link itself too
        self.assertTrue(any(".verify/features: 3 draft(s) left by a stamp that was killed" in line for line in self.findings()[1]))
        self.assertEqual(self.stamp()[0], 0)
        left = sorted(entry.name for entry in features.iterdir() if entry.name not in kept)
        self.assertEqual(left, sorted([".add-note.md.4343.draft", ".add-note.md.6.draft", ".add-note.md.7.draft", ".search.md.77.draft",
                                       *(entry.name for entry in mine)]))  # the one old draft of this journey went, and nothing else

    def test_told_to_end_a_command_leaves_with_the_signals_number_and_says_nothing(self):
        import signal
        self.stamp_all()
        slow, begun = Path(self.tmp.name) / "slow-git", Path(self.tmp.name) / "git-was-called"
        slow.mkdir()  # a git that says when it was first called, and then takes its time
        (slow / "git").write_text("#!/bin/sh\n: > '" + str(begun) + "'\nsleep \"$SLOW\"\nexec '" + shutil.which("git") + "' \"$@\"\n")
        (slow / "git").chmod(0o755)
        script = [sys.executable, "-I", str(ROOT / "skills/verify-kit/scripts/check_kit.py")]
        path = str(slow) + os.pathsep + os.environ["PATH"]

        def told(command, number, ignore=(), slowness="5"):
            begun.unlink(missing_ok=True)
            child = subprocess.Popen([*script, command[0], str(self.repo), *command[1:]], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     env={**os.environ, "PATH": path, "SLOW": slowness},
                                     preexec_fn=lambda: [signal.signal(each, signal.SIG_IGN if each in ignore else signal.SIG_DFL)
                                                         for each in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)])
            deadline = time.monotonic() + 20
            while not begun.exists() and time.monotonic() < deadline:  # the command is at work once it has called git
                time.sleep(0.02)
            child.send_signal(number)
            said, complained = child.communicate(timeout=60)
            return child.returncode, said.decode(), complained.decode()

        for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            self.assertEqual(told(["stale"], number), (128 + number, "", ""), number)
        proof = str(self.evidence())
        self.assertEqual(told(["stamp", "add-note", "--evidence", proof], signal.SIGINT), (128 + signal.SIGINT, "", ""))
        self.assertEqual(sorted(entry.name for entry in (self.repo / ".verify/features").iterdir()), ["README.md", "add-note.md", "search.md"])
        code, said, complained = told(["stale"], signal.SIGHUP, ignore=(signal.SIGHUP,), slowness="0.2")
        self.assertEqual((code, complained), (0, ""), said)  # what its caller told it to ignore, as `nohup` does, stays ignored
        self.assertIn("fresh     search", said)

    def test_rules_the_third_review_found_too_wide_or_too_narrow(self):
        self.stamp_all()
        outside = Path(self.tmp.name) / "claude-elsewhere.md"
        outside.write_text("# Notes for Claude\n\nThis file stands alone.\n")
        (self.repo / "CLAUDE.md").unlink()
        os.symlink(outside, self.repo / "CLAUDE.md")  # a link out of the folder is a finding for either file
        self.assertTrue(any("CLAUDE.md: missing, unreadable, over 400,000 bytes or a link out of this folder" in line for line in self.findings()[1]))
        (self.repo / "CLAUDE.md").unlink()
        (self.repo / "CLAUDE.md").write_text("# Notes\n" + "padding\n" * 60_000)  # too large to look into
        self.assertTrue(any("CLAUDE.md: missing, unreadable, over 400,000 bytes" in line for line in self.findings()[1]))
        (self.repo / "CLAUDE.md").unlink()  # no CLAUDE.md at all is no finding
        agents = (self.repo / "AGENTS.md").read_text()
        (self.repo / "AGENTS.md").write_text(agents + "- Verification kit: packages/api/.verify/README.md is the API's own.\n")
        self.assertEqual(self.findings(), (0, []))  # one line starts with the stated words; the other names another kit
        self.evidence("add-note")
        self.git("add", "-f", ".verify/evidence/add-note/run.txt")
        self.commit("evidence committed by mistake")
        self.git("rm", "-q", "--cached", ".verify/evidence/add-note/run.txt")  # taken out of the index, not yet committed
        self.assertTrue(any(".verify/evidence: 1 file(s) in it are committed or staged" in line for line in self.findings()[1]))
        self.commit("and removed")
        self.assertEqual(self.findings(), (0, []))

    def test_reasonable_kits_the_third_draft_refused(self):
        self.stamp_all()
        helpers = self.repo / ".verify/helpers"
        for name in ("drive+load.sh", "seed data.sh"):
            (helpers / name).write_text("#!/bin/sh\n")
            (helpers / name).chmod(0o755)
        self.edit(".verify/README.md", lambda text: text
                  .replace("drive one journey.", "drive one journey.\n- `helpers/drive+load.sh` and `helpers/seed data.sh` prepare a run.\n"
                                                 "- The product's own `notes/helpers/format.py` is not one of ours.")
                  .replace("| notes/ | - |", "| notes/ | `" + "ab" * 32 + "` |")  # a commit id in the longer hash
                  + "\n```sh\n.verify/helpers/drive.sh smoke \\\n| tee .verify/evidence/smoke.txt\n```\n")
        self.assertEqual(self.findings(), (0, []))
        index = self.repo / ".verify/features/README.md"
        head = index.read_text().split("## Features\n")[0] + "## Features\n"
        index.write_text(head + "- [add a note](../features/add-note.md)\n- `.verify/features/search.md`: finding notes\n")
        self.assertEqual(self.findings(), (0, []))  # a path that ends in features/<file> names the file
        (self.repo / ".verify/features/notes.md").mkdir()  # a folder is left alone, whatever it is called
        self.assertEqual(self.findings(), (0, []))

    def test_a_stamp_from_a_folder_that_is_gone(self):
        proof = self.evidence("add-note")
        with mock.patch.object(Path, "cwd", side_effect=FileNotFoundError(2, "No such file or directory")):
            self.assertEqual(self.cli("stamp", "add-note", "--evidence", str(proof))[0], 0)
        script = [sys.executable, "-I", str(ROOT / "skills/verify-kit/scripts/check_kit.py")]
        failed = subprocess.run([*script, "stamp", str(self.repo), "nowhere", "--evidence", str(proof)], capture_output=True,
                                preexec_fn=lambda: os.close(2))  # with nowhere to complain, the exit code is still its own
        self.assertEqual((failed.returncode, failed.stdout.decode()), (1, "refused  nowhere: no journey of that name under .verify/features\n"))

    def test_what_fresh_rests_on_is_looked_at_on_disk(self):
        os.symlink("index.py", self.repo / "notes/search/latest.py")
        self.commit("a link among the covered files")
        self.settle()
        self.stamp_all()
        self.assertEqual((self.state("add-note"), self.state("search")), ("fresh", "fresh"))
        search = self.repo / "notes/search"
        (search / "latest.py").unlink()
        os.symlink("../app.py", search / "latest.py")  # the link points elsewhere now
        self.assertEqual(kit.stand(self.repo)[0]["search"]["why"], "uncommitted edits in notes/search/latest.py")
        self.git("checkout", "-q", "notes/search/latest.py")
        (search / "latest.py").unlink()
        (search / "latest.py").write_text("index.py")  # what a checkout leaves where the disk has no links
        self.assertEqual(self.state("search"), "stale")  # here, a file in a link's place is a change;
        self.git("config", "core.symlinks", "false")
        self.assertEqual(self.state("search"), "fresh")  # in a repository that checks links out so, it is the link
        (search / "latest.py").write_text("../app.py")
        self.assertEqual(self.state("search"), "stale")
        self.git("config", "--unset", "core.symlinks")
        self.git("checkout", "-q", "notes/search/latest.py")
        self.settle()
        (search / "index.py").rename(search / "INDEX.py")  # the file's name in another casing
        same_file = (search / "index.py").exists()  # true on a disk that takes one casing for the other
        self.assertEqual(self.state("search"), "fresh" if same_file else "stale")
        (search / "INDEX.py").rename(search / "index.py")
        self.assertEqual(self.state("search"), "fresh")
        (self.repo / "notes/store.py").unlink()  # a covered file gone from disk
        self.assertEqual(kit.stand(self.repo)[0]["add-note"]["why"], "uncommitted edits in notes/store.py")
        (self.repo / "notes/store.py").mkdir()  # and a folder where the file was
        self.assertEqual(self.state("add-note"), "stale")
        (self.repo / "notes/store.py").rmdir()
        self.git("checkout", "-q", "notes/store.py")
        self.assertEqual(self.state("add-note"), "fresh")
        nested = search / "vendored"
        nested.mkdir()
        subprocess.run(["git", "-C", str(nested), "init", "-q"], check=True)
        (nested / "lib.py").write_text("X = 1\n")  # a repository of its own inside a covered folder, which git does not track
        self.assertEqual(kit.stand(self.repo)[0]["search"]["why"], "uncommitted edits in notes/search/vendored/lib.py")
        with mock.patch.object(kit, "WALK", 2):
            result = kit.stand(self.repo)[0]["search"]
            self.assertEqual(result["state"], "unknown")  # more on disk than is listed is not "nothing else there"
            self.assertIn("the covered folders hold more than 2 files on disk", result["why"])

    # Findings of the fourth adversarial review.

    def test_a_name_is_never_read_as_quoting_or_as_the_end_of_a_line(self):
        self.write({'"hot"fix.py': "FIX = 1\n", "hot": "FIX = 1\n", "notes/search/line\nfeed.py": "X = 1\n",
                    ":odd/page.py": "PAGE = 1\n", ".gitignore": "odd/\n",
                    ".verify/features/hotfix.md": journey("hotfix", './"hot"fix.py'), ".verify/features/odd.md": journey("odd", ":odd")})
        self.edit(".verify/features/README.md", lambda text: text + "- [the hot fix](hotfix.md)\n- [the odd page](odd.md)\n")
        self.commit("names that git would read as something else, given the chance")
        self.settle()
        for name in ("hotfix", "odd", "search"):
            self.assertEqual(self.stamp(name)[0], 0, name)
            self.assertEqual(self.state(name), "fresh", name)
        (self.repo / '"hot"fix.py').write_text("FIX = 2\n")  # git, given this name on a line, would hash the file `hot`
        self.assertEqual(self.state("hotfix"), "stale")
        self.assertEqual(self.stamp("hotfix")[0], 1)
        (self.repo / "notes/search/line\nfeed.py").write_text("X = 2\n")
        self.assertEqual(self.state("search"), "stale")
        (self.repo / ":odd/new.py").write_text("X = 1\n")  # asked as `:odd/new.py`, git would answer for `odd/new.py`, which it ignores
        self.assertEqual(self.state("odd"), "stale")
        self.assertEqual(self.stamp("odd")[0], 1)

    def test_a_file_committed_with_crlf_is_itself_whatever_git_would_make_of_it_today(self):
        self.git("config", "core.autocrlf", "false")
        (self.repo / "notes/search/table.csv").write_bytes(b"a,b\r\n1,2\r\n")
        self.commit("a file with CRLF endings, committed as it is")
        self.settle()
        for value in ("input", "true"):
            self.git("config", "core.autocrlf", value)
            self.assertEqual(self.git("diff", "HEAD", "--stat", "--", "notes").stdout, "", value)  # git's own answer: no change
            self.assertEqual(self.stamp("search")[0], 0, value)
            self.assertEqual(self.state("search"), "fresh", value)
        (self.repo / "notes/app.py").write_bytes((self.repo / "notes/app.py").read_bytes().replace(b"\n", b"\r\n"))
        self.settle()
        self.assertEqual(self.stamp()[0], 0)  # endings a checkout would write: the file is what git would store
        self.git("config", "core.autocrlf", "false")
        self.assertEqual(self.state("add-note"), "stale")  # and with no such rule, it is another file
        self.assertEqual(self.state("search"), "fresh")
        (self.repo / "notes/search/table.csv").write_bytes(b"a,b\r\n1,3\r\n")
        self.assertEqual(self.state("search"), "stale")

    def test_a_second_name_for_a_committed_file_is_a_file_of_its_own(self):
        self.stamp_all()
        search = self.repo / "notes/search"
        os.link(search / "index.py", search / "conftest.py")
        for asked in ((), ("search",)):  # asked about every journey, and about the one
            code, output = self.cli("stale", *asked)
            self.assertEqual(code, 1, output)
            self.assertIn("stale     search: uncommitted edits in notes/search/conftest.py", output)
        self.assertEqual(self.stamp("search")[0], 1)
        (search / "conftest.py").unlink()
        os.link(self.repo / "notes/app.py", search / "app_again.py")  # a second name for a file another journey covers
        self.assertEqual((self.state("add-note"), self.state("search")), ("fresh", "stale"))
        (search / "app_again.py").unlink()
        (search / "index.py").rename(search / "INDEX.py")
        if (search / "index.py").exists():  # on a disk that takes one casing for the other, the renamed file is the committed one,
            self.assertEqual(self.state("search"), "fresh")
            os.link(search / "INDEX.py", search / "also.py")  # and a second name beside it still is not
            self.assertEqual(self.state("search"), "stale")

    def test_a_covered_folder_swapped_for_a_link_holds_no_committed_file(self):
        self.stamp_all()
        copy = Path(self.tmp.name) / "copy-of-search"
        shutil.copytree(self.repo / "notes/search", copy)
        shutil.rmtree(self.repo / "notes/search")
        os.symlink(copy, self.repo / "notes/search")  # the same files, byte for byte, somewhere else
        result = kit.stand(self.repo)[0]["search"]
        self.assertEqual((result["state"], result["why"]), ("stale", "uncommitted edits in notes/search/index.py"))
        self.assertEqual(self.stamp("search")[0], 1)
        os.unlink(self.repo / "notes/search")
        self.git("checkout", "-q", "notes/search")
        self.settle()
        self.assertEqual(self.state("search"), "fresh")
        whole = Path(self.tmp.name) / "copy-of-notes"
        shutil.copytree(self.repo / "notes", whole)
        shutil.rmtree(self.repo / "notes")
        os.symlink(whole, self.repo / "notes")  # and the folder above both journeys' code
        self.assertEqual((self.state("add-note"), self.state("search")), ("stale", "stale"))

    def test_git_is_asked_about_a_name_as_git_reads_it_and_only_about_what_it_could_hold(self):
        self.stamp_all()
        composed = "r\u00e9sum\u00e9.log"
        self.write({".gitignore": composed + "\nnode_modules/\n"})
        self.commit("ignore rules: a name with accents, and a folder")
        search = self.repo / "notes/search"
        (search / unicodedata.normalize("NFD", composed)).write_text("x\n")  # the name with its accents written apart
        listed = self.git("-c", "core.quotepath=off", "status", "--porcelain", "--ignored").stdout
        self.assertEqual(self.state("search"), "fresh" if "!! notes/search/" in listed else "stale", listed)  # as git reads the folder
        (search / unicodedata.normalize("NFD", composed)).unlink()
        (search / "node_modules/pkg").mkdir(parents=True)
        for number in range(30):
            (search / "node_modules/pkg" / f"m{number}.js").write_text("x\n")
        with mock.patch.object(kit, "WALK", 12):
            self.assertEqual(self.state("search"), "fresh")  # a folder git ignores is not entered, however much lies in it
        os.mkfifo(search / "pipe")  # a pipe, and a `.git` of any kind: nothing git could hold, so nothing to commit first
        (search / ".git").write_text("gitdir: /nowhere\n")
        self.assertEqual(self.git("status", "--porcelain").stdout, "")
        self.assertEqual(self.state("search"), "fresh")
        self.assertEqual(self.stamp("search")[0], 0)

    def test_many_covered_folders_take_no_longer_than_their_number(self):
        files = {f"d{folder:05}/f.py": ("100644", "blob", "0" * 40) for folder in range(20_000)}
        items = [{"covers": [f"d{folder:05}" for folder in range(first, first + 100)]} for first in range(0, 20_000, 100)]
        started = time.monotonic()
        disk = kit.on_disk(self.repo, (files, sorted(files), "0" * 40, ""), items)  # 200 journeys of 100 folders each, none on disk
        self.assertLess(time.monotonic() - started, 8)
        self.assertEqual((len(disk["missing"]), disk["extra"]), (20_000, []))

    def test_keys_of_someones_own_are_left_alone_and_a_list_under_covers_is_refused(self):
        self.stamp_all()
        self.edit(".verify/README.md", lambda text: text.replace(
            "app: notes", "app: notes\nowner_team: platform\nReviewed: 2026-01-01\ntags:\n  - notes\n- http\n# kept by the platform team"))
        self.assertEqual(self.findings(), (0, []))
        path = self.repo / ".verify/features/search.md"
        self.edit(".verify/features/search.md", lambda text: text.replace(
            "covers: notes/search/", "owner:\n  team: search\n  checked: by hand\ncovers: notes/search/"))
        before = path.read_text()
        self.assertEqual(self.stamp("search")[0], 0)
        after = path.read_text()
        self.assertEqual(re.sub(r"\nchecked: 2[^\n]+", "", after), re.sub(r"\nchecked: 2[^\n]+", "", before))  # one line was written,
        self.assertIn("\n  checked: by hand\n", after)  # and a line that belongs to another key was not taken for the stamp
        self.assertEqual((self.state("search"), self.findings()), ("fresh", (0, [])))
        for listed in ("covers:\n  - notes/search/", "covers:\n- notes/search/", "covers: notes/search/,\n  notes/app.py"):
            path.write_text(before.replace("covers: notes/search/", listed))
            self.assertEqual(self.state("search"), "broken", listed)  # read as written here it would cover nothing, or less
            self.assertTrue(any("`covers:` is one line of paths" in line for line in self.findings()[1]), listed)
            self.assertEqual(self.stamp("search")[0], 1, listed)

    def test_rules_the_fourth_review_found_stated_one_way_and_checked_another(self):
        self.stamp_all()
        needs = ["CLAUDE.md: needs exactly one line that starts `- Verification kit: .verify/README.md`"]
        for written in ("", "\n\n", "```\n@AGENTS.md\n```\n", "See @AGENTS.md for the rest.\n"):
            (self.repo / "CLAUDE.md").write_text(written)  # a file that is there and brings the other in on no line of its own
            self.assertEqual(self.findings()[1], needs, repr(written))
        (self.repo / "CLAUDE.md").write_text("# For Claude\n\n@./AGENTS.md\n")
        self.assertEqual(self.findings(), (0, []))
        rules = self.repo / ".verify/.gitignore"
        for written in ("/evidence\n", "evidence\n"):  # git ignores the folder either way; the stated line is another
            rules.write_text(written)
            self.assertEqual(self.findings()[1], [".verify/.gitignore: must be a file with the line `evidence/`, so that every clone "
                                                  "leaves evidence out"], written)
        rules.write_text("/evidence/\n")
        self.assertEqual(self.findings(), (0, []))
        index = self.repo / ".verify/features/README.md"
        head = index.read_text().split("## Features\n")[0] + "## Features\n"
        index.write_text(head + "- [add a note](add-note.md)\n- [search](search.md), which is not docs/otherfeatures/search.md\n"
                                "- see also docs/otherfeatures/add-note.md\n")
        self.assertEqual(self.findings(), (0, []))  # a path into another folder names a file elsewhere
        readme = self.repo / ".verify/README.md"
        text = readme.read_text()
        readme.write_text(text.replace("| Check | Command |", "| Term | Meaning |\n|---|---|\n| smoke | the quick check |\n\n| Check | Command |")
                          + "\nWho owns each check:\n\n| Check | Owner |\n|---|---|\n| smoke | platform |\n")
        self.assertEqual(self.findings(), (0, []))  # the table is the stated header and the rows right below it

    def test_the_skill_the_reference_and_the_script_say_the_same(self):
        reference = (ROOT / "skills/verify-kit/references/contract.md").read_text()
        skill = (ROOT / "skills/verify-kit/SKILL.md").read_text()
        for stated in ("`@AGENTS.md` or `@./AGENTS.md`", "`evidence/` or `/evidence/`", "`.<journey>.md.<number>.draft`",
                       "128 plus the signal's number", "more journeys or files than are read", "byte for byte"):
            self.assertIn(stated, reference, stated)
        self.assertNotIn("when it holds its own text", skill)
        self.assertIn("never driven and stamped", skill)  # what `check` goes on saying of a journey left failing


real_git = cards.git


class LiveKitTests(unittest.TestCase):
    """A real product, a hand-built kit for it, and the kit checker, each through its own command line: nothing
    here sets a file's time by hand. The product and the kit are the fixtures under `evals/behaviour/fixtures/`."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="live kit ")
        self.repo = Path(self.tmp.name).resolve() / "notes"
        shutil.copytree(ROOT / "evals/behaviour/fixtures/notes-app", self.repo)
        shutil.copytree(ROOT / "evals/behaviour/fixtures/notes-kit", self.repo, dirs_exist_ok=True)
        self.git("init", "-q")
        self.commit("the product and its kit")
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self.helper, "stop.py")  # whatever a failed test left running is stopped first

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.repo), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                               *args], capture_output=True, text=True, check=True).stdout

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-qm", message)

    def helper(self, name, *args):
        env = {key: value for key, value in os.environ.items() if key not in ("TARGET_URL", "NOTES_PORT")}
        done = subprocess.run([sys.executable, str(self.repo / ".verify/helpers" / name), *args], cwd=self.repo,
                              capture_output=True, text=True, timeout=60, env={**env, "PYTHONDONTWRITEBYTECODE": "1"})
        return done.returncode, (done.stdout + done.stderr).strip()

    def kit(self, *args):
        done = subprocess.run([sys.executable, "-I", str(ROOT / "skills/verify-kit/scripts/check_kit.py"), args[0],
                               str(self.repo), *args[1:]], capture_output=True, text=True, timeout=60)
        return done.returncode, (done.stdout + done.stderr).strip()

    def drive(self, journey):
        code, output = self.helper("drive.py", journey)
        self.assertEqual(code, 0, output)
        return self.repo / output.split("evidence ", 1)[1] / "transcript.txt"

    def test_the_product_starts_without_waiting_for_a_name_for_its_address(self):
        """On some machines the resolver takes longer than a launch waits to name the address a server listens on,
        and the standard server asks it before it listens: the first run of this suite on macOS in CI failed so."""
        slow = Path(self.tmp.name) / "slow-resolver"
        slow.mkdir()
        (slow / "sitecustomize.py").write_text("import socket, time\n_real = socket.getfqdn\n\n\ndef getfqdn(name=''):\n"
                                               "    time.sleep(30)\n    return _real(name)\n\n\nsocket.getfqdn = getfqdn\n")
        with mock.patch.dict(os.environ, {"PYTHONPATH": str(slow)}):
            started = time.monotonic()
            code, output = self.helper("launch.py")
        self.assertEqual(code, 0, output)
        self.assertLess(time.monotonic() - started, 8, output)
        self.assertEqual(self.helper("doctor.py")[0], 0)
        (self.repo / "notes/__main__.py").write_text("raise SystemExit('the product is broken')\n")
        self.assertEqual(self.helper("stop.py")[0], 0)
        code, output = self.helper("launch.py")  # and a launch that fails says why, where nobody can open its log
        self.assertEqual((code, output), (1, "the product ended with status 1 before it was ready; .verify/run/server.log ends: "
                                             "the product is broken"))

    def test_a_real_product_is_driven_stamped_changed_and_broken(self):
        code, output = self.kit("check")
        self.assertEqual((code, output.count("never driven and stamped"), output.splitlines()[-1]), (1, 2, "2 finding(s)"))
        code, output = self.helper("launch.py")
        self.assertEqual(code, 0, output)
        pid = int(output.split()[2])
        self.assertEqual(self.helper("doctor.py")[0], 0)
        code, output = self.helper("drive.py", "add-note", "--wrong")
        self.assertEqual((code, "FAILED add-note" in output), (1, True), output)  # a drive can fail
        first = {}
        for journey in ("add-note", "search-notes"):
            first[journey] = self.drive(journey)
            code, output = self.kit("stamp", journey, "--evidence", str(first[journey]))
            self.assertEqual(code, 0, output)
        self.assertEqual(self.helper("stop.py"), (0, f"stopped pid {pid}"))
        code, output = self.helper("doctor.py")
        self.assertEqual((code, output.startswith("not ok")), (1, True), output)  # Doctor fails once the product is stopped
        self.assertNotEqual(subprocess.run(["ps", "-p", str(pid)], capture_output=True).returncode, 0)  # nothing still runs
        self.assertTrue(first["add-note"].is_file() and first["search-notes"].is_file())  # and the evidence outlived the cleanup
        self.assertEqual(self.kit("check"), (0, "2 journey(s) mapped\n0 finding(s)"))
        self.commit("journeys stamped")
        self.assertNotIn("evidence", self.git("ls-files"))
        code, output = self.helper("smoke.py")  # the smoke check needs nothing started first,
        self.assertEqual((code, output.startswith("passed smoke: evidence .verify/evidence/smoke-")), (0, True), output)
        self.assertFalse((self.repo / ".verify/run").exists())  # leaves nothing running,
        self.assertEqual(self.helper("smoke.py", "--wrong")[0], 1)  # and can fail
        self.assertEqual(self.kit("stale")[0], 0)

        search = self.repo / "notes/search.py"
        search.write_text(search.read_text().replace('wanted in note["text"].lower()', 'wanted in note["text"].lower().split()'))
        self.commit("search matches whole words")
        code, output = self.kit("stale")
        self.assertEqual(code, 1, output)
        self.assertIn("stale     search-notes: covered files changed since", output)
        self.assertIn("fresh     add-note", output)
        code, output = self.kit("stamp", "search-notes", "--evidence", str(first["search-notes"]))
        self.assertEqual((code, "the evidence is older than notes/search.py on disk" in output), (1, True), output)
        self.assertEqual(self.helper("launch.py")[0], 0)
        self.assertEqual(self.kit("stamp", "search-notes", "--evidence", str(self.drive("search-notes")))[0], 0)
        self.assertEqual(self.helper("stop.py")[0], 0)
        self.assertEqual(self.kit("stale")[0], 0)

        server = self.repo / "notes/server.py"
        server.write_text(server.read_text().replace("self.reply(201, store.add(folder, text))", 'self.reply(500, {"error": "broken"})'))
        code, output = self.helper("smoke.py")
        self.assertEqual((code, "FAILED smoke" in output), (1, True), output)  # the smoke check turns red on a broken build
        self.assertFalse((self.repo / ".verify/run").exists())  # and stopped what it started
        self.assertEqual(self.helper("launch.py")[0], 0)
        self.assertEqual(self.helper("doctor.py")[0], 0)  # while Doctor passes: it says the instance is up, not that it works
        self.assertEqual(self.helper("stop.py")[0], 0)
        self.assertEqual(list(self.repo.rglob("__pycache__")), [])


if __name__ == "__main__":
    unittest.main()
