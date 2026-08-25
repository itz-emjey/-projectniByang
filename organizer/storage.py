import csv
from datetime import datetime
from pathlib import Path
from werkzeug.utils import secure_filename

from .config import Config

LOGS_DIR = Path(__file__).resolve().parent.parent / "logs"
MOVES_CSV = LOGS_DIR / "moves.csv"


def _unique_path(dest_dir, filename):
    candidate = dest_dir / filename
    stem = Path(filename).stem
    suffix = Path(filename).suffix
    counter = 2
    while candidate.exists():
        candidate = dest_dir / f"{stem}_{counter}{suffix}"
        counter += 1
    return candidate


def _log_move(src, dest, subject, deadline, timestamp):
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    write_header = not MOVES_CSV.exists()
    with open(MOVES_CSV, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if write_header:
            writer.writerow(["timestamp", "subject", "deadline", "source", "destination"])
        writer.writerow([timestamp, subject, deadline, src, dest])


def store_upload(config, file_storage, subject, work_type, deadline):
    filename = secure_filename(file_storage.filename) or "unnamed"
    dest_dir = config.schoolwork_root / subject / work_type / deadline.isoformat()
    dest_dir.mkdir(parents=True, exist_ok=True)

    dest = _unique_path(dest_dir, filename)
    file_storage.save(dest)

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    _log_move(file_storage.filename, str(dest), subject, deadline.isoformat(), timestamp, work_type)
    return dest


def _log_move(src, dest, subject, deadline, timestamp, work_type=""):
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    write_header = not MOVES_CSV.exists()
    with open(MOVES_CSV, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if write_header:
            writer.writerow(["timestamp", "subject", "work_type", "deadline", "source", "destination"])
        writer.writerow([timestamp, subject, work_type, deadline, src, dest])


def list_moves():
    if not MOVES_CSV.exists():
        return []
    with open(MOVES_CSV, "r", encoding="utf-8") as f:
        return list(csv.DictReader(f))
