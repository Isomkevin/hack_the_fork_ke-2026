# Data: read before you pitch

Every number in Mseto Lab carries one of four labels: **measured**, **sourced**, **assumed** or **synthetic**. The app's Sources tab shows them all.

<<<<<<< HEAD
| Label | Meaning |
| --- | --- |
| **measured** | Collected by the team or a partner: real Taste Partner ratings, lab results, market price checks |
| **sourced** | Taken from a named, citable source (for example the FAO/WHO 1991 amino-acid pattern) |
| **assumed** | A typical or placeholder value that has not been checked. Never present it as sourced. |
| **synthetic** | Generated for a demo. Always say so on stage. |

The files in this folder:

| File | What it holds | Current label |
| --- | --- | --- |
| `ingredients.csv` | Composition, amino acids, digestibility, prices, limits, allergens for 9 ingredients | `ASSUMED` / `REFERENCE`, not yet verified |
| `reference_pattern.json` | FAO/WHO 1991 amino-acid scoring pattern for children aged 2–5 | `SOURCED-FAO-WHO-1991` |
| `ratings.csv` | Taste ratings log | `synthetic` rows from the demo script, `measured` rows from real tastings |

## `ingredients.csv`
=======
## `ingredients.csv` (per 100 g dry ingredient)
>>>>>>> v2-claude

| Columns | Source | Label |
| --- | --- | --- |
| `kenfct_code`, `energy_kcal`, `protein_g`, `fat_g`, `fibre_g`, `iron_mg`, `zinc_mg`, `vita_rae_ug` | Kenya Food Composition Tables 2018, Table 1 | `SOURCED-KenFCT2018-<code>` |
| `phytate_mg` | KenFCT 2018 Table 2c. Not available for finger millet or amaranth (left blank, so totals are lower bounds). | `SOURCED-KenFCT2018-Table2c-<code>` / `MISSING` |
| `his` … `val` (mg per g protein) | KenFCT 2018 Table 3b (mg per g N ÷ 6.25) for beans, groundnut, sorghum and maize. Maize Met+Cys and Trp are printed as trace, so literature values are used. Others are literature values. | `SOURCED-KenFCT2018-Table3b` / `REFERENCE-literature` |
| `digestibility` | Typical literature values for true protein digestibility | `ASSUMED-literature` |
| `price_kes_per_kg`, `price_date` | Beans and maize: IFPRI Food Security Portal Kenya monthly reports (Feb/Mar 2026). Others: assumed. | `SOURCED-…` / `ASSUMED-spot-check` |
| `soak_h`, `cook_min_whole` | Typical institutional practice | `ASSUMED-typical-practice` |
| `max_share`, `allergen` | Team design choices (groundnut and soy flagged) | — |

Prices entered in the app override these and are labelled `USER-ENTERED`.

## `references.json`
- Protein needs (IOM DRI 2005)
- Phytate thresholds (Gibson et al. 2010; FAO/WHO)
- Greenhouse-gas emissions per 100 g protein (Poore & Nemecek 2018 via Our World in Data; soy is mapped to "Other Pulses", stated)
- Product formats, processing and fuel cost defaults (assumed)
- The full source list with URLs

### Column dictionary

| Column | Type | Meaning |
| --- | --- | --- |
| `id` | text | Short unique id used in recipes, the API and rating logs. Keep it stable. |
| `name` | text | Display name |
| `group` | text | `legume`, `cereal` or `pseudocereal`. Only `legume` counts towards the minimum legume share. |
| `protein_g` | number | Protein, g per 100 g |
| `energy_kcal` | number | Energy, kcal per 100 g |
| `iron_mg`, `zinc_mg` | number | Iron and zinc, mg per 100 g |
| `his`, `ile`, `leu`, `lys`, `saa`, `aaa`, `thr`, `trp`, `val` | number | Histidine, isoleucine, leucine, lysine, methionine + cysteine, phenylalanine + tyrosine, threonine, tryptophan, valine. mg per g of protein. |
| `digestibility` | number | True protein digestibility, 0–1 |
| `price_kes_per_kg` | number | Price in KES per kg |
| `allergen` | text | Empty, `groundnut` or `soy` |
| `max_share` | number | Largest share allowed in a blend, 0–1 |
| `composition_label` | text | Source label for protein, energy, iron and zinc |
| `amino_label` | text | Source label for the amino-acid columns |
| `price_label` | text | Source label for the price |

### Current ingredients

