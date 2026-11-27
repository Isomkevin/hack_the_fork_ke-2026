# API reference

Base URL: `http://localhost:8000` locally, or `https://mseto-lab.onrender.com` for the hosted demo.

All endpoints accept and return JSON, except the two page routes. FastAPI also serves interactive documentation at **`/docs`** (Swagger UI) and the OpenAPI schema at **`/openapi.json`**.

There is **no authentication**. Anyone who can reach the URL can read and add ratings. Do not expose a deployment with real participant data publicly without adding access control.

## Summary

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Liveness check |
| GET | `/api/ingredients` | Ingredient table, data labels, reference pattern |
| POST | `/api/optimise` | Design blends from targets and pick the next 3 to cook |
| POST | `/api/evaluate` | Nutrition, PDCAAS, cost and predicted liking for any recipe |
| POST | `/api/spec` | Spec sheet for a recipe |
| GET | `/api/ratings` | All ratings, a summary and the taste-model status |
| POST | `/api/ratings` | Add a Taste Partner rating |
| GET | `/` | Dashboard (HTML) |
| GET | `/rate` | Taste Partner rating form (HTML). Optional query: `b` (blend id), `s` (shares as JSON) |
| GET | `/static/*` | Files from `web/` |

## Common objects

### Ingredient ids

`beans`, `cowpea`, `pigeonpea`, `groundnut`, `soybean`, `maize`, `sorghum`, `millet`, `amaranth`. The authoritative list is `data/ingredients.csv`, also returned by `GET /api/ingredients`.

### Shares

A JSON object mapping ingredient id to a number, for example `{"beans": 0.5, "maize": 0.5}`. Values are normalised to sum to 1 when evaluated, so `{"beans": 1, "maize": 1}` means 50/50.

### Blend object

Returned by `/api/optimise` (in `blends`, `next_trials`) and `/api/evaluate`.

| Field | Type | Meaning |
| --- | --- | --- |
| `shares` | object | Normalised mass share per ingredient (only ingredients above 0) |
| `portion_g` | number | Dry portion size in grams |
| `protein_g_per_100g` | number | Protein per 100 g of dry blend |
| `protein_g_per_portion` | number | Protein per portion |
| `energy_kcal_per_portion` | number | Energy per portion |
| `iron_mg_per_portion` | number | Iron per portion |
| `zinc_mg_per_portion` | number | Zinc per portion |
| `amino_acid_scores` | object | Ratio to the reference pattern per amino acid (`his`, `ile`, `leu`, `lys`, `saa`, `aaa`, `thr`, `trp`, `val`). 1.0 or more means the need is met. |
| `limiting_amino_acid` | string | Name of the amino acid with the lowest ratio |
| `digestibility` | number | Protein-weighted digestibility, 0–1 |
| `pdcaas` | number | Protein Digestibility-Corrected Amino Acid Score, 0–1 |
| `quality_protein_g_per_portion` | number | Protein per portion × PDCAAS |
| `cost_kes_per_kg` | number | Ingredient plus processing cost per kg |
| `cost_kes_per_portion` | number | Cost per portion in KES |
| `quality_protein_g_per_kes` | number | Quality protein per KES |
| `allergens` | string[] | Allergens present (`groundnut`, `soy`) |
| `blend_id` | string | Short id such as `Bbea50-mai50` (added by `/api/optimise` and `/api/spec`) |
| `liking_mean` | number | Predicted liking, 1–5 |
| `liking_std` | number | Uncertainty of the prediction (± range) |

Formulas are in [methodology.md](methodology.md).

### Taste model info

| Field | Meaning |
| --- | --- |
| `trained` | `false` until there are at least 3 ratings |
| `n_ratings` | Total ratings used (synthetic and measured) |
| `n_measured` | How many of them are measured |
| `cv_mae` | 5-fold cross-validated mean absolute error, or `null` with fewer than 10 ratings |
| `method` | Description of the model |
| `note` | Plain-language status |

### Ratings summary

