# Mseto Lab

**AI blend design for affordable, complete-protein legume products, which learns from real eaters.**
Hack the Fork Nairobi 2026 · **Track 2: AI for Accelerating Alternative Protein Product Development in Kenya**

A product developer at a Kenyan legume processor sets targets: protein per portion, protein quality (PDCAAS), and cost per portion in KES. Mseto Lab searches thousands of bean, cowpea, pigeon pea, groundnut, soy and grain blends for the best trade-offs. It predicts how each blend will taste, with honest uncertainty, and picks the **next 3 blends a Taste Partner institution should cook and rate**. Every rating retrains the taste model.

```
targets → optimiser → taste model (± range) → next-trial picker → Taste Partner cooks and rates
                ↑__________________ ratings retrain the model _________________|
best blend → tender-ready spec sheet (recipe, nutrition label, cost, allergens)
```

100% plant-based, for human food. No insects, no animal feed.

**Live demo:** https://mseto-lab.onrender.com (Taste Partner rating form: https://mseto-lab.onrender.com/rate). Hosted on Render's free plan, so the first load after a quiet period can take about a minute. See [Deployment](#deployment).

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/make_synthetic_ratings.py              # optional: SYNTHETIC demo ratings
uvicorn mseto.api:app --reload --port 8000
```

- Dashboard: http://localhost:8000
- Taste Partner rating form (works on a phone): http://localhost:8000/rate
- Tests: `pytest -q`

- Interactive API docs (Swagger UI): http://localhost:8000/docs

To let phones on the same Wi-Fi reach the rating form: `uvicorn mseto.api:app --host 0.0.0.0 --port 8000`, then open `http://<laptop-ip>:8000/rate`.

## Documentation

| Document | Contents |
| --- | --- |
| [`docs/user-guide.md`](docs/user-guide.md) | Using the dashboard and the rating form, running a tasting round, safety, FAQ |
| [`docs/methodology.md`](docs/methodology.md) | Formulas and models: nutrition, PDCAAS, optimiser, taste model, next-trial picker, limits |
| [`docs/api.md`](docs/api.md) | Every endpoint, with fields, examples, errors and environment variables |
| [`docs/architecture.md`](docs/architecture.md) | Components, request flows, persistence and concurrency |
| [`docs/deployment.md`](docs/deployment.md) | Render (live), AWS EC2, Bedrock, troubleshooting |
| [`docs/development.md`](docs/development.md) | Local set-up, tests, adding ingredients, contributing |
| [`data/README.md`](data/README.md) | Data labels, column dictionary, ratings schema, pre-pitch checklist |

The [documentation index](docs/README.md) has a "where to start" table.

## Project layout

```
mseto/      Engine and API (nutrition, optimiser, taste model, trial picker, explainer, ratings)
web/        Dashboard and Taste Partner rating form (plain HTML, CSS and JavaScript)
data/       Ingredients, reference pattern, ratings log, data labels
scripts/    Synthetic demo ratings generator
tests/      Engine and API tests
docs/       Documentation
```

## How the AI works

| Component | Method | What it adds | Confidence |
| --- | --- | --- | --- |
| Nutrition and cost (`mseto/nutrition.py`) | Weighted sums over labelled composition and price data | Protein, energy, iron and zinc per portion, plus KES per portion | Deterministic. Only as good as the data labels. |
| Protein quality (`nutrition.py`) | PDCAAS = limiting amino-acid score (capped at 1) × protein-weighted digestibility, against the FAO/WHO 1991 pattern for children aged 2–5 | Shows how legumes and cereals cover each other's amino-acid gaps (lysine vs methionine) | Reference data |
| Blend optimiser (`mseto/optimise.py`) | NSGA-II multi-objective search (`pymoo`): maximise PDCAAS, minimise cost, maximise predicted liking, subject to targets, maximum shares, allergen exclusions and minimum legume share | Finds trade-offs no one would find by hand | Exact for the inputs |
| Taste model (`mseto/taste.py`) | Gaussian process regression on blend shares, trained on 1–5 face-scale ratings | Predicted liking **with a ± range**. Error reported as 5-fold cross-validated MAE. With no ratings it says so (3.0 ± 1.0). | Low until real ratings arrive |
| Next-trial picker (`mseto/trials.py`) | Active learning: best bet (highest mean), safe choice (highest mean − std), learning blend (highest uncertainty across the feasible space, with expected improvement). The three must differ by at least 20% of their composition. | Every tasting round teaches the model the most it can | — |
| Explainer (`mseto/explain.py`) | Amazon Bedrock if `MSETO_BEDROCK_MODEL_ID` is set; a deterministic template otherwise | Plain-English spec sheet. **The LLM only writes; it never computes.** | — |

**The "remove the AI" test:** without the optimiser and active learning, the developer is back to guessing one blend at a time, which is the slow trial and error Track 2 asks us to fix.

## Data transparency

