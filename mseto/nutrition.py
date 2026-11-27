"""Deterministic nutrition, protein-quality (PDCAAS), mineral-absorption, cooking and cost calculations.

Everything here is plain arithmetic on labelled data: high confidence, no AI.
The AI lives in taste.py, optimise.py and trials.py.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass

import numpy as np

from .data import AMINO_ACIDS, Ingredients, load_reference_pattern, load_references, reference_vector

TRACE = 0.03  # shares below 3% are dropped from recipes and ignored for cooking time


@dataclass
class Settings:
    portion_g: float = 100.0
    product_format: str = "flour"  # "flour" or "whole"
    processing_kes_per_kg: float | None = None  # None -> the format's default
    fuel_kes_per_hour_per_100: float | None = None  # None -> reference default

    def processing(self) -> float:
        if self.processing_kes_per_kg is not None:
            return self.processing_kes_per_kg
        return load_references()["formats"][self.product_format]["processing_kes_per_kg"]

    def fuel_rate(self) -> float:
        if self.fuel_kes_per_hour_per_100 is not None:
            return self.fuel_kes_per_hour_per_100
        return load_references()["fuel"]["kes_per_hour_per_100_portions"]


@dataclass
class BlendResult:
    shares: dict[str, float]
    portion_g: float
    product_format: str
    protein_g_per_100g: float
    protein_g_per_portion: float
    energy_kcal_per_portion: float
    fat_g_per_portion: float
    fibre_g_per_portion: float
    iron_mg_per_portion: float
    zinc_mg_per_portion: float
    vita_rae_ug_per_portion: float
    phytate_mg_per_portion: float | None
    phytate_iron_ratio: float | None
    phytate_zinc_ratio: float | None
    phytate_complete: bool
    iron_absorption_flag: str
    zinc_absorption_flag: str
    amino_acid_scores: dict[str, float]
    limiting_amino_acid: str
    digestibility: float
    pdcaas: float
    quality_protein_g_per_portion: float
    soak_h: float
    cook_min: float
    ingredient_kes_per_portion: float
    processing_kes_per_portion: float
    fuel_kes_per_portion: float
    cost_kes_per_kg: float
    cost_kes_per_portion: float
    quality_protein_g_per_kes: float
    allergens: list[str]

    def to_dict(self) -> dict:
        return asdict(self)


def normalise(weights: np.ndarray) -> np.ndarray:
    weights = np.clip(np.asarray(weights, dtype=float), 0.0, None)
    total = weights.sum()
    if total <= 0:
        return np.full_like(weights, 1.0 / len(weights))
    return weights / total


def cooking(w: np.ndarray, ing: Ingredients, fmt: str) -> tuple[float, float]:
    """(soak hours, cook minutes). Whole blends cook as long as their slowest ingredient."""
    fmt_ref = load_references()["formats"][fmt]
    if fmt == "flour":
        return float(fmt_ref["soak_h"]), float(fmt_ref["cook_min"])
    used = w >= TRACE
    if not used.any():
        used = w > 0
    return float(ing.vector("soak_h")[used].max()), float(ing.vector("cook_min_whole")[used].max())


def _flag(ratio: float | None, limit: float, complete: bool) -> str:
    if ratio is None:
        return "unknown"
    if ratio > limit:
        return "inhibited" + ("" if complete else " (lower bound)")
    return "ok" if complete else "ok (incomplete data)"


def evaluate(weights: np.ndarray, ingredients: Ingredients, settings: Settings | None = None) -> BlendResult:
    """Evaluate a blend. `weights` are mass shares of the dry ingredients."""
    s = settings or Settings()
    w = normalise(weights)
    protein = ingredients.vector("protein_g")  # g per 100 g
    protein_contrib = w * protein
    protein_100g = float(protein_contrib.sum())

    if protein_100g > 0:
        aa_profile = (protein_contrib[:, None] * ingredients.amino_matrix()).sum(axis=0) / protein_100g
        digestibility = float((protein_contrib * ingredients.vector("digestibility")).sum() / protein_100g)
    else:
        aa_profile = np.zeros(len(AMINO_ACIDS))
        digestibility = 0.0

    ratios = aa_profile / reference_vector()
    limiting_idx = int(np.argmin(ratios))
    pdcaas = float(min(1.0, ratios[limiting_idx])) * digestibility  # PDCAAS truncates at 1.0

    f = s.portion_g / 100.0
    per100 = lambda col: float((w * ingredients.vector(col)).sum())  # noqa: E731
    iron, zinc = per100("iron_mg") * f, per100("zinc_mg") * f

    # Phytate: missing values (NaN) make the total a lower bound
    phy = ingredients.vector("phytate_mg")
    used = w > 1e-6
    complete = bool(np.all(~np.isnan(phy[used])))
    phytate = float(np.nansum(w * phy)) * f
    refs = load_references()["phytate_thresholds"]
    mm = refs["molar_mass"]
    phy_fe = (phytate / mm["phytate"]) / (iron / mm["iron"]) if iron > 0 else None
    phy_zn = (phytate / mm["phytate"]) / (zinc / mm["zinc"]) if zinc > 0 else None

    soak_h, cook_min = cooking(w, ingredients, s.product_format)
    ingredient_cost = per100("price_kes_per_kg") * s.portion_g / 1000.0
    processing_cost = s.processing() * s.portion_g / 1000.0
    fuel_cost = (cook_min / 60.0) * s.fuel_rate() / 100.0
    cost_portion = ingredient_cost + processing_cost + fuel_cost
    quality_protein = protein_100g * f * pdcaas

    allergens = sorted({a for a, share in zip(ingredients.table["allergen"], w) if a and share > 1e-6})
    names = load_reference_pattern()["names"]
    r2 = lambda x: None if x is None or (isinstance(x, float) and math.isnan(x)) else round(x, 2)  # noqa: E731
    return BlendResult(
        shares={i: round(float(v), 4) for i, v in zip(ingredients.ids, w) if v > 1e-6},
        portion_g=s.portion_g,
        product_format=s.product_format,
        protein_g_per_100g=round(protein_100g, 2),
        protein_g_per_portion=round(protein_100g * f, 2),
        energy_kcal_per_portion=round(per100("energy_kcal") * f, 1),
        fat_g_per_portion=round(per100("fat_g") * f, 2),
        fibre_g_per_portion=round(per100("fibre_g") * f, 2),
        iron_mg_per_portion=round(iron, 2),
        zinc_mg_per_portion=round(zinc, 2),
        vita_rae_ug_per_portion=round(per100("vita_rae_ug") * f, 1),
        phytate_mg_per_portion=round(phytate, 1),
        phytate_iron_ratio=r2(phy_fe),
        phytate_zinc_ratio=r2(phy_zn),
        phytate_complete=complete,
        iron_absorption_flag=_flag(phy_fe, refs["phytate_iron_max"], complete),
        zinc_absorption_flag=_flag(phy_zn, refs["phytate_zinc_max"], complete),
        amino_acid_scores={aa: round(float(r), 3) for aa, r in zip(AMINO_ACIDS, ratios)},
        limiting_amino_acid=names[AMINO_ACIDS[limiting_idx]],
        digestibility=round(digestibility, 3),
        pdcaas=round(pdcaas, 3),
        quality_protein_g_per_portion=round(quality_protein, 2),
        soak_h=soak_h,
        cook_min=cook_min,
        ingredient_kes_per_portion=round(ingredient_cost, 2),
        processing_kes_per_portion=round(processing_cost, 2),
        fuel_kes_per_portion=round(fuel_cost, 2),
        cost_kes_per_kg=round(cost_portion * 1000.0 / s.portion_g, 2),
        cost_kes_per_portion=round(cost_portion, 2),
        quality_protein_g_per_kes=round(quality_protein / cost_portion, 3) if cost_portion > 0 else 0.0,
        allergens=allergens,
    )
