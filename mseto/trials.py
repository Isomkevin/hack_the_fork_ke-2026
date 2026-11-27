"""Active learning: choose which 3 blends the Taste Partner should cook next.

- Best bet: the highest predicted liking (exploit).
- Safe choice: the highest lower bound (mean − uncertainty), the least likely to disappoint.
- Learning blend: the most informative to taste: high model uncertainty and far from any
  blend already tasted (explore), so its ratings teach the model the most.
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


def novelty(shares: dict[str, float], tasted: list[dict[str, float]]) -> float:
    """0 = identical to a blend already tasted, 1 = shares nothing with any tasted blend."""
    return min((distance(shares, t) for t in tasted), default=1.0)


def pick_next(blends: list[dict], best_observed: float | None, explore: list[dict] | None = None, tasted: list[dict] | None = None) -> list[dict]:
    if not blends:
        return []
    best = best_observed if best_observed is not None else 3.0
    tasted = tasted or []
    pool = blends + (explore or [])
    max_sd = max((b["liking_std"] for b in pool), default=1.0) or 1.0
    for b in pool:
        b["expected_improvement"] = round(_expected_improvement(b["liking_mean"], b["liking_std"], best), 3)
        b["novelty"] = round(novelty(b["shares"], tasted), 2)
        b["information_score"] = round(b["liking_std"] / max_sd + b["novelty"], 3)

    chosen: list[dict] = []

    def take(candidates, role, why):
        # optimiser blends first; the wider feasible pool only if none is different enough
        for group in (candidates, sorted(explore or [], key=candidates_key[role])):
            for c in group:
                if all(distance(c["shares"], x["shares"]) >= MIN_GAP for x in chosen):
                    chosen.append({**c, "role": role, "why": why(c)})
                    return

    candidates_key = {
        "Best bet": lambda b: (-b["liking_mean"], -b["quality_protein_g_per_kes"]),
        "Safe choice": lambda b: (-(b["liking_mean"] - b["liking_std"]), -b["quality_protein_g_per_kes"]),
        "Learning blend": lambda b: -b["information_score"],
    }
    take(
        sorted(blends, key=candidates_key["Best bet"]),
        "Best bet",
        lambda c: "Highest predicted liking among blends that meet every nutrition and cost target.",
    )
    take(
        sorted(blends, key=candidates_key["Safe choice"]),
        "Safe choice",
        lambda c: "Highest worst-case liking (prediction minus uncertainty), so it is least likely to be rejected.",
    )
    take(
        sorted(pool, key=lambda b: -b["information_score"]),
        "Learning blend",
        lambda c: (
            f"Meets every target, but it differs from anything tasted so far by {int(c['novelty'] * 100)}% of its recipe "
            f"and the model is unsure (±{c['liking_std']}), so its ratings teach the model the most."
        ),
    )
    return chosen
