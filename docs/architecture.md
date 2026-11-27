# Architecture

Mseto Lab is a single Python service. A FastAPI app exposes the engine as a JSON API and also serves the static web app (a developer dashboard and a mobile rating form). There is no database and no build step for the front end.

## Components

```
                         ┌──────────────────────────────┐
 Browser (dashboard) ───►│  FastAPI app  (mseto/api.py)  │◄─── Browser (phone rating form)
                         └───────┬──────────────────────┘
                                 │
        ┌────────────────────────┼─────────────────────────────────┐
        ▼                        ▼                                 ▼
  optimise.py              nutrition.py                       ratings.py
  NSGA-II search           PDCAAS, cost, label                CSV rating log
        │                        ▲                                 │
        ▼                        │                                 ▼
  taste.py  ◄────────── trained on ratings ◄──────────────────────┘
  Gaussian process
        │
        ▼
  trials.py  (next 3 blends)          explain.py  (spec sheet, optional Bedrock)

  data.py loads  data/ingredients.csv  and  data/reference_pattern.json
```

| Module | Responsibility | Uses AI? |
| --- | --- | --- |
| `mseto/api.py` | HTTP routes, request validation (pydantic), static files | No |
| `mseto/data.py` | Loads the ingredient table and the FAO/WHO reference pattern (cached) | No |
| `mseto/nutrition.py` | Protein, energy, iron, zinc, PDCAAS, cost for any recipe | No (deterministic arithmetic) |
| `mseto/taste.py` | Gaussian process that predicts liking (1–5) with uncertainty | Yes (machine learning) |
| `mseto/optimise.py` | NSGA-II multi-objective search, recipe rounding, diversity filter, random exploration pool | Yes (evolutionary search) |
| `mseto/trials.py` | Picks the next 3 blends to cook (active learning) | Yes |
| `mseto/explain.py` | Spec sheet and plain-English explanation | Optional LLM (Amazon Bedrock) |
| `mseto/ratings.py` | Appends and reads `data/ratings.csv`, summarises it | No |
| `web/` | Dashboard (`index.html`, `app.js`), rating form (`rate.html`, `rate.js`), `style.css` | No |
| `scripts/make_synthetic_ratings.py` | Writes clearly labelled synthetic demo ratings | No |

A design rule runs through the whole codebase: **the LLM only writes, it never computes.** Every number on a spec sheet comes from `nutrition.py`. The LLM, when enabled, is given those numbers and told to use only them.

## Request flow

### Designing blends (`POST /api/optimise`)

1. The request is validated into a `TargetsIn` model (`mseto/api.py`).
2. `_model()` reads all rows from `data/ratings.csv` and **trains a fresh taste model** (`taste.train`). Fewer than 3 ratings means no model, only the prior (3.0 ± 1.0).
3. `optimise()` removes excluded ingredients and allergens, then runs NSGA-II over the remaining ingredients. Each candidate is scored with `nutrition` maths and the taste model.
4. Results are rounded to whole percentages, de-duplicated, re-checked against the targets, ranked by quality protein per KES, and thinned so the blends differ meaningfully (at most 24 are returned).
5. If the search is feasible, `explore_pool()` samples up to 3000 random recipes and `pick_next()` chooses 3 blends to cook.
6. If it is not feasible, the API explains why and reports the highest PDCAAS that is reachable.
7. The githeri-style baseline (50% beans, 50% maize) is evaluated with the same maths for comparison.

### Rating a blend (`POST /api/ratings`)

1. The rating is validated (1–5 for taste, texture and "would eat again").
2. `ratings.append()` writes one row to `data/ratings.csv` under a thread lock.
3. The taste model is retrained from all rows and its summary is returned to the caller.
4. The next call to `/api/optimise` uses the updated model.

### Spec sheet (`POST /api/spec`)

1. The recipe is evaluated (`/api/evaluate` logic).
2. `explain.spec_sheet()` builds the recipe table (per portion and per 10 kg batch), the nutrition label, cost, allergens and limits.
3. If `MSETO_BEDROCK_MODEL_ID` is set, Bedrock rewrites the explanation. On any failure, or if it is not set, a deterministic template is used. The `explanation_source` field says which one was used.

## State and persistence

| State | Where | Notes |
| --- | --- | --- |
| Ingredient and reference data | `data/*.csv`, `data/*.json`, cached in memory by `functools.lru_cache` | Restart the server after editing these files. |
| Ratings | `data/ratings.csv` (or the path in `MSETO_RATINGS_PATH`) | Appended on every rating, read on every request that needs the model. |
| Taste model | In memory, per request | Not stored. Retrained from the ratings log each time. |

There is no authentication, session or user store.

## Concurrency and scaling

- The API runs one process. `ratings.append()` uses an in-process `threading.Lock`, so it is safe for one worker but **not** for several worker processes writing the same CSV. Do not start uvicorn with multiple workers without moving ratings to a database.
- `/api/optimise` is synchronous and CPU-bound: it trains a Gaussian process and runs NSGA-II (population 80 × 120 generations, with the taste model scoring every candidate). On Render's free plan it took **about 70 seconds per call** (measured 27 Nov 2026), for feasible and infeasible requests alike. It blocks the single worker while it runs, so other requests on the same instance wait.
- The rating form calls `/api/optimise` when it is opened without a blend in the link, to offer the current next-trial suggestions. Links from the dashboard carry the blend, so they skip that call.
- Ways to speed it up: a larger host or plan, a smaller search (`pop_size`, `generations` in `optimise()`), or caching results per set of targets and ratings. None of these is implemented.

## Front end

Plain HTML, CSS and JavaScript with no framework and no bundler. FastAPI serves:

| Path | File |
| --- | --- |
| `/` | `web/index.html` |
| `/rate` | `web/rate.html` |
| `/static/*` | everything in `web/` |

Each card in the dashboard's "next tasting round" section, and the "Rate this blend" link in a blend's detail panel, open the rating form as `/rate?b=<blend_id>&s=<shares as JSON>`, so a phone opens straight to that blend.

## Technology

Python, FastAPI, Uvicorn, NumPy, pandas, scikit-learn (Gaussian process), pymoo (NSGA-II), boto3 (optional, for Bedrock), pytest and httpx for tests. See `requirements.txt`. No pre-trained models are used.