Every number carries a label: **measured, sourced, assumed or synthetic**. See [`data/README.md`](data/README.md).

- `data/ingredients.csv`: composition, amino acids, digestibility and prices. **Currently labelled `ASSUMED`/`REFERENCE`, which means typical published values that have not yet been verified.** Replace them with the Kenya Food Composition Tables 2018, FAO/INFOODS data and Nairobi market prices before pitching, then update the label columns.
- `data/reference_pattern.json`: FAO/WHO 1991 amino-acid pattern for children aged 2–5 (sourced).
- `data/ratings.csv`: taste ratings. `source=synthetic` rows come from `scripts/make_synthetic_ratings.py` and must be presented as synthetic. Ratings from the `/rate` form are saved as `source=measured`.

## API

Full request and response details are in [`docs/api.md`](docs/api.md). The API has no authentication.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Liveness check |
| GET | `/api/ingredients` | Ingredients plus data labels and the reference pattern |
| POST | `/api/optimise` | Targets in; returns trade-off blends, the 3 next trials, the githeri comparison and taste-model info |
| POST | `/api/evaluate` | Nutrition, PDCAAS, cost and liking for any recipe |
| POST | `/api/spec` | Spec sheet: recipe per portion and per 10 kg batch, nutrition label, explanation, limits |
| GET/POST | `/api/ratings` | Read or append Taste Partner ratings (1–5 for taste, texture and "would eat again") |

## Deployment

A summary. See [`docs/deployment.md`](docs/deployment.md) for the full guide, including EC2 steps, systemd, Bedrock and troubleshooting.

### Render (live)

The app is deployed as a Render web service, **mseto-lab**, that builds from the `main` branch of this repo.

| Setting | Value |
| --- | --- |
| URL | https://mseto-lab.onrender.com |
| Dashboard | https://dashboard.render.com/web/srv-dc4r5uei0phs73baiim0 |
| Runtime | Python |
| Region | Singapore |
| Plan | Free |
| Build command | `pip install -r requirements.txt` |
| Start command | `uvicorn mseto.api:app --host 0.0.0.0 --port $PORT` |
| Auto-deploy | On every push to `main` |

- **Health check:** `GET /api/health` should return `{"ok": true, ...}`.
- **Sleep:** the free plan spins the service down after about 15 minutes without traffic. The next request wakes it up, which takes about a minute.
- **Speed:** "Design blends" (`/api/optimise`) took about 70 seconds on the free plan when measured on 27 Nov 2026. It is much faster locally. Run a design before a demo, or use a larger plan.
- **Ratings are not persistent on Render.** The filesystem is ephemeral, so `data/ratings.csv` is reset to the committed version on every deploy, restart or spin-down. Export live ratings (`GET /api/ratings`) before redeploying. To keep them permanently, attach a persistent disk or move ratings into a database.
- **Bedrock explanations:** `MSETO_BEDROCK_MODEL_ID` is not set on Render, so spec sheets use the deterministic template.

### AWS EC2 (not yet deployed)

The original plan was an EC2 instance (Amazon Linux or Ubuntu) running `git clone` → `pip install -r requirements.txt` → `uvicorn mseto.api:app --host 0.0.0.0 --port 8000`, with port 8000 open in the security group. This has not been set up. The IAM user used for the hackathon work (`claude-code-bedrock-dev`) cannot launch EC2 instances, so an account with EC2 permissions is needed first.

### Bedrock (optional)

Set `MSETO_BEDROCK_MODEL_ID` (a text model enabled in your account) and `AWS_REGION` to have the explainer call Amazon Bedrock. If the call fails, the app falls back to the template, so the demo never breaks.

### Before the AWS access expires

Export everything to GitHub or a USB drive before AWS access expires on **Sunday 29 Nov at 10:30**.

## Limits, stated openly

- Composition and prices in the repo are placeholders until verified, and are labelled as such.
- PDCAAS uses reference amino-acid and digestibility values, not measurements of Kenyan varieties.
- Texture, cooking behaviour and shelf life are not modelled or lab-validated.
- Taste predictions are only as good as the ratings collected; a pilot panel is a small sample.
- The live Render demo runs on a free plan: it sleeps when idle, and ratings submitted there are lost on redeploy unless exported first (see [Deployment](#deployment)).

## Safety at tastings

Ask about allergies before every tasting. Groundnut and soy are flagged, and the rating form requires an allergy confirmation. Children taste only with written consent from the school and parents. Food is prepared in the partner's kitchen.

## Declaration (Hack the Fork rules)

Built during Hack the Fork Nairobi 2026 (26–28 Nov). Uses open-source libraries under their own licences: FastAPI, Uvicorn, NumPy, pandas, scikit-learn, pymoo and boto3. No pre-trained models. Reference data: FAO/WHO 1991 amino-acid scoring pattern; composition values to be replaced with the Kenya Food Composition Tables 2018.