| id | Name | Group | Protein g/100 g | Price KES/kg | Max share | Allergen |
| --- | --- | --- | --- | --- | --- | --- |
| `beans` | Common beans (dry) | legume | 22.0 | 160 | 0.8 | — |
| `cowpea` | Cowpea (dry) | legume | 23.0 | 150 | 0.8 | — |
| `pigeonpea` | Pigeon pea (dry) | legume | 21.0 | 170 | 0.8 | — |
| `groundnut` | Groundnut (raw) | legume | 25.0 | 300 | 0.3 | groundnut |
| `soybean` | Soybean (dry) | legume | 36.0 | 140 | 0.5 | soy |
| `maize` | Maize (whole meal) | cereal | 9.0 | 60 | 0.7 | — |
| `sorghum` | Sorghum (whole grain) | cereal | 10.6 | 80 | 0.6 | — |
| `millet` | Finger millet | cereal | 7.3 | 140 | 0.5 | — |
| `amaranth` | Amaranth (grain) | pseudocereal | 14.0 | 250 | 0.3 | — |

All values in this table are currently **assumed**. Check `ingredients.csv` for the full set of columns.

### Replacing assumed values

1. Open `ingredients.csv`.
2. For each ingredient, replace the composition, amino-acid, digestibility and price values with sourced ones.
3. Update the label columns, for example `composition_label` to `SOURCED-KenFCT2018`, and note the source and date for prices.
4. Restart the server (the file is cached in memory).
5. Run `pytest -q`, since a few tests depend on the values (for example, maize being lysine-limited).

## `reference_pattern.json`
FAO/WHO (1991) amino-acid scoring pattern for children aged 2–5, used for PDCAAS.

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
The taste-rating log. Columns: `round_id`, `session_id`, `sample_code`, `panel`, `age_group` (child/adult), `consent`, the three 1–5 answers, and `source`.
- `synthetic` rows come from `scripts/make_synthetic_ratings.py` (2 rounds, adults and children). **Always present them as synthetic.** Delete them before collecting real data if you want a clean log.
- `measured` rows come from the `/rate` form. Child ratings are refused unless consent is confirmed.

<<<<<<< HEAD
The taste-rating log. Every row has a `source` column:
- `synthetic`: generated for the demo, **always labelled as synthetic on stage**.
- `measured`: real ratings collected from a Taste Partner. Record the panel (who tasted) and the date.

| Column | Meaning |
| --- | --- |
| `timestamp` | When the rating was saved, in UTC (ISO 8601, to the second) |
| `blend_id` | Id of the recipe, for example `Bbea50-mai50` |
| `shares_json` | The recipe as JSON, ingredient id to share, keys sorted |
| `panel` | Who tasted, for example `UoN cafeteria students, 27 Nov`. Required. |
| `taste` | 1–5 face scale: 1 hate, 2 dislike, 3 okay, 4 like, 5 love |
| `texture` | 1–5, same scale |
| `again` | 1–5, "would you eat it again?" |
| `source` | `measured` or `synthetic` |

The model's **liking** score for a row is the mean of `taste`, `texture` and `again`.

**Current contents:** the committed file holds 32 `synthetic` rows (8 blends × 4 tasters, panel `synthetic-demo`) and no `measured` rows. The hosted demo therefore starts with a trained model that is learning from synthetic data only.

To start fresh with only real data, delete the synthetic rows. The taste model trains on every row in this file, synthetic and measured alike, so leaving synthetic rows in makes the model look better trained than it is. The dashboard warns when synthetic rows are present.

**Persistence:** on the hosted Render demo, the filesystem is ephemeral. Ratings submitted through `/rate` are kept only until the next deploy, restart or spin-down, which then restores the committed `ratings.csv`. Export live ratings with `GET /api/ratings` (JSON) before redeploying, then convert the rows back into this CSV to keep them. See [`docs/deployment.md`](../docs/deployment.md).

### Collecting good ratings

- Record the panel name and date every time. Do not leave it blank.
- One rating per taster per blend. The system does not stop duplicates.
- Ask about allergies first, and get written consent for children.
- Do not enter synthetic ratings as `measured`.

## Pre-pitch checklist

- [ ] Composition values replaced with KenFCT 2018 (labels updated)
- [ ] Amino-acid values checked against FAO/INFOODS
- [ ] Prices replaced with market data, with a date
- [ ] Synthetic ratings removed, or clearly presented as synthetic
- [ ] Real Taste Partner ratings recorded with panel names
- [ ] Live ratings exported from the hosted demo before any redeploy
=======
## `sessions.json` (created at runtime, not committed)
Blind tasting sessions: codes, recipes and serving orders.
>>>>>>> v2-claude
