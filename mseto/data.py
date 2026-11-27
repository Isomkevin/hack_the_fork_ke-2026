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


@lru_cache(maxsize=1)
def load_ingredients() -> Ingredients:
    df = pd.read_csv(DATA_DIR / "ingredients.csv", dtype={"allergen": str}, keep_default_na=False)
    df = df.set_index("id")
    return Ingredients(df)


@lru_cache(maxsize=1)
def load_reference_pattern() -> dict:
    with open(DATA_DIR / "reference_pattern.json", encoding="utf-8") as fh:
        return json.load(fh)


def reference_vector() -> np.ndarray:
    pattern = load_reference_pattern()["pattern"]
    return np.array([pattern[aa] for aa in AMINO_ACIDS], dtype=float)
