# Data: read before you pitch

Every number in Mseto Lab carries one of four labels: **measured**, **sourced**, **assumed** or **synthetic**. The app's Sources tab shows them all.

## `ingredients.csv` (per 100 g dry ingredient)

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

## `reference_pattern.json`
FAO/WHO (1991) amino-acid scoring pattern for children aged 2–5, used for PDCAAS.

## `ratings.csv`
The taste-rating log. Columns: `round_id`, `session_id`, `sample_code`, `panel`, `age_group` (child/adult), `consent`, the three 1–5 answers, and `source`.
- `synthetic` rows come from `scripts/make_synthetic_ratings.py` (2 rounds, adults and children). **Always present them as synthetic.** Delete them before collecting real data if you want a clean log.
- `measured` rows come from the `/rate` form. Child ratings are refused unless consent is confirmed.

## `sessions.json` (created at runtime, not committed)
Blind tasting sessions: codes, recipes and serving orders.