`{"total", "measured", "synthetic", "panels": [...], "blends_rated"}`. `panels` lists panel names from measured ratings only.

## `GET /api/health`

```json
{ "ok": true, "version": "0.1.0" }
```

## `GET /api/ingredients`

Returns every ingredient row, including the data labels, and the reference pattern.

```json
{
  "ingredients": [
    {
      "id": "beans", "name": "Common beans (dry)", "group": "legume",
      "protein_g": 22.0, "energy_kcal": 335, "iron_mg": 5.0, "zinc_mg": 2.8,
      "his": 30, "ile": 44, "leu": 80, "lys": 69, "saa": 21, "aaa": 85, "thr": 42, "trp": 12, "val": 52,
      "digestibility": 0.78, "price_kes_per_kg": 160, "allergen": "", "max_share": 0.8,
      "composition_label": "ASSUMED-verify-KenFCT2018",
      "amino_label": "REFERENCE-verify-FAO-INFOODS",
      "price_label": "ASSUMED-replace-with-market-data"
    }
  ],
  "reference_pattern": { "name": "...", "label": "SOURCED-FAO-WHO-1991", "pattern": { "lys": 58 }, "names": { "lys": "Lysine" } }
}
```

(Abbreviated. The real response lists all ingredients and all pattern entries.)

## `POST /api/optimise`

Searches for blends that meet the targets and picks the next 3 to cook. Every field is optional. Defaults and limits:

| Field | Default | Allowed | Meaning |
| --- | --- | --- | --- |
| `min_protein_g_per_portion` | 15 | 0–60 | Minimum protein per portion (g) |
| `min_pdcaas` | 0.85 | 0–1 | Minimum protein quality |
| `max_cost_kes_per_portion` | 25 | above 0, up to 500 | Maximum cost per portion (KES) |
| `portion_g` | 100 | above 10, up to 500 | Dry portion size (g) |
| `processing_kes_per_kg` | 20 | 0–500 | Assumed processing cost (KES per kg) |
| `exclude_allergens` | `[]` | `"groundnut"`, `"soy"` | Drop every ingredient with these allergens |
| `exclude_ingredients` | `[]` | ingredient ids | Drop these ingredients |
| `min_legume_share` | 0.3 | 0–1 | Minimum combined share of legumes |

The dashboard sliders use narrower ranges than the API accepts (for example protein 8–30 g).

```bash
curl -s -X POST https://mseto-lab.onrender.com/api/optimise \
  -H "Content-Type: application/json" \
  -d '{"min_protein_g_per_portion": 15, "min_pdcaas": 0.8, "max_cost_kes_per_portion": 25, "exclude_allergens": ["groundnut"]}'
```

**Response (feasible)**

