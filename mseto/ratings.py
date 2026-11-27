"""Taste Partner rating log (CSV). Every row says whether it is measured or synthetic.

Each rating records the panel, the taster's age group (child/adult), the blind sample
code and tasting round it came from, and whether consent was confirmed for the panel.
"""

from __future__ import annotations

import csv
import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

from .data import DATA_DIR

RATINGS_PATH = DATA_DIR / "ratings.csv"
FIELDS = [
    "timestamp", "round_id", "session_id", "sample_code", "blend_id", "shares_json",
    "panel", "age_group", "consent", "taste", "texture", "again", "source",
]
AGE_GROUPS = {"child", "adult"}
_lock = threading.Lock()


def ratings_path() -> Path:
    """Override with MSETO_RATINGS_PATH (used by tests or to keep a separate live log)."""
    return Path(os.getenv("MSETO_RATINGS_PATH", RATINGS_PATH))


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
        row["age_group"] = row.get("age_group") or "adult"  # older logs had no age group
        row["round_id"] = row.get("round_id") or "r1"
    rows.sort(key=lambda r: r["timestamp"])
    return rows


def append(
    blend_id: str,
    shares: dict[str, float],
    panel: str,
    taste: int,
    texture: int,
    again: int,
    source: str = "measured",
    age_group: str = "adult",
    consent: bool = False,
    round_id: str = "",
    session_id: str = "",
    sample_code: str = "",
    timestamp: str | None = None,
    path: Path | None = None,
) -> dict:
    path = path or ratings_path()
    for value in (taste, texture, again):
        if not 1 <= int(value) <= 5:
            raise ValueError("Ratings must be between 1 and 5")
    if source not in {"measured", "synthetic"}:
        raise ValueError("source must be 'measured' or 'synthetic'")
    if age_group not in AGE_GROUPS:
        raise ValueError("age_group must be 'child' or 'adult'")
    if source == "measured" and age_group == "child" and not consent:
        raise ValueError("Child ratings need confirmed consent from the school and parents")
    row = {
        "timestamp": timestamp or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "round_id": round_id or "r-" + datetime.now(timezone.utc).strftime("%Y%m%d"),
        "session_id": session_id,
        "sample_code": sample_code,
        "blend_id": blend_id,
        "shares_json": json.dumps(shares, sort_keys=True),
        "panel": panel,
        "age_group": age_group,
        "consent": "yes" if consent else "no",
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
        "children": sum(1 for r in rows if r["age_group"] == "child"),
        "adults": sum(1 for r in rows if r["age_group"] == "adult"),
        "panels": sorted({r["panel"] for r in measured}),
        "rounds": sorted({r["round_id"] for r in rows}),
        "blends_rated": len({r["blend_id"] for r in rows}),
    }
