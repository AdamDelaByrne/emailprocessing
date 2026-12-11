"""
Model registry.
Keeps track of which model version is live, and logs every change so it can be audited and rolled back.
"""
import json
import os
from datetime import datetime, timezone

from app.model import MODELS_DIR

ACTIVE_FILE = MODELS_DIR / "active.txt"      # holds the live version, e.g. "v2"
HISTORY_FILE = MODELS_DIR / "history.jsonl"  # one line per change


# Author: Abdelmoneim Elserafy (40408771)
def get_active_version() -> str:
    """Return the live model version (active.txt first, then the MODEL_VERSION setting, then v1)."""
    if ACTIVE_FILE.exists():
        return ACTIVE_FILE.read_text(encoding="utf-8").strip()
    return os.getenv("MODEL_VERSION", "v1")


# Author: Abdelmoneim Elserafy (40408771)
def set_active_version(version: str) -> None:
    """Make a model version live."""
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    ACTIVE_FILE.write_text(version, encoding="utf-8")


# Author: Abdelmoneim Elserafy (40408771)
def log_event(event: dict) -> None:
    """Append one change to the history log, with a UTC timestamp."""
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    event = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), **event}
    with open(HISTORY_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(event) + "\n")


# Author: Abdelmoneim Elserafy (40408771)
def read_history() -> list:
    """Return every logged change, oldest first."""
    if not HISTORY_FILE.exists():
        return []
    with open(HISTORY_FILE, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]