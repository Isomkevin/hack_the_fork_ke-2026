# Methodology

How every number in Mseto Lab is produced, and how far to trust it. Each section names the source file so you can check the code.

Throughout, a **blend** is a set of mass shares of dry ingredients that sum to 1. A **portion** is a dry mass (default 100 g).

## 1. Nutrition and cost (`mseto/nutrition.py`)

Deterministic arithmetic over `data/ingredients.csv`. No machine learning.

Let `w_i` be the share of ingredient `i`, `p_i` its protein (g per 100 g), and `portion_g` the portion size.

| Quantity | Formula |
| --- | --- |
| Protein per 100 g of blend | `P = Σ w_i · p_i` |
| Protein per portion | `P · portion_g / 100` |
| Energy, iron, zinc per portion | `Σ w_i · value_i · portion_g / 100` |
| Cost per kg | `Σ w_i · price_i + processing_kes_per_kg` |
| Cost per portion | `cost_per_kg · portion_g / 1000` |
| Quality protein per portion | `protein_per_portion · PDCAAS` |
| Quality protein per KES | `quality_protein_per_portion / cost_per_portion` |
| Allergens | Allergen flag of every ingredient with a share above 0 |

All values are for the **dry** ingredients. Water, cooking yield and cooking losses are not modelled. Weights are clipped at zero and normalised to sum to 1 before evaluation.

## 2. Protein quality: PDCAAS (`nutrition.py`)

PDCAAS (Protein Digestibility-Corrected Amino Acid Score) measures how well a protein covers human amino-acid needs.

1. **Blend amino-acid profile.** Weight each ingredient's amino-acid profile (mg per g of protein) by its share of the blend's protein:
   `a_k = Σ (w_i · p_i · a_ik) / P`
2. **Amino-acid ratios.** Divide by the reference pattern: `r_k = a_k / ref_k`. The reference is the FAO/WHO 1991 pattern for children aged 2–5 (`data/reference_pattern.json`).
3. **Amino-acid score.** `score = min(1, min_k r_k)`. The amino acid with the smallest ratio is the **limiting amino acid**. The score is capped at 1, as PDCAAS requires.
4. **Digestibility.** Protein-weighted true digestibility: `D = Σ (w_i · p_i · d_i) / P`.
5. **PDCAAS** `= score · D`.

The nine amino-acid columns are histidine (`his`), isoleucine (`ile`), leucine (`leu`), lysine (`lys`), methionine + cysteine (`saa`), phenylalanine + tyrosine (`aaa`), threonine (`thr`), tryptophan (`trp`) and valine (`val`).

**Why blends work:** cereals are low in lysine and legumes are low in sulphur amino acids (methionine + cysteine). Mixed in the right proportions they cover each other's gap, so a blend can score much higher than either part. This is checked in `tests/test_engine.py` (`test_complementation_beats_either_part`).

**Confidence:** the arithmetic is exact, but the inputs are typical published values, not measurements of Kenyan varieties. See [Data and labels](../data/README.md).

## 3. Blend optimiser (`mseto/optimise.py`)

A multi-objective search with **NSGA-II** (from `pymoo`). It looks for the trade-off curve between protein quality, cost and taste, rather than one "best" blend.

### Problem definition

| Item | Definition |
| --- | --- |
| Decision variables | One share in [0, 1] per allowed ingredient, normalised to sum to 1 before scoring |
| Objectives | Maximise PDCAAS, minimise cost per portion, maximise predicted liking |
| Constraints | Protein per portion ≥ target; PDCAAS ≥ target; cost per portion ≤ target; legume share ≥ minimum; each ingredient ≤ its `max_share` |
| Allowed ingredients | All ingredients, minus any in `exclude_ingredients` and any whose allergen is in `exclude_allergens` |
| Search size | Population 80, 120 generations, fixed seed 1, so the same inputs give the same answer |

Soybean and groundnut are in the `legume` group, so they count towards the minimum legume share.

### Post-processing

1. **Make it cookable.** Round shares to whole percentages, drop any ingredient under 3%, clamp to `max_share`, renormalise, and adjust the largest share so the total is exactly 100%.
2. **De-duplicate** identical recipes.
3. **Re-check** protein, PDCAAS and cost on the rounded recipe. Rounded recipes that miss a target are discarded. (The legume-share and `max_share` limits are enforced during the search, not re-checked after rounding.)
4. **Rank** by quality protein per KES.
5. **Thin out** near-identical blends. Distance is half the L1 distance between recipes (0 = identical, 1 = nothing in common). Blends closer than 0.12 to one already kept are skipped, and at most 24 are returned.

### When there is no answer

