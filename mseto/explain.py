"""Spec sheet and plain-English explanation.

The LLM only writes; every number comes from nutrition.py. If Amazon Bedrock is
configured (MSETO_BEDROCK_MODEL_ID + AWS credentials) it rewrites the explanation;
otherwise a deterministic template is used, so the demo never depends on a network call.
"""

from __future__ import annotations

import json
import os

from .data import load_ingredients


def _names(shares: dict[str, float]) -> str:
    table = load_ingredients().table
    parts = [f"{int(round(v * 100))}% {table.loc[k, 'name']}" for k, v in sorted(shares.items(), key=lambda kv: -kv[1])]
    return ", ".join(parts)


def template_explanation(blend: dict, targets: dict) -> str:
    allergen = (
        f" Contains {', '.join(blend['allergens'])}: label it and offer an allergen-free alternative."
        if blend["allergens"]
        else " No groundnut or soy."
    )
    return (
        f"This blend ({_names(blend['shares'])}) gives {blend['protein_g_per_portion']} g protein per "
        f"{int(blend['portion_g'])} g dry portion with a PDCAAS of {blend['pdcaas']}, meaning "
        f"{blend['quality_protein_g_per_portion']} g of quality protein for KES {blend['cost_kes_per_portion']}. "
        f"The limiting amino acid is {blend['limiting_amino_acid']}; the grains and legumes cover each other's gaps. "
        f"Predicted liking is {blend['liking_mean']} ± {blend['liking_std']} on a 1–5 scale "
        f"({'a wide range: needs tasting' if blend['liking_std'] > 0.6 else 'a fairly confident prediction'})."
        f"{allergen}"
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
            "Explain in under 90 words why this legume-grain blend meets the targets, what limits it, "
            "and what to check in the next taste trial.\n\n"
            f"TARGETS: {json.dumps(targets)}\nBLEND: {json.dumps(blend)}"
        )
        resp = client.converse(
            modelId=model_id,
            messages=[{"role": "user", "content": [{"text": prompt}]}],
            inferenceConfig={"maxTokens": 300, "temperature": 0.2},
        )
        return resp["output"]["message"]["content"][0]["text"].strip()
    except Exception:  # never break the demo on a network or credentials issue
        return None


def spec_sheet(blend: dict, targets: dict) -> dict:
    table = load_ingredients().table
    recipe = [
        {
            "ingredient": table.loc[k, "name"],
            "share_pct": int(round(v * 100)),
            "grams_per_portion": round(v * blend["portion_g"], 1),
            "grams_per_10kg_batch": round(v * 10000),
            "data_label": table.loc[k, "composition_label"],
        }
        for k, v in sorted(blend["shares"].items(), key=lambda kv: -kv[1])
    ]
    llm = bedrock_explanation(blend, targets)
    return {
        "blend_id": blend.get("blend_id"),
        "recipe": recipe,
        "nutrition_label_per_portion": {
            "portion_g_dry": blend["portion_g"],
            "energy_kcal": blend["energy_kcal_per_portion"],
            "protein_g": blend["protein_g_per_portion"],
            "iron_mg": blend["iron_mg_per_portion"],
            "zinc_mg": blend["zinc_mg_per_portion"],
            "pdcaas": blend["pdcaas"],
        },
        "cost": {"kes_per_kg": blend["cost_kes_per_kg"], "kes_per_portion": blend["cost_kes_per_portion"]},
        "allergens": blend["allergens"],
        "explanation": llm or template_explanation(blend, targets),
        "explanation_source": "Amazon Bedrock (numbers supplied by the engine)" if llm else "Template (deterministic)",
        "limits": [
            "Composition and prices are labelled in data/ingredients.csv; ASSUMED values are not yet verified.",
            "Texture, cooking behaviour and shelf life are not lab-validated.",
            "Liking predictions depend on the ratings collected so far.",
        ],
    }
