"""Active learning: choose which 3 blends the Taste Partner should cook next.

- Best bet: the highest predicted liking (exploit).
- Safe choice: the highest lower bound (mean − std), which is least likely to disappoint.
- Learning blend: where the model is most uncertain across the whole feasible space
  (explore), so its ratings teach the model the most.
The three must differ meaningfully, so a tasting round never wastes a slot.
"""

from __future__ import annotations

import math

from .optimise import distance

MIN_GAP = 0.2  # recipes must differ by at least 20% of their composition


def _expected_improvement(mu: float, sd: float, best: float, xi: float = 0.05) -> float:
    if sd <= 1e-9:
        return max(0.0, mu - best - xi)
    z = (mu - best - xi) / sd
    pdf = math.exp(-0.5 * z * z) / math.sqrt(2 * math.pi)
    cdf = 0.5 * (1 + math.erf(z / math.sqrt(2)))
    return (mu - best - xi) * cdf + sd * pdf


def pick_next(blends: list[dict], best_observed: float | None, explore: list[dict] | None = None) -> list[dict]:
    if not blends:
        return []
    best = best_observed if best_observed is not None else 3.0
    for b in blends + (explore or []):
        b["expected_improvement"] = round(_expected_improvement(b["liking_mean"], b["liking_std"], best), 3)

    chosen: list[dict] = []

    def take(candidates, role, why):
        for c in candidates:
            if all(distance(c["shares"], x["shares"]) >= MIN_GAP for x in chosen):
                chosen.append({**c, "role": role, "why": why})
                return

    take(
        sorted(blends, key=lambda b: (-b["liking_mean"], -b["quality_protein_g_per_kes"])),
        "Best bet",
        "Highest predicted liking among blends that meet every nutrition and cost target.",
    )
    take(
        sorted(blends, key=lambda b: -(b["liking_mean"] - b["liking_std"])),
        "Safe choice",
        "Highest worst-case liking (prediction minus uncertainty), so it is least likely to be rejected.",
    )
    take(
        sorted(blends + (explore or []), key=lambda b: (-b["liking_std"], -b["expected_improvement"])),
        "Learning blend",
        "Meets every target, but the model is least sure how it tastes, so its ratings teach the model the most.",
    )
    return chosen
