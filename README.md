# Mseto Lab

**AI blend design for affordable, complete-protein legume products, which learns from real eaters.**
Hack the Fork Nairobi 2026 · **Track 2: AI for Accelerating Alternative Protein Product Development in Kenya**

A product developer at a Kenyan legume processor sets targets: protein per portion, protein quality (PDCAAS), all-in cost per portion in KES, product format and audience. Mseto Lab searches thousands of bean, cowpea, pigeon pea, groundnut, soy and grain blends for the best trade-offs. It predicts how children or adults will like each one, with honest uncertainty. It then picks the **next 3 blends a Taste Partner should cook and rate blind**. Every rating retrains the taste model, and the best blend becomes a tender-ready spec sheet.

100% plant-based, for human food. No insects, no animal feed.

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
- Tests: `pytest -q` (13 tests)

## What each user gets

| User | What Mseto Lab gives them |
| --- | --- |
| Product developer (processor) | Target sliders; product format (flour or whole); **ingredient locks** (min/max % for your stock) and **your own prices** (labelled USER-ENTERED); readable blend names; nutrition including fat, fibre, vitamin A and phytate |
| School-feeding procurement officer | **Impact tab**: KES per child per day, term and year; % of daily protein need by age band; cooking time and **fuel cost**; comparison with githeri; **printable tender sheet** |
| Taste Partner cook | **Blind tasting session**: random 3-digit codes and a shopping list scaled to the number of tasters; **cooking card in English and Kiswahili** |
| Tasters | Phone form in **English or Kiswahili**, face scale, serving order rotated per taster, allergy check, **consent required for children**, **works offline** (ratings queue on the phone and sync later) |
| Jury | **Sources tab** (every number labelled); **Learning tab** (error curve and before/after-round uncertainty); honest limits |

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

## Data (see the Sources tab and [`data/README.md`](data/README.md))

- **Kenya Food Composition Tables 2018** (FAO and Government of Kenya), with codes in `data/ingredients.csv`: energy, protein, fat, fibre, iron, zinc and vitamin A for all 9 ingredients. Phytate (Table 2c) for 7 of the 9. Amino acids (Table 3b, mg/g N ÷ 6.25) for beans, groundnut, sorghum and maize.
- Literature values, labelled as such: amino acids for cowpea, pigeon pea, soybean, millet and amaranth; maize Met+Cys and Trp (KenFCT prints "trace"); protein digestibility.
- **Prices:** beans KES 150/kg (Nairobi retail 120–180, IFPRI Food Security Portal, Feb 2026); maize KES 64/kg (national retail, Mar 2026). Other prices are **ASSUMED**; spot-check them and enter them in the app.
- **Protein needs:** IOM Dietary Reference Intakes. **Climate:** Poore & Nemecek 2018 via Our World in Data. **Phytate thresholds:** Gibson et al. 2010; FAO/WHO.
- **Assumed:** cooking times, processing and fuel costs, school days per term. All are editable.
- **Taste ratings:** `source=synthetic` rows are demo data and are always shown as synthetic. Ratings from the form are `measured`.

## Deploy on the hackathon AWS account

- **EC2 (simplest):** launch Amazon Linux 2023, paste [`deploy/ec2-user-data.sh`](deploy/ec2-user-data.sh) as User data, and open port 80. The app is live at `http://<public-ip>/` in about 3 minutes.
- **Docker:** `docker build -t mseto . && docker run -p 8000:8000 mseto`
- **Bedrock (optional):** set `MSETO_BEDROCK_MODEL_ID` and give the instance role `bedrock:InvokeModel`.
- The phone offline cache (service worker) needs HTTPS or localhost. Over plain-HTTP LAN, ratings still queue on the phone and sync, but the page must stay open.
- **Export everything to GitHub or a USB drive before AWS access expires on Sunday 29 Nov at 10:30.**

Demo click-path and rehearsed answers: [`docs/DEMO.md`](docs/DEMO.md).

## Limits, stated openly

- PDCAAS uses reference digestibility and, for 5 ingredients, literature amino acids, not measurements of Kenyan varieties.
- Phytate reduction from soaking, germination or fermentation is not modelled, and is shown as the remedy.
- Texture, cooking behaviour and shelf life are not modelled or lab-validated.
- Taste predictions are only as good as the ratings collected; a pilot panel is a small sample.

## Declaration (Hack the Fork rules)

Built during Hack the Fork Nairobi 2026 (26–28 Nov). Uses open-source libraries under their own licences: FastAPI, Uvicorn, NumPy, pandas, scikit-learn, pymoo and boto3. No pre-trained models. Data sources are listed above and in the app.
