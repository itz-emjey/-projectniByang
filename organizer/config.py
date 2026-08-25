import json
from datetime import date
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.json"


class ConfigError(Exception):
    pass


class Config:
    def __init__(self, raw):
        self.schoolwork_root = Path(raw["schoolwork_root"]).resolve()
        self.port = int(raw.get("port", 5000))
        self.max_upload_mb = int(raw.get("max_upload_mb", 50))
        self.subjects = list(raw.get("subjects", []))
        self.work_types = list(raw.get("work_types", []))

    def has_subject(self, name):
        return name in self.subjects

    def has_work_type(self, name):
        return name in self.work_types


def load_config():
    if not CONFIG_PATH.exists():
        raise ConfigError(f"Config file not found: {CONFIG_PATH}")
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        raw = json.load(f)
    if "schoolwork_root" not in raw:
        raise ConfigError("config.json must define 'schoolwork_root'")
    if not raw.get("subjects"):
        raise ConfigError("config.json must define at least one subject")
    return Config(raw)


def parse_deadline(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ConfigError(f"Invalid deadline '{value}', expected YYYY-MM-DD")
