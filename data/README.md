# Data — read before you pitch

Every number in Mseto Lab carries one of four labels: **measured**, **sourced**, **assumed** or **synthetic**. The jury grid rewards this.

## `ingredients.csv`

Values per 100 g of the dry ingredient as purchased.

| Columns | Meaning | Current label | Action before pitching |
| --- | --- | --- | --- |
| `protein_g`, `energy_kcal`, `iron_mg`, `zinc_mg` | Composition | `ASSUMED-verify-KenFCT2018`: typical published values, **not yet checked** against the Kenya Food Composition Tables 2018 | Replace with the KenFCT 2018 values, then set `composition_label` to `SOURCED-KenFCT2018` |
| `his` … `val` | Amino acids, mg per g of protein | `REFERENCE-verify-FAO-INFOODS`: typical literature values | Check against the FAO/INFOODS amino-acid data (or KenFCT if it includes amino acids) |
| `digestibility` | True protein digestibility (0–1) | Typical literature values | Cite the source you use |
| `price_kes_per_kg` | Retail price in Nairobi | `ASSUMED-replace-with-market-data` | Replace with national market price data or a supermarket spot check, and note the date |
| `max_share` | Maximum share of an ingredient in a blend | Team design choice | Keep it, and justify it with taste and texture reasoning |
| `allergen` | Allergen flag | — | Groundnut and soy are flagged |

The app shows these labels in the UI. Never present an `ASSUMED` value as sourced.

## `reference_pattern.json`

The amino-acid scoring pattern (mg per g protein) for **children aged 2–5**, from FAO/WHO (1991), the standard used to calculate PDCAAS. Cite it as the source.

## `ratings.csv`

The taste-rating log. Every row has a `source` column:
- `synthetic`: generated for the demo, **always labelled as synthetic on stage**.
- `measured`: real ratings collected from a Taste Partner. Record the panel (who tasted) and the date.

To start fresh with only real data, delete the synthetic rows.

**Persistence:** on the hosted Render demo, the filesystem is ephemeral. Ratings submitted through `/rate` are kept only until the next deploy, restart or spin-down, which then restores the committed `ratings.csv`. Export live ratings with `GET /api/ratings` (JSON) before redeploying, then convert the rows back into this CSV to keep them.
