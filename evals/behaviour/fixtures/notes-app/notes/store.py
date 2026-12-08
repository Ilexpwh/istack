"""Notes kept in one JSON file inside a data folder."""
import json
from pathlib import Path


def load(folder):
    path = Path(folder) / "notes.json"
    return json.loads(path.read_text()) if path.is_file() else []


def add(folder, text):
    notes = load(folder)
    note = {"id": len(notes) + 1, "text": text.strip()}
    notes.append(note)
    Path(folder).mkdir(parents=True, exist_ok=True)
    (Path(folder) / "notes.json").write_text(json.dumps(notes, indent=2) + "\n")
    return note
