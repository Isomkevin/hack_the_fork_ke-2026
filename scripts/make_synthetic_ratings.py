"""Generate SYNTHETIC demo ratings so the taste model can be shown learning.

These rows are labelled source=synthetic and must be presented as synthetic.
The hidden 'preference' functions below are assumptions for demonstration only,
not findings. Replace these rows with real Taste Partner ratings.

Two tasting rounds (r1, r2) with adults and children let the app show the model
before and after a round, and a learning curve.

Usage: python scripts/make_synthetic_ratings.py
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mseto import ratings  # noqa: E402
from mseto.optimise import blend_id  # noqa: E402

# Demo assumption only (not data): familiar staples score higher; children like groundnut
# more and sorghum or millet less than adults do.
PREFERENCE = {
    "adult": {"beans": 0.9, "cowpea": 0.4, "pigeonpea": 0.5, "groundnut": 1.0, "soybean": -0.2, "maize": 0.8, "sorghum": -0.4, "millet": -0.1, "amaranth": -0.3},
    "child": {"beans": 0.6, "cowpea": 0.3, "pigeonpea": 0.2, "groundnut": 1.6, "soybean": -0.4, "maize": 1.0, "sorghum": -1.0, "millet": -0.7, "amaranth": -0.5},
}

ROUND_1 = [
    {"beans": 0.5, "maize": 0.5},
    {"cowpea": 0.4, "maize": 0.4, "groundnut": 0.2},
    {"beans": 0.4, "sorghum": 0.4, "soybean": 0.2},
    {"pigeonpea": 0.5, "millet": 0.3, "maize": 0.2},
]
ROUND_2 = [
    {"soybean": 0.3, "maize": 0.5, "amaranth": 0.2},
    {"beans": 0.3, "cowpea": 0.3, "maize": 0.4},
    {"groundnut": 0.25, "beans": 0.35, "sorghum": 0.4},
    {"cowpea": 0.5, "millet": 0.5},
]


def main() -> None:
    rng = np.random.default_rng(42)
    path = ratings.ratings_path()
    if path.exists():
        path.unlink()
    t0 = datetime(2026, 11, 26, 9, 0, tzinfo=timezone.utc)
    n = 0
    for r_idx, (round_id, blends) in enumerate([("r1-synthetic", ROUND_1), ("r2-synthetic", ROUND_2)]):
        for shares in blends:
            for age, tasters in (("adult", 3), ("child", 3)):
                base = 3.0 + sum(PREFERENCE[age][k] * v for k, v in shares.items())
                for _ in range(tasters):
                    vals = [int(np.clip(round(base + rng.normal(0, 0.6)), 1, 5)) for _ in range(3)]
                    ts = (t0 + timedelta(days=r_idx, minutes=n)).isoformat(timespec="seconds")
                    ratings.append(
                        blend_id(shares), shares, f"synthetic-demo-{age}", *vals, source="synthetic",
                        age_group=age, consent=True, round_id=round_id, timestamp=ts,
                    )
                    n += 1
    print(f"Wrote {n} SYNTHETIC ratings to {path}")


if __name__ == "__main__":
    main()
