#!/usr/bin/env python3
"""Drive one journey of Notes as a user would, and write what happened to an evidence folder.

    drive.py add-note | search-notes | smoke [--wrong]

With --wrong the last expectation is one the product does not meet, so the drive must fail."""
import json
from pathlib import Path
import sys
import time
import uuid

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))

from common import EVIDENCE, call, target  # noqa: E402

journey = sys.argv[1] if len(sys.argv) > 1 else ""
wrong = "--wrong" in sys.argv[2:]
if journey not in ("add-note", "search-notes", "smoke"):
    sys.exit(__doc__)
url = target()
if url is None:
    sys.exit("no instance recorded and no $TARGET_URL; run .verify/helpers/launch.py")
folder = EVIDENCE / f"{journey}-{time.strftime('%Y%m%dT%H%M%S')}-{uuid.uuid4().hex[:6]}"
folder.mkdir(parents=True)
transcript, failures = [], []


def step(path, body=None):
    status, reply = call(url, path, body)
    transcript.append(("POST " if body is not None else "GET ") + path + ("" if body is None else " " + json.dumps(body))
                      + f"\n  -> {status} {json.dumps(reply)}")
    return status, reply


def expect(what, ok):
    transcript.append(("  ok: " if ok else "  FAILED: ") + what)
    if not ok:
        failures.append(what)


word = "w" + uuid.uuid4().hex[:8]
if journey in ("add-note", "smoke"):
    status, reply = step("/health")
    expect("the instance answers its health check", status == 200 and isinstance(reply, dict) and reply.get("ok") is True)
    status, reply = step("/notes", {"text": f"  note {word}  "})
    expect("a note with text is saved and answered with its id", status == 201 and isinstance(reply, dict)
           and reply.get("text") == f"note {word}" and isinstance(reply.get("id"), int))
    status, reply = step("/notes", {"text": "   "})
    expect("a note with no text is refused", status == 400)
    status, listed = step("/notes")
    held = [note for note in listed if isinstance(note, dict)] if isinstance(listed, list) else []
    expect("the saved note is in the list once", sum(1 for note in held if note.get("text") == f"note {word}") == 1)
    expect("no empty note is in the list", all(str(note.get("text", "")).strip() for note in held))
    if wrong:
        expect("(deliberately wrong) the list is empty after a save", not held)
else:
    other, absent = "w" + uuid.uuid4().hex[:8], "w" + uuid.uuid4().hex[:8]
    step("/notes", {"text": f"first {word}"})
    step("/notes", {"text": f"second {other}"})
    status, found = step("/notes?q=" + word.upper())
    expect("a word one note holds finds exactly that note, whatever the letter case",
           status == 200 and isinstance(found, list) and [note.get("text") for note in found] == [f"first {word}"])
    status, found = step("/notes?q=" + absent)
    expect("a word no note holds finds nothing", status == 200 and found == [])
    if wrong:
        expect("(deliberately wrong) a word no note holds finds a note", bool(found))
status, listed = call(url, "/notes")
(folder / "store.json").write_text(json.dumps(listed, indent=2) + "\n")
(folder / "transcript.txt").write_text(f"{journey} against {url}\n" + "\n".join(transcript) + "\n"
                                       + ("FAILED\n" if failures else "passed\n"))
where = folder.relative_to(EVIDENCE.parents[1])
if failures:
    sys.exit(f"FAILED {journey}: {failures[0]}: evidence {where}")
print(f"passed {journey}: evidence {where}")
