"""Deterministic nutrition, protein-quality (PDCAAS) and cost calculations.

Everything here is plain arithmetic on labelled data: high confidence, no AI.
The AI lives in taste.py, optimise.py and trials.py.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from .data import AMINO_ACIDS, Ingredients, load_reference_pattern, reference_vector


@dataclass
class BlendResult:
    shares: dict[str, float]
    portion_g: float
    protein_g_per_100g: float
    protein_g_per_portion: float
    energy_kcal_per_portion: float
    iron_mg_per_portion: float
    zinc_mg_per_portion: float
    amino_acid_scores: dict[str, float]
    limiting_amino_acid: str
    digestibility: float
    pdcaas: float
    quality_protein_g_per_portion: float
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


def evaluate(
    weights: np.ndarray,
    ingredients: Ingredients,
    portion_g: float = 100.0,
    processing_kes_per_kg: float = 20.0,
) -> BlendResult:
    """Evaluate a blend. `weights` are mass shares of the dry ingredients."""
    w = normalise(weights)
    protein = ingredients.vector("protein_g")  # g per 100 g
    protein_contrib = w * protein  # g protein per 100 g of blend from each ingredient
    protein_100g = float(protein_contrib.sum())

    # Protein-weighted amino-acid profile (mg per g of blend protein)
    if protein_100g > 0:
        aa_profile = (protein_contrib[:, None] * ingredients.amino_matrix()).sum(axis=0) / protein_100g
        digestibility = float((protein_contrib * ingredients.vector("digestibility")).sum() / protein_100g)
    else:
        aa_profile = np.zeros(len(AMINO_ACIDS))
        digestibility = 0.0

    ratios = aa_profile / reference_vector()
    limiting_idx = int(np.argmin(ratios))
    amino_score = float(min(1.0, ratios[limiting_idx]))  # PDCAAS truncates at 1.0
    pdcaas = amino_score * digestibility

    factor = portion_g / 100.0
    protein_portion = protein_100g * factor
    cost_kg = float((w * ingredients.vector("price_kes_per_kg")).sum()) + processing_kes_per_kg
    cost_portion = cost_kg * portion_g / 1000.0
    quality_protein = protein_portion * pdcaas

    allergens = sorted(
        {a for a, share in zip(ingredients.table["allergen"], w) if a and share > 1e-6}
    )

    names = load_reference_pattern()["names"]
    return BlendResult(
        shares={i: round(float(s), 4) for i, s in zip(ingredients.ids, w) if s > 1e-6},
        portion_g=portion_g,
        protein_g_per_100g=round(protein_100g, 2),
        protein_g_per_portion=round(protein_portion, 2),
        energy_kcal_per_portion=round(float((w * ingredients.vector("energy_kcal")).sum()) * factor, 1),
        iron_mg_per_portion=round(float((w * ingredients.vector("iron_mg")).sum()) * factor, 2),
        zinc_mg_per_portion=round(float((w * ingredients.vector("zinc_mg")).sum()) * factor, 2),
        amino_acid_scores={aa: round(float(r), 3) for aa, r in zip(AMINO_ACIDS, ratios)},
        limiting_amino_acid=names[AMINO_ACIDS[limiting_idx]],
        digestibility=round(digestibility, 3),
        pdcaas=round(pdcaas, 3),
        quality_protein_g_per_portion=round(quality_protein, 2),
        cost_kes_per_kg=round(cost_kg, 2),
        cost_kes_per_portion=round(cost_portion, 2),
        quality_protein_g_per_kes=round(quality_protein / cost_portion, 3) if cost_portion > 0 else 0.0,
        allergens=allergens,
    )
