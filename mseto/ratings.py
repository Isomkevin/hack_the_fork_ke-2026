"""Taste Partner rating log (CSV). Every row says whether it is measured or synthetic."""

from __future__ import annotations

import csv
import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

from .data import DATA_DIR

RATINGS_PATH = DATA_DIR / "ratings.csv"


def ratings_path() -> Path:
    """Override with MSETO_RATINGS_PATH (used by tests or to keep a separate live log)."""
    return Path(os.getenv("MSETO_RATINGS_PATH", RATINGS_PATH))
FIELDS = ["timestamp", "blend_id", "shares_json", "panel", "taste", "texture", "again", "source"]
_lock = threading.Lock()


def liking(row: dict) -> float:
    """Overall liking = mean of the three 1–5 face-scale answers."""
    return (float(row["taste"]) + float(row["texture"]) + float(row["again"])) / 3.0


def load(path: Path | None = None) -> list[dict]:
    path = path or ratings_path()
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for row in rows:
        row["shares"] = json.loads(row["shares_json"])
        row["liking"] = liking(row)
    return rows


def append(
    blend_id: str,
    shares: dict[str, float],
    panel: str,
    taste: int,
    texture: int,
    again: int,
    source: str = "measured",
    path: Path | None = None,
) -> dict:
    path = path or ratings_path()
    for value in (taste, texture, again):
        if not 1 <= int(value) <= 5:
            raise ValueError("Ratings must be between 1 and 5")
    if source not in {"measured", "synthetic"}:
        raise ValueError("source must be 'measured' or 'synthetic'")
    row = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "blend_id": blend_id,
        "shares_json": json.dumps(shares, sort_keys=True),
        "panel": panel,
        "taste": int(taste),
        "texture": int(texture),
        "again": int(again),
        "source": source,
    }
    with _lock:
        new_file = not path.exists()
        with open(path, "a", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=FIELDS)
            if new_file:
                writer.writeheader()
            writer.writerow(row)
    return row


def summary(rows: list[dict]) -> dict:
    measured = [r for r in rows if r["source"] == "measured"]
    synthetic = [r for r in rows if r["source"] == "synthetic"]
    return {
        "total": len(rows),
        "measured": len(measured),
        "synthetic": len(synthetic),
        "panels": sorted({r["panel"] for r in measured}),
        "blends_rated": len({r["blend_id"] for r in rows}),
    }
