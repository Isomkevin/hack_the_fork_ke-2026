"""Load the labelled datasets that every calculation depends on."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
AMINO_ACIDS = ["his", "ile", "leu", "lys", "saa", "aaa", "thr", "trp", "val"]


@dataclass(frozen=True)
class Ingredients:
    table: pd.DataFrame  # one row per ingredient, indexed by id

    @property
    def ids(self) -> list[str]:
        return list(self.table.index)

    def subset(self, ids: list[str]) -> "Ingredients":
        return Ingredients(self.table.loc[ids])

    def vector(self, column: str) -> np.ndarray:
        return self.table[column].to_numpy(dtype=float)

    def amino_matrix(self) -> np.ndarray:
        """Shape (n_ingredients, n_amino_acids), in mg per g of protein."""
        return self.table[AMINO_ACIDS].to_numpy(dtype=float)

    def with_overrides(self, settings: dict | None) -> "Ingredients":
        """Apply the developer's own prices and share limits (labelled as 'user-entered')."""
        if not settings:
            return self
        t = self.table.copy()
        for ing_id, s in settings.items():
            if ing_id not in t.index or not s:
                continue
            if s.get("price") is not None:
                t.loc[ing_id, "price_kes_per_kg"] = float(s["price"])
                t.loc[ing_id, "price_label"] = "USER-ENTERED"
                t.loc[ing_id, "price_date"] = s.get("price_date", "")
            if s.get("max") is not None:
                t.loc[ing_id, "max_share"] = float(s["max"])
            t.loc[ing_id, "min_share"] = float(s.get("min") or 0.0)
        return Ingredients(t)

    def min_shares(self) -> np.ndarray:
        if "min_share" not in self.table:
            return np.zeros(len(self.table))
        return self.table["min_share"].fillna(0.0).to_numpy(dtype=float)


@lru_cache(maxsize=1)
def _load_table() -> pd.DataFrame:
    df = pd.read_csv(
        DATA_DIR / "ingredients.csv",
        dtype={"allergen": str, "kenfct_code": str, "price_date": str},
        keep_default_na=False,
        na_values={"phytate_mg": [""]},
    )
    df["phytate_mg"] = pd.to_numeric(df["phytate_mg"], errors="coerce")
    df["min_share"] = 0.0
    return df.set_index("id")


def load_ingredients() -> Ingredients:
    return Ingredients(_load_table().copy())


@lru_cache(maxsize=1)
def load_reference_pattern() -> dict:
    with open(DATA_DIR / "reference_pattern.json", encoding="utf-8") as fh:
        return json.load(fh)


@lru_cache(maxsize=1)
def load_references() -> dict:
    with open(DATA_DIR / "references.json", encoding="utf-8") as fh:
        return json.load(fh)


def reference_vector() -> np.ndarray:
    pattern = load_reference_pattern()["pattern"]
    return np.array([pattern[aa] for aa in AMINO_ACIDS], dtype=float)