- **No feasible blend found:** the message says "No blend meets all targets. Relax a target and try again."
- **Found, but rounding broke a target:** "Rounded recipes miss a target. Relax a target slightly."
- The API then re-runs a random search with the PDCAAS target removed and reports the highest PDCAAS reachable with the current protein, cost, legume and allergen limits. If even that fails, it says no recipe meets the protein and cost targets together.

## 4. Taste model (`mseto/taste.py`)

Predicts **overall liking** on a 1–5 scale, with an uncertainty range.

| Item | Detail |
| --- | --- |
| Method | Gaussian process regression (scikit-learn) |
| Inputs | The share of every ingredient (9 features) |
| Target | Liking = mean of the three face-scale answers (taste, texture, would eat again) |
| Kernel | `ConstantKernel × RBF(length scale 0.3, bounds 0.1–5) + WhiteKernel(noise 0.3, bounds 0.001–2)`, with `normalize_y=True` |
| Output | Predicted mean, clipped to [1, 5], and the model's predictive standard deviation |

**Behaviour as ratings arrive**

| Number of ratings | What the model does |
| --- | --- |
| 0–2 | No model. Every blend gets the prior: **3.0 ± 1.0**. The UI says "Prior only". |
| 3 or more | Gaussian process trained on all ratings. |
| 10 or more | Also reports **5-fold cross-validated mean absolute error** (MAE), in rating points. |

**Things to know**

- The model trains on **all rows in the ratings file, synthetic and measured alike**. Synthetic rows make the demo look trained. Delete them for real use (see [`data/README.md`](../data/README.md)). The model summary reports how many ratings are measured.
- The model is **retrained from the file on every request** that needs it. Nothing is cached.
- The uncertainty is the Gaussian process's own estimate, not a guarantee. With a small panel it can be over-confident.
- It predicts liking for blends near ones that were rated. Far from any rating, the uncertainty is wide.

## 5. Next-trial picker (`mseto/trials.py`)

Chooses **3 blends** for the Taste Partner to cook next, using active learning so each tasting round teaches the model as much as possible.

| Role | Rule | Purpose |
| --- | --- | --- |
| **Best bet** | Highest predicted liking among feasible blends (ties broken by quality protein per KES) | Exploit what the model knows |
| **Safe choice** | Highest *mean − standard deviation* | Least likely to be rejected |
| **Learning blend** | Highest predictive standard deviation across the feasible blends **and** a pool of up to 3000 random feasible recipes, ties broken by expected improvement | Explore where the model is least sure |

- Each pick must differ from the ones already chosen by at least **20%** of composition (`MIN_GAP = 0.2`). A role is skipped if nothing qualifies, so fewer than 3 picks can be returned.
- **Expected improvement** is shown for every candidate: `EI = (μ − best − ξ)·Φ(z) + σ·φ(z)`, with `z = (μ − best − ξ) / σ` and `ξ = 0.05`. `best` is the highest liking rated so far, or 3.0 if there are no ratings.
- The random exploration pool draws recipes of 2–4 ingredients from a Dirichlet distribution, applies the same rounding, and keeps those that meet every target.

## 6. Explainer and spec sheet (`mseto/explain.py`)

The spec sheet has: recipe (percent, grams per portion, grams per 10 kg batch, data label), nutrition label, cost, allergens, a plain-English explanation and a list of limits.

The explanation comes from one of two sources, reported in `explanation_source`:

1. **Amazon Bedrock**, when `MSETO_BEDROCK_MODEL_ID` is set. The Bedrock Converse API gets the targets and the blend as JSON, with instructions to use only those numbers, in under 90 words. Settings: 300 max tokens, temperature 0.2. Region comes from `AWS_REGION` (default `us-east-1`).
2. **A deterministic template**, used when Bedrock is not configured or any call fails. The failure is swallowed on purpose so the demo never breaks.

The engine does not automatically verify that the LLM text repeats the supplied numbers correctly. Review LLM-written explanations before sharing them.

## 7. Baseline for comparison

`/api/optimise` also evaluates a **githeri-style 50% beans / 50% maize** blend with the same nutrition and cost maths. The dashboard shows it as a grey diamond on the trade-off chart, so developers can see what the optimiser adds over a familiar staple.

## Known limits

- Composition, amino-acid values and prices are typical or assumed values until replaced (see `data/README.md`).
- PDCAAS uses reference digestibility, not measurements of Kenyan varieties.
- Nutrition and cost are per dry portion. Cooking yield, water and losses are not modelled.
- Texture, cooking behaviour and shelf life are not modelled or lab-validated.
- Taste predictions are only as good as the ratings collected. A pilot panel is a small sample.
- The optimiser uses a fixed seed and search size, so it is repeatable but not exhaustive.
