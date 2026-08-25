import os
from datetime import date
from pathlib import Path

from .state import load_done


class Work:
    def __init__(self, name, subject, work_type, deadline, path, root, done=False):
        self.name = name
        self.subject = subject
        self.work_type = work_type
        self.deadline = deadline
        self.path = path
        self.root = root
        self.done = done

    @property
    def relpath(self):
        return self.path.relative_to(self.root).as_posix()

    @property
    def days_left(self):
        return (self.deadline - date.today()).days

    @property
    def status(self):
        days = self.days_left
        if days < 0:
            return "overdue"
        if days == 0:
            return "due_today"
        if days <= 3:
            return "soon"
        return "ok"


def _is_deadline_dir(entry):
    try:
        date.fromisoformat(entry.name)
        return entry.is_dir()
    except ValueError:
        return False


def scan_schoolwork(root, done=None):
    root = Path(root)
    works = []
    if done is None:
        done = load_done()
    if not root.exists():
        return works
    for subject_dir in root.iterdir():
        if not subject_dir.is_dir():
            continue
        for entry in subject_dir.iterdir():
            if _is_deadline_dir(entry):
                _collect_works(works, subject_dir, None, entry, root, done)
            elif entry.is_dir():
                for deadline_dir in entry.iterdir():
                    if _is_deadline_dir(deadline_dir):
                        _collect_works(works, subject_dir, entry.name, deadline_dir, root, done)
    works.sort(key=lambda w: (w.done, w.deadline, w.subject.lower(), w.name.lower()))
    return works


def _collect_works(works, subject_dir, work_type, deadline_dir, root, done):
    try:
        deadline = date.fromisoformat(deadline_dir.name)
    except ValueError:
        return
    for f in deadline_dir.iterdir():
        if f.is_file():
            relpath = f.relative_to(root).as_posix()
            works.append(Work(f.name, subject_dir.name, work_type, deadline, f, root, relpath in done))


def delete_work(work):
    if work.path.is_file():
        os.remove(work.path)
        _prune_empty_dirs(work.path.parent)
        return True
    return False


def _prune_empty_dirs(start):
    current = start
    root = Path(start).parent
    while current != root and current.exists() and not any(current.iterdir()):
        current.rmdir()
        current = current.parent
