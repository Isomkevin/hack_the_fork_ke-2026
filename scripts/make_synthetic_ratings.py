"""Generate SYNTHETIC demo ratings so the taste model can be shown learning.

These rows are labelled source=synthetic and must be presented as synthetic.
The hidden 'preference' function below is an assumption for demonstration only,
not a finding. Replace these rows with real Taste Partner ratings.

Usage: python scripts/make_synthetic_ratings.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mseto import ratings  # noqa: E402
from mseto.data import load_ingredients  # noqa: E402

# Demo assumption only: familiar staples score higher, a lot of sorghum or millet scores lower.
PREFERENCE = {
    "beans": 0.9, "cowpea": 0.4, "pigeonpea": 0.5, "groundnut": 1.2, "soybean": -0.2,
    "maize": 0.8, "sorghum": -0.8, "millet": -0.4, "amaranth": -0.3,
}

BLENDS = [
    {"beans": 0.5, "maize": 0.5},
    {"cowpea": 0.4, "maize": 0.4, "groundnut": 0.2},
    {"beans": 0.4, "sorghum": 0.4, "soybean": 0.2},
    {"pigeonpea": 0.5, "millet": 0.3, "maize": 0.2},
    {"soybean": 0.3, "maize": 0.5, "amaranth": 0.2},
    {"beans": 0.3, "cowpea": 0.3, "maize": 0.4},
    {"groundnut": 0.25, "beans": 0.35, "sorghum": 0.4},
    {"cowpea": 0.5, "millet": 0.5},
]


def main() -> None:
    rng = np.random.default_rng(42)
    ids = load_ingredients().ids
    if ratings.ratings_path().exists():
        ratings.ratings_path().unlink()
    for b_idx, shares in enumerate(BLENDS):
        base = 3.0 + sum(PREFERENCE[k] * v for k, v in shares.items())
        for taster in range(4):
            vals = [int(np.clip(round(base + rng.normal(0, 0.7)), 1, 5)) for _ in range(3)]
            blend_id = "B" + "-".join(f"{k[:3]}{int(round(v * 100))}" for k, v in sorted(shares.items()))
            assert set(shares) <= set(ids)
            ratings.append(blend_id, shares, "synthetic-demo", *vals, source="synthetic")
    print(f"Wrote {len(BLENDS) * 4} SYNTHETIC ratings to {ratings.ratings_path()}")


if __name__ == "__main__":
    main()
