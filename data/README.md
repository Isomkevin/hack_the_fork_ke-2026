# Data: read before you pitch

Every number in Mseto Lab carries one of four labels: **measured**, **sourced**, **assumed** or **synthetic**. The jury grid rewards this, and the app's **Sources** tab shows every label.

| Label | Meaning |
| --- | --- |
| **measured** | Collected by the team or a partner: real Taste Partner ratings, lab results, market price checks |
| **sourced** | Taken from a named, citable source (for example the Kenya Food Composition Tables 2018) |
| **assumed** | A typical or placeholder value that has not been checked. Never present it as sourced. |
| **synthetic** | Generated for a demo. Always say so on stage. |

The files in this folder:

| File | What it holds | Current label |
| --- | --- | --- |
| `ingredients.csv` | Composition, phytate, amino acids, digestibility, prices, cooking, limits, allergens for 9 ingredients | Composition: `SOURCED-KenFCT2018`. Amino acids: KenFCT for 4 ingredients, literature for 5. Prices: sourced for beans and maize, assumed for the rest. |
| `references.json` | Protein needs, phytate thresholds, greenhouse-gas factors, product formats, fuel default, and the full source list with URLs | Sourced, except formats and fuel (assumed) |
| `reference_pattern.json` | FAO/WHO 1991 amino-acid scoring pattern for children aged 2–5 | `SOURCED-FAO-WHO-1991` |
| `ratings.csv` | Taste ratings log | `synthetic` rows from the demo script, `measured` rows from real tastings |
| `sessions.json` | Blind tasting sessions (created at runtime, not committed) | — |

## `ingredients.csv`

Values per 100 g of the dry ingredient as purchased.

| Columns | Source | Label |
| --- | --- | --- |
| `kenfct_code`, `energy_kcal`, `protein_g`, `fat_g`, `fibre_g`, `iron_mg`, `zinc_mg`, `vita_rae_ug` | Kenya Food Composition Tables 2018, Table 1 | `SOURCED-KenFCT2018-<code>` |
| `phytate_mg` | KenFCT 2018 Table 2c. Not available for finger millet or amaranth (left blank, so totals are shown as lower bounds). | `SOURCED-KenFCT2018-Table2c-<code>` / `MISSING` |
| `his` … `val` | KenFCT 2018 Table 3b (mg per g N ÷ 6.25) for beans, groundnut, sorghum and maize. Maize Met+Cys and Trp are printed as trace, so literature values are used. Cowpea, pigeon pea, soybean, millet and amaranth use literature values. | `SOURCED-KenFCT2018-Table3b` / `REFERENCE-literature` |
| `digestibility` | Typical literature values for true protein digestibility | `ASSUMED-literature` |
| `price_kes_per_kg`, `price_date` | Beans: Nairobi retail KES 120–180 (midpoint 150), IFPRI Food Security Portal, Feb 2026. Maize: national retail KES 64, Mar 2026. Others: assumed. | `SOURCED-IFPRI-FSP-…` / `ASSUMED-spot-check` |
| `soak_h`, `cook_min_whole` | Typical institutional practice | `ASSUMED-typical-practice` |
| `max_share` | Team design choice | — |
| `allergen` | Groundnut and soy are flagged | — |

Prices entered in the app's Ingredients panel override the file for that request and are labelled `USER-ENTERED`.

### Column dictionary

| Column | Type | Meaning |
| --- | --- | --- |
| `id` | text | Short unique id used in recipes, the API and rating logs. Keep it stable. |
| `name` | text | Display name, as named in KenFCT |
| `group` | text | `legume`, `cereal` or `pseudocereal`. Only `legume` counts towards the minimum legume share. |
| `kenfct_code` | text | Kenya Food Composition Tables 2018 food code |
| `energy_kcal`, `protein_g`, `fat_g`, `fibre_g` | number | Per 100 g |
| `iron_mg`, `zinc_mg` | number | mg per 100 g |
| `vita_rae_ug` | number | Vitamin A, µg retinol activity equivalents per 100 g |
| `phytate_mg` | number or blank | Phytate, mg per 100 g; blank = not in KenFCT |
| `his`, `ile`, `leu`, `lys`, `saa`, `aaa`, `thr`, `trp`, `val` | number | Histidine, isoleucine, leucine, lysine, methionine + cysteine, phenylalanine + tyrosine, threonine, tryptophan, valine. mg per g of protein. |
| `digestibility` | number | True protein digestibility, 0–1 |
| `price_kes_per_kg`, `price_date` | number, text | Price in KES per kg and the month it refers to |
| `allergen` | text | Empty, `groundnut` or `soy` |
| `max_share` | number | Largest share allowed in a blend, 0–1 |
| `soak_h`, `cook_min_whole` | number | Soaking hours and cooking minutes when cooked whole |
| `composition_label`, `amino_label`, `phytate_label`, `digestibility_label`, `price_label`, `cooking_label` | text | Source label for each group of columns |

### Current ingredients

