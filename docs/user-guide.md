# User guide

Two people use Mseto Lab:

- **The product developer** at a legume processor, who designs blends on the dashboard.
- **The Taste Partner**, an institution (school kitchen, cafeteria, community group) that cooks and rates the blends.

Live demo: https://mseto-lab.onrender.com

Video walkthrough (2 minutes): [watch on YouTube](https://youtu.be/-L3B26m9-9M). It shows the dashboard, creating a blind tasting session, the cooking card and the phone rating form in Kiswahili.

## The loop

```
Developer sets targets ──► Mseto Lab proposes blends and the next 3 to cook
        ▲                                   │
        │                                   ▼
 Taste model retrains  ◄── Taste Partner cooks, tastes and rates on a phone
```

Each round the model learns what real eaters like, so the next round's suggestions improve.

## For the product developer: the dashboard

Open the dashboard at `/`.

### 1. Set your targets

| Control | Range on the dashboard | Default | Meaning |
| --- | --- | --- | --- |
| Min protein per portion | 8–30 g | 15 g | Least protein each dry portion must give |
| Min protein quality (PDCAAS) | 0.50–0.95 | 0.85 | How completely the protein covers a young child's amino-acid needs. 1.0 is complete. |
| Max cost per portion | KES 5–60 | KES 25 | Most the ingredients plus processing may cost per portion |
| Portion size (dry) | 50–200 g | 100 g | Dry mass of one portion |
| Processing cost | KES 0–80 per kg | KES 20 per kg | Assumed cost of milling, mixing and packing. This is an assumption. |
| Exclude groundnut / Exclude soy | checkboxes | off | Removes every ingredient with that allergen |

Press **Design blends**. The button shows "Optimising…" while it works. On the free hosted demo this takes **about 70 seconds** (measured on 27 Nov 2026), because the search is CPU-heavy and the free plan has little CPU. Do not press the button again or reload the page while it runs. On a typical laptop it is much faster.

### 2. Read the results

- **Summary figures** at the top describe the first suggested blend (the "Best bet") and compare it with the githeri baseline: quality protein per portion, PDCAAS and its limiting amino acid, cost per portion, and quality protein per KES. The percentage shows the change against githeri.
- The blend's detail panel opens automatically for that blend.
- **Trade-off chart.** Each dot is a blend that meets every target.
  - Horizontal axis: cost per portion. Vertical axis: PDCAAS. Dot size: protein per portion.
  - Dot colour: predicted liking. Hover for the blend id and liking range.
  - The grey diamond is a **githeri-style 50/50 beans and maize** blend, evaluated with the same maths, so you can see what the optimiser adds over a familiar staple.
- **Next tasting round.** Three blends for the Taste Partner to cook (see below).
- **Candidate blends.** The full table. Click a row or a dot to open the blend.

### 3. Open a blend

Opening a blend shows:

- **Recipe** with percentage bars.
- **Amino-acid scores** against the child reference. The shortest bar is the **limiting amino acid**. A score of 1.0 means the need is met.
- **Nutrition per portion**: energy, protein, quality protein (protein × PDCAAS), iron, zinc, PDCAAS and digestibility, cost, allergens.
- **Predicted liking** with its ± range. A wide range means the model is unsure and the blend needs tasting.
- **Rate this blend**: a link to the rating form for that blend.
- **Generate spec sheet**: recipe per portion and per 10 kg batch, nutrition label, cost, allergens, and a plain-English explanation. Use this in tenders. The explanation says whether it came from a template or from Amazon Bedrock.

### The three suggested blends

| Role | What it is | Why it is useful |
| --- | --- | --- |
| **Best bet** | Highest predicted liking among blends that meet every target | The blend most likely to succeed |
| **Safe choice** | Highest worst-case liking (prediction minus uncertainty) | Least likely to be rejected |
| **Learning blend** | The blend the model is least sure about | Its ratings teach the model the most |

The three always differ by at least 20% of their composition, so no tasting slot is wasted. If you change the targets or add ratings, the suggestions change.

### "No blend meets all targets"

The targets are too strict for the ingredient data. The message reports the highest PDCAAS that is reachable. Lower the PDCAAS target, raise the cost limit, lower the protein target, or allow more ingredients (untick an allergen exclusion).

### What the labels mean

The **Data labels** panel shows where each number comes from. Every number is one of **measured**, **sourced**, **assumed** or **synthetic**. Treat `ASSUMED` values as unverified. See [`data/README.md`](../data/README.md).

### The taste model panel

| What you see | Meaning |
| --- | --- |
| "Prior only on N ratings" | Fewer than 3 ratings. The model knows nothing about taste, and every blend shows 3.0 ± 1.0. |
| "Trained on N ratings (M measured, S synthetic)" | How much it has learned from. Synthetic ratings are counted too. |
| "Error: ± X (cross-validated MAE, 1–5 scale)" | Typical prediction error in rating points. Shown once there are 10 or more ratings, otherwise "not enough ratings yet". |
| "Includes SYNTHETIC demo ratings" | A warning shown whenever any synthetic rating is in the file |
| "Panels: …" | Panel names from measured ratings |

## For the Taste Partner: the rating form

The form works on any phone browser. It does not need an account.

### Running a tasting round

1. **Choose the blends.** On the dashboard, use the three cards under "Next tasting round". Each card has an **Open rating form for this blend** link. Send that link to the person running the tasting (a message or QR code works).
2. **Cook.** Use the recipe percentages. The spec sheet gives grams per portion and per 10 kg batch. Prepare food in the partner's own kitchen.
3. **Check allergies first.** See [Safety at tastings](#safety-at-tastings).
4. **Taste and rate.** Each taster answers three questions. Fill in one form per taster.
5. **Return to the dashboard** and press **Design blends** again. The model has retrained and the next suggestions reflect the new ratings.

### Filling in the form

1. Pick the blend (already selected if you used the link from the dashboard). The recipe is shown under the blend name.
2. If the blend contains **groundnut or soy**, tick the allergy confirmation. You cannot save without it.
3. Enter the **panel name**: who is tasting, for example "UoN cafeteria students, 27 Nov". The name is remembered on that phone.
4. Tap a face for each question, on a 5-point scale (hate, dislike, okay, like, love):
   - How does it taste?
   - How is the texture?
   - Would you eat it again?
5. Tap **Save rating**. After saving, tap **Rate another taster** for the next person.

Ratings are saved as **measured** data with your panel name. Use one form submission per taster per blend: the system does not stop duplicates.

If you open `/rate` without a blend in the link, the form runs the optimiser to offer the current three suggested blends instead. On the hosted demo that can take about a minute, so use the link from the dashboard when you can.

### On the hosted demo

Ratings submitted to https://mseto-lab.onrender.com are **lost when the service restarts or redeploys**. Before a redeploy, export them from `/api/ratings`. See [deployment.md](deployment.md#ratings-do-not-persist-on-render).

## Synthetic demo ratings

`scripts/make_synthetic_ratings.py` writes 32 ratings (8 blends × 4 tasters) labelled `synthetic`, so the taste model has something to learn from in a demo. They come from an assumed preference function, **not** from real eaters. Always say they are synthetic when presenting. Delete them before collecting real data. See [`data/README.md`](../data/README.md).

## Safety at tastings

- Ask about allergies before every tasting. Groundnut and soy are flagged, and the form requires an allergy confirmation for those blends.
- Children taste only with written consent from the school and parents.
- Prepare food in the partner's kitchen, following its hygiene rules.
- Mseto Lab does not replace laboratory testing. Texture, cooking behaviour and shelf life are not modelled.

## Frequently asked questions

**Why does the taste prediction say 3.0 ± 1.0?** There are fewer than 3 ratings, so the model is only using its prior. It will not guess.

**Why are there so few blends?** Blends closer than 12% to one already listed are hidden, and the list is capped at 24.

**Can I add my own ingredients?** Yes, by adding a row to `data/ingredients.csv`. See [development.md](development.md#adding-or-changing-ingredients).

**Is this a nutrition claim?** No. Values are labelled as assumed until verified against Kenyan food composition data. Verify them before making any label or tender claim.
