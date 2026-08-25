import json
from pathlib import Path

LOGS_DIR = Path(__file__).resolve().parent.parent / "logs"
DONE_FILE = LOGS_DIR / "done.json"
NOTES_FILE = LOGS_DIR / "notes.json"


def _load_json(path, default):
    if not path.exists():
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def load_done():
    return set(_load_json(DONE_FILE, []))


def save_done(done):
    _save_json(DONE_FILE, sorted(done))


def mark_done(relpath):
    done = load_done()
    done.add(relpath)
    save_done(done)


def unmark_done(relpath):
    done = load_done()
    done.discard(relpath)
    save_done(done)


def forget_done(relpath):
    done = load_done()
    done.discard(relpath)
    save_done(done)


def load_notes():
    return _load_json(NOTES_FILE, {})


def save_notes(notes):
    _save_json(NOTES_FILE, notes)


def get_note(relpath):
    return load_notes().get(relpath, "")


def set_note(relpath, text):
    notes = load_notes()
    if text.strip():
        notes[relpath] = text.strip()
    else:
        notes.pop(relpath, None)
    save_notes(notes)


def delete_note(relpath):
    notes = load_notes()
    notes.pop(relpath, None)
    save_notes(notes)
