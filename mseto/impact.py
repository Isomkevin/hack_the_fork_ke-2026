"""Impact calculator: what a blend means per child and across a feeding programme.

Every factor comes from data/references.json with its source label.
"""

from __future__ import annotations

from dataclasses import dataclass

from .data import load_ingredients, load_references


@dataclass
class Programme:
    learners: int = 1000
    days_per_term: int = 65  # ASSUMED: about 13 school weeks x 5 days
    terms_per_year: int = 3
    age_band: str = "4-8"


def ghg_per_portion(blend: dict) -> float:
    """kg CO2e for the protein in one portion, using Poore & Nemecek factors per 100 g protein."""
    ref = load_references()["ghg_kgco2e_per_100g_protein"]
    ing = load_ingredients().table
    total = 0.0
    for i, share in blend["shares"].items():
        protein_g = share * blend["portion_g"] * ing.loc[i, "protein_g"] / 100.0
        total += protein_g / 100.0 * ref["values"][ref["ingredient_category"][i]]
    return total


def impact(blend: dict, programme: Programme, baseline: dict | None = None) -> dict:
    refs = load_references()
    rda = refs["protein_rda_g_per_day"]["values"][programme.age_band]
    ghg = refs["ghg_kgco2e_per_100g_protein"]["values"]
    meals_year = programme.learners * programme.days_per_term * programme.terms_per_year
    protein = blend["protein_g_per_portion"]
    qprotein = blend["quality_protein_g_per_portion"]
    cost = blend["cost_kes_per_portion"]
    blend_ghg = ghg_per_portion(blend)

    def animal(product: str) -> float:
        return protein / 100.0 * ghg[product]

    out = {
        "programme": programme.__dict__,
        "per_child": {
            "protein_g": protein,
            "protein_pct_of_daily_need": round(100 * protein / rda, 1),
            "quality_protein_pct_of_daily_need": round(100 * qprotein / rda, 1),
            "daily_need_g": rda,
            "cost_kes_per_day": round(cost, 2),
            "cost_kes_per_term": round(cost * programme.days_per_term, 0),
            "cost_kes_per_year": round(cost * programme.days_per_term * programme.terms_per_year, 0),
        },
        "programme_year": {
            "meals": meals_year,
            "cost_kes": round(cost * meals_year),
            "quality_protein_kg": round(qprotein * meals_year / 1000, 1),
            "blend_kgco2e": round(blend_ghg * meals_year),
            "same_protein_from_beef_kgco2e": round(animal("Beef (beef herd)") * meals_year),
            "same_protein_from_poultry_kgco2e": round(animal("Poultry Meat") * meals_year),
        },
        "per_portion_kgco2e": {
            "blend": round(blend_ghg, 4),
            "beef_herd_same_protein": round(animal("Beef (beef herd)"), 3),
            "poultry_same_protein": round(animal("Poultry Meat"), 3),
        },
        "labels": {
            "daily_need": refs["protein_rda_g_per_day"]["label"],
            "ghg": refs["ghg_kgco2e_per_100g_protein"]["label"] + ". " + refs["ghg_kgco2e_per_100g_protein"]["soy_note"],
            "days_per_term": "ASSUMED (editable)",
        },
    }
    if baseline:
        b_cost, b_q = baseline["cost_kes_per_portion"], baseline["quality_protein_g_per_portion"]
        out["vs_baseline"] = {
            "baseline_name": baseline.get("name", "baseline"),
            "extra_quality_protein_g_per_child_day": round(qprotein - b_q, 2),
            "extra_quality_protein_kg_per_year": round((qprotein - b_q) * meals_year / 1000, 1),
            "extra_cost_kes_per_child_day": round(cost - b_cost, 2),
            "extra_cost_kes_per_year": round((cost - b_cost) * meals_year),
            "cost_per_quality_protein_g": round(cost / qprotein, 3) if qprotein else None,
            "baseline_cost_per_quality_protein_g": round(b_cost / b_q, 3) if b_q else None,
        }
    return out
