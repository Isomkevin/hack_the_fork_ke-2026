# Mseto Lab

**AI blend design for affordable, complete-protein legume products, which learns from real eaters.**
Hack the Fork Nairobi 2026 · **Track 2: AI for Accelerating Alternative Protein Product Development in Kenya**

A product developer at a Kenyan legume processor sets targets: protein per portion, protein quality (PDCAAS), all-in cost per portion in KES, product format and audience. Mseto Lab searches thousands of bean, cowpea, pigeon pea, groundnut, soy and grain blends for the best trade-offs. It predicts how children or adults will like each one, with honest uncertainty. It then picks the **next 3 blends a Taste Partner should cook and rate blind**. Every rating retrains the taste model, and the best blend becomes a tender-ready spec sheet.

```
targets → optimiser → taste model (± range) → next-trial picker → blind tasting (codes, EN/SW) → ratings
                ↑______________________ ratings retrain the model ______________________|
best blend → impact per child and programme → printable tender sheet
```

100% plant-based, for human food. No insects, no animal feed.

## Pitch deck

**[Open the pitch deck (Google Slides)](https://docs.google.com/presentation/d/1doPiiUikXa4Syew56vxS1DajmexpGaMTEwdbazOCWVE/edit?usp=sharing)**: the 12-slide, 4-minute pitch with timed speaker notes. A PowerPoint copy is in [`docs/Mseto_Lab_Pitch_Deck.pptx`](docs/Mseto_Lab_Pitch_Deck.pptx).

## Demo video

[![Mseto Lab product demo, 2 minutes](https://img.youtube.com/vi/-L3B26m9-9M/hqdefault.jpg)](https://youtu.be/-L3B26m9-9M)

**[Watch the 2-minute product demo](https://youtu.be/-L3B26m9-9M)**: designing blends, the learning view, impact per child, a blind tasting session, the Kiswahili cooking card, rating on a phone (including offline) and the tender sheet. Recorded from the live app. Demo taste data is synthetic, and the phone ratings shown were entered during the recording.

**Live demo:** https://mseto-lab.onrender.com (Taste Partner rating form: https://mseto-lab.onrender.com/rate). Hosted on Render's free plan, so the first load after a quiet period can take about a minute. See [Deployment](#deployment).

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/make_synthetic_ratings.py              # optional: SYNTHETIC demo ratings (2 rounds, adults + children)
uvicorn mseto.api:app --host 0.0.0.0 --port 8000
```

- Dashboard: http://localhost:8000. Tabs: **Design · Tasting round · Learning · Impact · Sources**
- Taste Partner rating form (phones on the same Wi-Fi): `http://<laptop-ip>:8000/rate`
- Cooking card: `/card?s=<session>` · Tender sheet: the button on any blend
- Interactive API docs (Swagger UI): http://localhost:8000/docs
- Tests: `pytest -q` (13 tests)

## What each user gets

| User | What Mseto Lab gives them |
| --- | --- |
| Product developer (processor) | Target sliders; product format (flour or whole); **ingredient locks** (min/max % for your stock) and **your own prices** (labelled USER-ENTERED); readable blend names; nutrition including fat, fibre, vitamin A and phytate |
| School-feeding procurement officer | **Impact tab**: KES per child per day, term and year; % of daily protein need by age band; cooking time and **fuel cost**; comparison with githeri; **printable tender sheet** |
| Taste Partner cook | **Blind tasting session**: random 3-digit codes and a shopping list scaled to the number of tasters; **cooking card in English and Kiswahili** |
| Tasters | Phone form in **English or Kiswahili**, face scale, serving order rotated per taster, allergy check, **consent required for children**, **works offline** (ratings queue on the phone and sync later) |
| Jury | **Sources tab** (every number labelled); **Learning tab** (error curve and before/after-round uncertainty); honest limits |

## Documentation

| Document | Contents |
| --- | --- |
| [Pitch deck (Google Slides)](https://docs.google.com/presentation/d/1doPiiUikXa4Syew56vxS1DajmexpGaMTEwdbazOCWVE/edit?usp=sharing) | 12-slide, 4-minute pitch with speaker notes ([.pptx copy](docs/Mseto_Lab_Pitch_Deck.pptx)) |
| [Demo video](https://youtu.be/-L3B26m9-9M) | 2-minute captioned walkthrough of the app |
| [`docs/DEMO.md`](docs/DEMO.md) | 4-minute demo click-path and rehearsed jury answers (v2) |
| [`docs/user-guide.md`](docs/user-guide.md) | Using the dashboard and the rating form, running a tasting round, safety, FAQ |
| [`docs/methodology.md`](docs/methodology.md) | Formulas and models: nutrition, PDCAAS, optimiser, taste model, next-trial picker, limits |
| [`docs/api.md`](docs/api.md) | Endpoints, with fields, examples, errors and environment variables |
| [`docs/architecture.md`](docs/architecture.md) | Components, request flows, persistence and concurrency |
| [`docs/deployment.md`](docs/deployment.md) | Render (live), AWS EC2, Bedrock, troubleshooting |
| [`docs/development.md`](docs/development.md) | Local set-up, tests, adding ingredients, contributing |
| [`data/README.md`](data/README.md) | Data labels, column dictionary, ratings schema, pre-pitch checklist |

The [documentation index](docs/README.md) has a "where to start" table. **Note:** the `docs/` guides were written for v1. Where they differ from this README (new endpoints, sourced data, tasting sessions), this README and the code are current.

## Project layout

```
mseto/      Engine and API: nutrition, optimiser, taste model, trial picker, sessions, impact, explainer, ratings
web/        Dashboard, rating form, cooking card, tender sheet, service worker (plain HTML, CSS and JavaScript)
data/       Ingredients (KenFCT 2018), references and sources, reference pattern, ratings log
scripts/    Synthetic demo ratings generator
deploy/     EC2 user-data script
tests/      Engine and API tests
docs/       Documentation and demo script
```

## How the AI works

| Component | Method | What it adds |
| --- | --- | --- |
| Nutrition, cooking, cost (`nutrition.py`) | Weighted sums over labelled data; cooking time = slowest ingredient (whole) or porridge time (flour); fuel = cooking hours × fuel rate | Deterministic; only as good as the data labels |
| Protein quality | PDCAAS = limiting amino-acid score (capped at 1) × protein-weighted digestibility, against the FAO/WHO 1991 pattern for children aged 2–5 | Shows how legumes and cereals cover each other's gaps |
| Mineral absorption | Phytate:iron and phytate:zinc molar ratios, compared with the thresholds below 1 and below 15 | Flags blends whose iron or zinc will be poorly absorbed |
| Blend optimiser (`optimise.py`) | NSGA-II multi-objective search (`pymoo`): maximise PDCAAS, minimise all-in cost, maximise predicted liking, subject to targets, locks, allergens and minimum legume share | Trade-offs no one would find by hand |
| Taste model (`taste.py`) | Gaussian process regression on blend shares plus age group. **± is model uncertainty** (the noise term is removed at prediction); taster-to-taster spread is reported separately. 5-fold cross-validated error. | Honest about what it knows |
| Next-trial picker (`trials.py`) | Best bet (highest mean); safe choice (highest mean − uncertainty); learning blend (high uncertainty **and** far from anything tasted). The three must differ by at least 20%. | Each tasting round teaches the model the most it can |
| Learning view | Learning curve (train on the first N ratings, test on the later ones) and model before vs after the latest round | Shows the AI improving |
| Explainer (`explain.py`) | Amazon Bedrock if `MSETO_BEDROCK_MODEL_ID` is set, otherwise a template. **The LLM only writes; it never computes.** | Plain-English reasoning |

**The "remove the AI" test:** without the optimiser and active learning, the developer is back to guessing one blend at a time, which is the slow trial and error Track 2 asks us to fix.

## Data (see the Sources tab and [`data/README.md`](data/README.md))

- **Kenya Food Composition Tables 2018** (FAO and Government of Kenya), with codes in `data/ingredients.csv`: energy, protein, fat, fibre, iron, zinc and vitamin A for all 9 ingredients. Phytate (Table 2c) for 7 of the 9. Amino acids (Table 3b, mg/g N ÷ 6.25) for beans, groundnut, sorghum and maize.
- Literature values, labelled as such: amino acids for cowpea, pigeon pea, soybean, millet and amaranth; maize Met+Cys and Trp (KenFCT prints "trace"); protein digestibility.
- **Prices:** beans KES 150/kg (Nairobi retail 120–180, IFPRI Food Security Portal, Feb 2026); maize KES 64/kg (national retail, Mar 2026). Other prices are **ASSUMED**; spot-check them and enter them in the app.
- **Protein needs:** IOM Dietary Reference Intakes. **Climate:** Poore & Nemecek 2018 via Our World in Data. **Phytate thresholds:** Gibson et al. 2010; FAO/WHO.
- **Assumed:** cooking times, processing and fuel costs, school days per term. All are editable.
- **Taste ratings:** `source=synthetic` rows are demo data and are always shown as synthetic. Ratings from the form are `measured`.

## API

The API has no authentication. Swagger UI at `/docs` lists every field.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Liveness check |
| GET | `/api/ingredients` | Ingredients, data labels, formats, fuel default, protein needs |
| GET | `/api/sources` | Every source with URL, and each ingredient's labels |
| POST | `/api/optimise` | Targets (incl. format, audience, locks, prices) in; returns trade-off blends, the 3 next trials, the githeri baseline, taste-model info and the before/after learning view |
| POST | `/api/evaluate` | Nutrition, PDCAAS, minerals, cooking, cost and liking for any recipe |
| POST | `/api/spec` | Spec sheet: recipe per portion and per 100 kg batch, nutrition, minerals, cost, explanation, limits |
| POST | `/api/impact` | Per-child and programme impact, vs githeri, climate comparison |
| GET | `/api/learning` | Learning curve and ratings summary |
| GET/POST | `/api/ratings` | Read or append ratings (by session + blind code, or by recipe); child ratings need consent; `client_id` de-duplicates offline re-sends |
| POST | `/api/sessions` | Create a blind tasting session (codes, serving orders) and its cooking card |
| GET | `/api/sessions/{id}` · `/api/sessions/{id}/card` | Public view (codes only, no recipes) · EN/SW cooking card |

## Deployment

See [`docs/deployment.md`](docs/deployment.md) for the full guide.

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
- **Speed:** "Design blends" (`/api/optimise`) took about 70 seconds on the free plan with v1 (measured 27 Nov 2026). v2 does more work per request (exploration pool and before/after models), so expect it to be slower there. Run a design before a demo, use a larger plan, or demo from a laptop.
- **Ratings and sessions are not persistent on Render.** The filesystem is ephemeral, so `data/ratings.csv` resets to the committed version, and `data/sessions.json` is lost, on every deploy, restart or spin-down. Export live ratings (`GET /api/ratings`) before redeploying, and create tasting sessions on a long-running instance (laptop or EC2). To keep them permanently, attach a persistent disk or move them into a database.
- **Offline rating form:** the service worker works on Render because it is served over HTTPS.
- **Bedrock explanations:** `MSETO_BEDROCK_MODEL_ID` is not set on Render, so spec sheets use the deterministic template.

### AWS EC2

Launch Amazon Linux 2023, paste [`deploy/ec2-user-data.sh`](deploy/ec2-user-data.sh) as User data and open port 80. The app is live at `http://<public-ip>/` in about 3 minutes. This has not been set up yet: the IAM user used for the hackathon work (`claude-code-bedrock-dev`) cannot launch EC2 instances, so an account with EC2 permissions is needed first. Over plain HTTP, the phone's offline page cache will not install, but ratings still queue on the phone and sync.

### Docker

`docker build -t mseto . && docker run -p 8000:8000 mseto`

### Bedrock (optional)

Set `MSETO_BEDROCK_MODEL_ID` (a text model enabled in your account) and `AWS_REGION` to have the explainer call Amazon Bedrock. If the call fails, the app falls back to the template, so the demo never breaks.

### Before the AWS access expires

Export everything to GitHub or a USB drive before AWS access expires on **Sunday 29 Nov at 10:30**.

## Limits, stated openly

- PDCAAS uses reference digestibility and, for 5 ingredients, literature amino acids, not measurements of Kenyan varieties.
- Phytate reduction from soaking, germination or fermentation is not modelled, and is shown as the remedy.
- Texture, cooking behaviour and shelf life are not modelled or lab-validated.
- Taste predictions are only as good as the ratings collected; a pilot panel is a small sample.
- The live Render demo runs on a free plan: it sleeps when idle, and ratings and sessions there are lost on redeploy unless exported first.

## Safety at tastings

Ask about allergies before every tasting. Groundnut and soy are flagged, and the rating form requires an allergy confirmation. Children taste only with written consent from the school and parents; the API refuses child ratings without it. Food is prepared in the partner's kitchen.

## Declaration (Hack the Fork rules)

Built during Hack the Fork Nairobi 2026 (26–28 Nov). Uses open-source libraries under their own licences: FastAPI, Uvicorn, NumPy, pandas, scikit-learn, pymoo and boto3. No pre-trained models. Data sources are listed above and in the app.
