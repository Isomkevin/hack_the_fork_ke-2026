# Development guide

How to run, test and extend Mseto Lab.

## Prerequisites

- Python 3.10 or newer is recommended. The hosted demo runs on Render's default Python for new services.
- `pip` and `venv`.
- Git.

No Node.js is needed. The front end is plain HTML, CSS and JavaScript.

## Set up and run

```bash
git clone https://github.com/Isomkevin/hack_the_fork_ke-2026.git
cd hack_the_fork_ke-2026
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts/make_synthetic_ratings.py   # optional: SYNTHETIC demo ratings
uvicorn mseto.api:app --reload --port 8000
```

- Dashboard: http://localhost:8000
- Rating form: http://localhost:8000/rate
- Interactive API docs: http://localhost:8000/docs

`--reload` restarts the server when Python files change. The CSV and JSON files in `data/` are cached in memory, so edit them and then restart.

To reach the server from a phone on the same Wi-Fi, add `--host 0.0.0.0` and open `http://<your-computer-ip>:8000/rate`.

## Project layout

```
.
├── README.md                   Overview, quick start, deployment summary
├── requirements.txt            Python dependencies (runtime and test)
├── docs/                       This documentation
├── data/
│   ├── ingredients.csv         Composition, amino acids, digestibility, prices, labels
│   ├── reference_pattern.json  FAO/WHO 1991 amino-acid pattern (children 2–5)
│   ├── ratings.csv             Taste ratings log
│   └── README.md               Data labels and what to replace before pitching
├── mseto/
│   ├── api.py                  FastAPI routes and request models
│   ├── data.py                 Loads ingredients and the reference pattern
│   ├── nutrition.py            Nutrition, PDCAAS and cost maths
│   ├── optimise.py             NSGA-II search, rounding, diversity, exploration pool
│   ├── taste.py                Gaussian process taste model
│   ├── trials.py               Next-3-blends picker (active learning)
│   ├── explain.py              Spec sheet, template and Bedrock explanations
│   └── ratings.py              CSV rating log
├── scripts/
│   └── make_synthetic_ratings.py   Writes labelled synthetic demo ratings
├── tests/
│   └── test_engine.py          Engine and API tests
└── web/
    ├── index.html, app.js      Dashboard
    ├── rate.html, rate.js      Taste Partner rating form
    └── style.css
```

See [architecture.md](architecture.md) for how the pieces fit together and [methodology.md](methodology.md) for the maths.

## Tests

```bash
pytest -q
```

The tests in `tests/test_engine.py` cover:

| Test | What it checks |
| --- | --- |
| `test_single_ingredient_protein_matches_table` | A one-ingredient blend reports the table's protein value |
| `test_pdcaas_is_bounded_and_uses_limiting_amino_acid` | PDCAAS is between 0 and 1, and maize is lysine-limited |
| `test_complementation_beats_either_part` | Beans plus maize score higher than maize alone |
| `test_cost_includes_processing` | Cost per kg and per portion include the processing cost |
| `test_taste_model_without_ratings_is_honest` | With no ratings the model returns 3.0 ± 1.0 |
| `test_optimiser_respects_targets` | Every returned blend meets protein, PDCAAS and cost targets and sums to 1 |
| `test_allergen_exclusion` | Excluding groundnut and soy removes those ingredients |
| `test_next_trials_are_distinct` | The 3 suggested blends differ by at least 20% |
| `test_api_flow` | Health, optimise, rating, validation error and spec sheet over HTTP |

`test_api_flow` sets `MSETO_RATINGS_PATH` to a temporary file, so tests never touch `data/ratings.csv`. If you add tests that write ratings, do the same.

The optimiser tests use a smaller search (population 40, 40 generations) to run quickly.

## Adding or changing ingredients

Edit `data/ingredients.csv`, then restart the server. Each row needs every column:

