"""Spec sheet and plain-English explanation.

The LLM only writes; every number comes from nutrition.py. If Amazon Bedrock is
configured (MSETO_BEDROCK_MODEL_ID + AWS credentials) it rewrites the explanation;
otherwise a deterministic template is used, so the demo never depends on a network call.
"""

from __future__ import annotations

import json
import os

from .data import load_ingredients, load_references


def _names(shares: dict[str, float]) -> str:
    table = load_ingredients().table
    return ", ".join(f"{int(round(v * 100))}% {table.loc[k, 'name']}" for k, v in sorted(shares.items(), key=lambda kv: -kv[1]))


def template_explanation(blend: dict) -> str:
    allergen = (
        f" Contains {', '.join(blend['allergens'])}: label it and offer an allergen-free alternative."
        if blend["allergens"] else " No groundnut or soy."
    )
    minerals = []
    if blend["iron_absorption_flag"].startswith("inhibited"):
        minerals.append(f"phytate:iron is {blend['phytate_iron_ratio']} (above 1), so little iron will be absorbed")
    if blend["zinc_absorption_flag"].startswith("inhibited"):
        minerals.append(f"phytate:zinc is {blend['phytate_zinc_ratio']} (above 15), so zinc absorption is low")
    mineral_txt = (
        " Mineral caution: " + "; ".join(minerals) + ". Soaking, germinating or fermenting the grains lowers phytate."
        if minerals else ""
    )
    vita = " Vitamin A is close to zero, so pair the blend with vitamin A-rich foods or fortify it." if blend["vita_rae_ug_per_portion"] < 50 else ""
    soak = f" after {int(blend['soak_h'])} h soaking" if blend["soak_h"] else ""
    return (
        f"This blend ({_names(blend['shares'])}) gives {blend['protein_g_per_portion']} g protein per "
        f"{int(blend['portion_g'])} g dry portion with a PDCAAS of {blend['pdcaas']}, so "
        f"{blend['quality_protein_g_per_portion']} g of quality protein for KES {blend['cost_kes_per_portion']} all-in "
        f"(ingredients {blend['ingredient_kes_per_portion']}, processing {blend['processing_kes_per_portion']}, fuel {blend['fuel_kes_per_portion']}). "
        f"The limiting amino acid is {blend['limiting_amino_acid']}. Cooking: {int(blend['cook_min'])} min{soak}. "
        f"Predicted liking ({'adults' if blend.get('audience') == 'adult' else 'children'}) is {blend['liking_mean']} ± {blend['liking_std']} on a 1–5 scale "
        f"({'wide: needs tasting' if blend['liking_std'] > 0.5 else 'fairly confident'})."
        f"{mineral_txt}{vita}{allergen}"
    )


def bedrock_explanation(blend: dict, targets: dict) -> str | None:
    model_id = os.getenv("MSETO_BEDROCK_MODEL_ID")
    if not model_id:
        return None
    try:
        import boto3  # optional dependency

        client = boto3.client("bedrock-runtime", region_name=os.getenv("AWS_REGION", "us-east-1"))
        prompt = (
            "You write short, plain-English explanations for a Kenyan food product developer. "
            "Use ONLY the numbers in the JSON. Do not invent any number, source or claim. "
            "In under 110 words explain why this legume-grain blend meets the targets, its limits "
            "(minerals, vitamin A, allergens) and what to check in the next taste trial.\n\n"
            f"TARGETS: {json.dumps(targets)}\nBLEND: {json.dumps(blend)}"
        )
        resp = client.converse(
            modelId=model_id,
            messages=[{"role": "user", "content": [{"text": prompt}]}],
            inferenceConfig={"maxTokens": 350, "temperature": 0.2},
        )
        return resp["output"]["message"]["content"][0]["text"].strip()
    except Exception:  # never break the demo on a network or credentials issue
        return None


def spec_sheet(blend: dict, targets: dict) -> dict:
    ing = load_ingredients()
    table = ing.table
    refs = load_references()
    recipe = [
        {
            "id": k,
            "ingredient": table.loc[k, "name"],
            "kenfct_code": table.loc[k, "kenfct_code"],
            "share_pct": int(round(v * 100)),
            "grams_per_portion": round(v * blend["portion_g"], 1),
            "kg_per_100kg_batch": round(v * 100, 1),
            "price_kes_per_kg": float(table.loc[k, "price_kes_per_kg"]),
            "composition_label": table.loc[k, "composition_label"],
            "amino_label": table.loc[k, "amino_label"],
            "price_label": table.loc[k, "price_label"],
        }
        for k, v in sorted(blend["shares"].items(), key=lambda kv: -kv[1])
    ]
    llm = bedrock_explanation(blend, targets)
    return {
        "blend_id": blend.get("blend_id"),
        "name": blend.get("name"),
        "format": refs["formats"][blend["product_format"]]["name"],
        "recipe": recipe,
        "nutrition_label_per_portion": {
            "portion_g_dry": blend["portion_g"],
            "energy_kcal": blend["energy_kcal_per_portion"],
            "protein_g": blend["protein_g_per_portion"],
            "quality_protein_g": blend["quality_protein_g_per_portion"],
            "fat_g": blend["fat_g_per_portion"],
            "fibre_g": blend["fibre_g_per_portion"],
            "iron_mg": blend["iron_mg_per_portion"],
            "zinc_mg": blend["zinc_mg_per_portion"],
            "vitamin_a_rae_ug": blend["vita_rae_ug_per_portion"],
            "phytate_mg": blend["phytate_mg_per_portion"],
            "pdcaas": blend["pdcaas"],
            "limiting_amino_acid": blend["limiting_amino_acid"],
        },
        "minerals": {
            "phytate_iron_ratio": blend["phytate_iron_ratio"],
            "phytate_zinc_ratio": blend["phytate_zinc_ratio"],
            "iron_flag": blend["iron_absorption_flag"],
            "zinc_flag": blend["zinc_absorption_flag"],
            "thresholds": "phytate:iron < 1, phytate:zinc < 15",
        },
        "cooking": {"soak_h": blend["soak_h"], "cook_min": blend["cook_min"]},
        "cost": {
            "ingredients_kes_per_portion": blend["ingredient_kes_per_portion"],
            "processing_kes_per_portion": blend["processing_kes_per_portion"],
            "fuel_kes_per_portion": blend["fuel_kes_per_portion"],
            "kes_per_portion": blend["cost_kes_per_portion"],
            "kes_per_kg": blend["cost_kes_per_kg"],
        },
        "allergens": blend["allergens"],
        "taste": {"audience": blend.get("audience"), "liking_mean": blend.get("liking_mean"), "liking_std": blend.get("liking_std")},
        "explanation": llm or template_explanation(blend),
        "explanation_source": "Amazon Bedrock (numbers supplied by the engine)" if llm else "Template (deterministic)",
        "limits": [
            "Composition, phytate and most amino acids: Kenya Food Composition Tables 2018. Amino acids for cowpea, pigeon pea, soybean, millet and amaranth are literature values.",
            "Digestibility, cooking times, processing and fuel costs are stated assumptions.",
            "Texture, cooking behaviour and shelf life are not lab-validated.",
            "Phytate reduction from soaking, germination or fermentation is not modelled.",
            "Liking predictions depend on the ratings collected so far.",
        ],
    }