| id | KenFCT name (code) | Group | Protein g/100 g | Phytate mg | Price KES/kg | Price label | Max share | Allergen |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `beans` | Beans, kidney, dry, raw (03004) | legume | 20.5 | 623 | 150 | sourced, Feb 2026 | 0.8 | — |
| `cowpea` | Cowpeas, dry, raw (03011) | legume | 25.3 | 543 | 150 | assumed | 0.8 | — |
| `pigeonpea` | Pigeon peas, dry, raw (03021) | legume | 20.9 | 585 | 170 | assumed | 0.8 | — |
| `groundnut` | Ground nut, with skin, dry, raw (10009) | legume | 20.1 | 589 | 300 | assumed | 0.3 | groundnut |
| `soybean` | Soybean, dry, raw (03022) | legume | 34.0 | 425 | 140 | assumed | 0.5 | soy |
| `maize` | Maize, white, whole, dry, raw (01018) | cereal | 7.94 | 615 | 64 | sourced, Mar 2026 | 0.7 | — |
| `sorghum` | Sorghum, white, dry, raw (01039) | cereal | 10.8 | 532 | 80 | assumed | 0.6 | — |
| `millet` | Millet, finger, grain, dried, raw (01027) | cereal | 7.38 | — | 140 | assumed | 0.5 | — |
| `amaranth` | Amaranth, whole grain, dry, raw (01001) | pseudocereal | 14.7 | — | 250 | assumed | 0.3 | — |

### Updating values

1. Open `ingredients.csv` and change the value.
2. Update its label column, for example `price_label` to `MEASURED-spot-check-Naivas-28Nov` with `price_date` set.
3. Restart the server (the file is cached in memory).
4. Run `pytest -q`, since a few tests check KenFCT values (for example, beans protein 20.5 g).

## `references.json`

- **Protein needs** (IOM DRI 2005): 13 g/day (1–3 y), 19 g (4–8 y), 34 g (9–13 y), 46 g (adult women, conservative).
- **Phytate thresholds:** phytate:iron below 1 (Gibson et al. 2010); phytate:zinc below 15 (FAO/WHO categories; Gibson suggests below 18, and we use the stricter value).
- **Greenhouse gas per 100 g protein** (Poore & Nemecek 2018 via Our World in Data): Other Pulses 0.84, Groundnuts 1.23, Grains 2.7, Poultry 5.70, Beef (beef herd) 49.89 kg CO₂e. Soybean is mapped to Other Pulses (an approximation, stated).
- **Formats and fuel** (assumed, editable in the app): flour processing KES 25/kg with a 20-minute porridge; whole-blend processing KES 10/kg; cooking fuel KES 150 per hour per 100 portions.

## `reference_pattern.json`

The amino-acid scoring pattern (mg per g protein) for **children aged 2–5**, from FAO/WHO (1991), the standard used to calculate PDCAAS.

| Amino acid | Key | mg per g protein |
| --- | --- | --- |
| Histidine | `his` | 19 |
| Isoleucine | `ile` | 28 |
| Leucine | `leu` | 66 |
| Lysine | `lys` | 58 |
| Methionine + Cysteine | `saa` | 25 |
| Phenylalanine + Tyrosine | `aaa` | 63 |
| Threonine | `thr` | 34 |
| Tryptophan | `trp` | 11 |
| Valine | `val` | 35 |

## `ratings.csv`

The taste-rating log. Every row has a `source` column:
- `synthetic`: generated for the demo, **always labelled as synthetic on stage**.
- `measured`: real ratings from a Taste Partner, saved by the `/rate` form.

| Column | Meaning |
| --- | --- |
| `timestamp` | When the rating was saved, in UTC (ISO 8601) |
| `round_id` | Tasting round: the session id for real tastings, `r1-synthetic`/`r2-synthetic` for demo rows |
| `session_id`, `sample_code` | Blind tasting session and the 3-digit code the taster saw |
| `blend_id`, `shares_json` | The recipe (resolved by the server from the code, so tasters never see it) |
| `panel` | Who tasted, for example `UoN cafeteria students, 28 Nov`. Required. |
| `age_group` | `child` or `adult` (used by the taste model) |
| `consent` | `yes`/`no`. Child ratings are refused unless consent is confirmed. |
| `taste`, `texture`, `again` | 1–5 face scale: 1 hate, 2 dislike, 3 okay, 4 like, 5 love |
| `source` | `measured` or `synthetic` |

The model's **liking** score for a row is the mean of `taste`, `texture` and `again`.

**Current contents:** 48 `synthetic` rows (2 rounds × 4 blends × 3 adults and 3 children) and no `measured` rows. Older logs without `age_group` or `round_id` load as adult, round `r1`.

To start fresh with only real data, delete the synthetic rows. The taste model trains on every row, so leaving synthetic rows in makes it look better trained than it is. The dashboard warns when synthetic rows are present.

**Persistence:** on the hosted Render demo, the filesystem is ephemeral. Ratings and tasting sessions are kept only until the next deploy, restart or spin-down. Export live ratings with `GET /api/ratings` (JSON) before redeploying, and run real tasting sessions from a long-running instance. See [`docs/deployment.md`](../docs/deployment.md).

### Collecting good ratings

- Create a session in the **Tasting round** tab, so every rating carries its panel, blind code and round.
- One rating per taster per sample; the form walks each taster through their serving order. Offline re-sends are de-duplicated.
- Ask about allergies first (the form requires it), and get written consent for children (the API enforces it).
- Never enter synthetic ratings as `measured`.

## Pre-pitch checklist

- [x] Composition values from KenFCT 2018 (labels updated)
- [x] Amino acids from KenFCT 2018 where available; others labelled literature
- [ ] Spot-check the assumed prices (cowpea, pigeon pea, groundnut, soybean, sorghum, millet, amaranth) and enter them with a date
- [ ] Synthetic ratings removed, or clearly presented as synthetic
- [ ] Real Taste Partner ratings recorded through a tasting session
- [ ] Live ratings exported from the hosted demo before any redeploy