| Column | Meaning |
| --- | --- |
| `id` | Short unique id, lower case. Used in recipes, the API and rating logs. |
| `name` | Display name |
| `group` | `legume`, `cereal` or `pseudocereal`. Only `legume` counts towards the minimum legume share. |
| `protein_g`, `energy_kcal`, `iron_mg`, `zinc_mg` | Composition per 100 g of dry ingredient |
| `his`, `ile`, `leu`, `lys`, `saa`, `aaa`, `thr`, `trp`, `val` | Amino acids in mg per g of protein |
| `digestibility` | True protein digestibility, 0–1 |
| `price_kes_per_kg` | Price in Kenyan shillings per kg |
| `allergen` | Empty, or an allergen name such as `groundnut` or `soy`. The dashboard's allergen checkboxes match these names. |
| `max_share` | Maximum share of the ingredient in a blend, 0–1 |
| `composition_label`, `amino_label`, `price_label` | Data labels (see [`data/README.md`](../data/README.md)) |

Notes:

- The taste model uses one feature per ingredient, so adding an ingredient changes the model's inputs. Old ratings still work (they have 0 for the new ingredient).
- Removing or renaming an ingredient breaks existing ratings that mention it. Update `data/ratings.csv` too.
- The synthetic-ratings script has a hard-coded preference for the original nine ingredients and checks that its blends only use known ingredient ids.
- To add a new allergen option, also add a checkbox to `web/index.html` and the matching branch in `targets()` in `web/app.js`.
- Update the labels when you replace assumed values with sourced ones, for example `SOURCED-KenFCT2018`.

## Changing the optimiser or taste model

| To change | Where |
| --- | --- |
| Search size, seed | `optimise()` defaults in `mseto/optimise.py` (`pop_size=80`, `generations=120`, `seed=1`) |
| Minimum distance between returned blends, maximum count | `diverse(out, min_distance=0.12, limit=24)` in `optimise()` |
| Trace-ingredient cut-off and rounding | `_clean()` in `mseto/optimise.py` |
| Gaussian process kernel | `_make_gp()` in `mseto/taste.py` |
| Prior mean and uncertainty, minimum ratings to train | `PRIOR_MEAN`, `PRIOR_STD`, `MIN_RATINGS` in `mseto/taste.py` |
| Gap between the 3 suggested blends | `MIN_GAP` in `mseto/trials.py` |
| Bedrock prompt and settings | `bedrock_explanation()` in `mseto/explain.py` |

Run `pytest -q` after any change. If you change what the API returns, update [api.md](api.md) and the front end in `web/`.

## Synthetic ratings

```bash
python scripts/make_synthetic_ratings.py
```

Writes 32 ratings (8 blends × 4 tasters, panel `synthetic-demo`, `source=synthetic`) to the ratings path, **deleting any existing ratings file first**. Do not run it against a file that holds real ratings. The ratings come from an assumed preference function and are for demonstration only.

To start with real data only, delete `data/ratings.csv`, or remove the rows whose `source` is `synthetic`.

## Conventions

- Every number shown to users carries a data label. Never present an `ASSUMED` value as sourced.
- The LLM only writes text. Calculations stay in `nutrition.py`.
- Keep the demo from breaking: external calls such as Bedrock must fall back silently to a deterministic path.
- Keep ingredient ids stable. They are stored in rating logs.

## Contributing

1. Create a branch from `main`.
2. Make the change and run `pytest -q`.
3. Update the relevant documentation in `docs/`, `data/README.md` and `README.md`.
4. Open a pull request. Merges to `main` auto-deploy the hosted demo on Render, so check that `pytest -q` passes first.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `ModuleNotFoundError: pymoo` (or another package) | Activate the virtual environment and run `pip install -r requirements.txt`. |
| Port 8000 already in use | Use another port: `uvicorn mseto.api:app --port 8001`. |
| Edited `data/ingredients.csv` but the app shows old values | Restart uvicorn. The data is cached. |
| `/api/optimise` feels slow | It trains a model and runs 80 × 120 evaluations. Reduce `pop_size` or `generations` while developing. |
| Line-ending warnings from Git on Windows ("LF will be replaced by CRLF") | Harmless. They are Git's normal line-ending conversion. |