| Field | Meaning |
| --- | --- |
| `feasible` | `true` |
| `message` | For example "12 distinct trade-off blends found." |
| `blends` | Up to 24 [blend objects](#blend-object), best quality protein per KES first. Each also has `expected_improvement`. |
| `next_trials` | Up to 3 blend objects with extra `role` (`Best bet`, `Safe choice`, `Learning blend`), `why` and `expected_improvement` |
| `baseline` | The githeri-style 50/50 beans and maize blend, evaluated with the same targets, plus a `name` |
| `taste_model` | [Taste model info](#taste-model-info) |
| `ratings` | [Ratings summary](#ratings-summary) |

**Response (not feasible)**

```json
{
  "feasible": false,
  "blends": [],
  "message": "No blend meets all targets. Relax a target and try again. With these ingredients, protein, cost and legume limits, the highest PDCAAS reachable is about 0.88.",
  "next_trials": [],
  "baseline": { "...": "..." },
  "taste_model": { "...": "..." },
  "ratings": { "...": "..." }
}
```

The call is synchronous and CPU-bound. On the free Render plan it took **about 70 seconds**, whether the answer was feasible or not (measured 27 Nov 2026), so set a client timeout of at least 120 seconds. It is much faster on a laptop or a larger host. Each call trains the taste model and runs the whole NSGA-II search.

## `POST /api/evaluate`

Evaluates any recipe.

```json
{
  "shares": { "beans": 0.5, "maize": 0.5 },
  "targets": { "portion_g": 100, "processing_kes_per_kg": 20 }
}
```

`targets` is optional. Only `portion_g` and `processing_kes_per_kg` are used here.

**Response:** a [blend object](#blend-object) with `liking_mean` and `liking_std` (no `blend_id`).

**Errors:** `400` if `shares` has an unknown ingredient id (`{"detail": "Unknown ingredients: ['x']"}`). `422` if the body does not validate.

## `POST /api/spec`

Same request body as `/api/evaluate`. Returns a spec sheet.

| Field | Meaning |
| --- | --- |
| `blend_id` | Id of the recipe |
| `recipe` | List of `{ingredient, share_pct, grams_per_portion, grams_per_10kg_batch, data_label}`, largest share first |
| `nutrition_label_per_portion` | `{portion_g_dry, energy_kcal, protein_g, iron_mg, zinc_mg, pdcaas}` |
| `cost` | `{kes_per_kg, kes_per_portion}` |
| `allergens` | Allergens present |
| `explanation` | Plain-English explanation |
| `explanation_source` | `"Template (deterministic)"` or `"Amazon Bedrock (numbers supplied by the engine)"` |
| `limits` | List of caveats that apply to the sheet |

## `GET /api/ratings`

```json
{
  "ratings": [
    {
      "timestamp": "2026-11-27T16:00:00+00:00", "blend_id": "Bbea50-mai50",
      "shares": { "beans": 0.5, "maize": 0.5 },
      "panel": "synthetic-demo", "taste": 4, "texture": 3, "again": 4, "source": "synthetic",
      "liking": 3.6667
    }
  ],
  "summary": { "total": 32, "measured": 0, "synthetic": 32, "panels": [], "blends_rated": 8 },
  "taste_model": { "trained": true, "n_ratings": 32, "n_measured": 0, "cv_mae": 0.5, "method": "...", "note": "..." }
}
```

Each row carries the parsed `shares` object and a computed `liking` (the mean of the three answers). This is a JSON view of `data/ratings.csv`, so use it to export live ratings from a hosted deployment.

## `POST /api/ratings`

| Field | Type | Rules |
| --- | --- | --- |
| `blend_id` | string | Required |
| `shares` | object | Required. Ingredient id to share. |
| `panel` | string | Required, 1–80 characters. Who is tasting. |
| `taste` | integer | Required, 1–5 |
| `texture` | integer | Required, 1–5 |
| `again` | integer | Required, 1–5. "Would you eat it again?" |
| `source` | string | `"measured"` (default) or `"synthetic"` |

```bash
curl -s -X POST https://mseto-lab.onrender.com/api/ratings \
  -H "Content-Type: application/json" \
  -d '{"blend_id":"Bbea50-mai50","shares":{"beans":0.5,"maize":0.5},"panel":"UoN cafeteria, 27 Nov","taste":4,"texture":3,"again":5}'
```

**Response:** `{"saved": <the stored row>, "summary": <ratings summary>, "taste_model": <taste model info>}`. The taste model is retrained before the response is returned.

**Errors:** `422` if a value is out of range or a required field is missing. `400` if `source` is not `measured` or `synthetic`.

The API does not check for duplicate ratings, and it does not check that `blend_id` matches `shares`.

## Environment variables

| Variable | Default | Effect |
| --- | --- | --- |
| `MSETO_RATINGS_PATH` | `data/ratings.csv` | Where ratings are read and written. Used by tests and to keep a separate live log. |
| `MSETO_BEDROCK_MODEL_ID` | unset | Turns on Amazon Bedrock explanations when set to a text model enabled in your account. |
| `AWS_REGION` | `us-east-1` | Region for Bedrock calls. |
| `PORT` | none | Not read by the app. It is used by the hosting start command, for example `--port $PORT` on Render. |
