"""Multi-objective blend optimiser (NSGA-II via pymoo).

Objectives: maximise protein quality (PDCAAS), minimise cost per portion,
maximise predicted liking. Hard constraints come from the developer's targets.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.core.problem import Problem
from pymoo.optimize import minimize

from .data import Ingredients, reference_vector
from .nutrition import evaluate
from .taste import TasteModel


@dataclass
class Targets:
    min_protein_g_per_portion: float = 15.0
    min_pdcaas: float = 0.85
    max_cost_kes_per_portion: float = 25.0
    portion_g: float = 100.0
    processing_kes_per_kg: float = 20.0
    exclude_allergens: list[str] = field(default_factory=list)
    exclude_ingredients: list[str] = field(default_factory=list)
    min_legume_share: float = 0.3


def _vector_metrics(W: np.ndarray, ing: Ingredients, t: Targets) -> dict[str, np.ndarray]:
    """Vectorised nutrition and cost for a population of normalised blends (rows of W)."""
    protein = ing.vector("protein_g")
    pc = W * protein  # (pop, n)
    p100 = pc.sum(axis=1)
    safe = np.where(p100 > 0, p100, 1.0)
    aa = pc @ ing.amino_matrix() / safe[:, None]
    dig = (pc * ing.vector("digestibility")).sum(axis=1) / safe
    score = np.minimum(1.0, (aa / reference_vector()).min(axis=1))
    pdcaas = score * dig
    cost_portion = ((W * ing.vector("price_kes_per_kg")).sum(axis=1) + t.processing_kes_per_kg) * t.portion_g / 1000
    legume = (W * (ing.table["group"].to_numpy() == "legume")).sum(axis=1)
    return {
        "protein_portion": p100 * t.portion_g / 100,
        "pdcaas": pdcaas,
        "cost_portion": cost_portion,
        "legume_share": legume,
    }


class BlendProblem(Problem):
    def __init__(self, ing: Ingredients, all_ids: list[str], targets: Targets, taste: TasteModel):
        self.ing = ing
        self.all_ids = all_ids
        self.targets = targets
        self.taste = taste
        self.max_share = ing.vector("max_share")
        self.col_index = [all_ids.index(i) for i in ing.ids]
        n = len(ing.ids)
        # constraints: protein, pdcaas, cost, legume share, one per max_share
        super().__init__(n_var=n, n_obj=3, n_ieq_constr=4 + n, xl=0.0, xu=1.0)

    def _full(self, W: np.ndarray) -> np.ndarray:
        full = np.zeros((len(W), len(self.all_ids)))
        full[:, self.col_index] = W
        return full

    def _evaluate(self, X, out, *args, **kwargs):
        sums = X.sum(axis=1, keepdims=True)
        W = np.where(sums > 0, X / np.where(sums > 0, sums, 1.0), 1.0 / X.shape[1])
        m = _vector_metrics(W, self.ing, self.targets)
        like, _ = self.taste.predict_matrix(self._full(W))
        t = self.targets
        out["F"] = np.column_stack([-m["pdcaas"], m["cost_portion"], -like])
        out["G"] = np.column_stack(
            [
                t.min_protein_g_per_portion - m["protein_portion"],
                t.min_pdcaas - m["pdcaas"],
                m["cost_portion"] - t.max_cost_kes_per_portion,
                t.min_legume_share - m["legume_share"],
                W - self.max_share,
            ]
        )


def _clean(weights: np.ndarray, max_share: np.ndarray) -> np.ndarray:
    """Round to whole percentages and drop trace ingredients (< 3%) for a cookable recipe."""
    w = weights / weights.sum()
    w = np.where(w < 0.03, 0.0, w)
    w = np.minimum(w, max_share)
    w = w / w.sum()
    pct = np.round(w * 100)
    pct[np.argmax(pct)] += 100 - pct.sum()
    return pct / 100


def _feasible(r, t: Targets) -> bool:
    return (
        r.protein_g_per_portion >= t.min_protein_g_per_portion - 1e-6
        and r.pdcaas >= t.min_pdcaas - 1e-6
        and r.cost_kes_per_portion <= t.max_cost_kes_per_portion + 1e-6
    )


def optimise(
    ingredients: Ingredients,
    targets: Targets,
    taste: TasteModel,
    pop_size: int = 80,
    generations: int = 120,
    seed: int = 1,
) -> dict:
    allowed = [
        i
        for i in ingredients.ids
        if i not in targets.exclude_ingredients
        and ingredients.table.loc[i, "allergen"] not in targets.exclude_allergens
    ]
    sub = ingredients.subset(allowed)
    problem = BlendProblem(sub, ingredients.ids, targets, taste)
    res = minimize(problem, NSGA2(pop_size=pop_size), ("n_gen", generations), seed=seed, verbose=False)

    if res.X is None:
        return {"feasible": False, "blends": [], "message": "No blend meets all targets. Relax a target and try again."}

    X = np.atleast_2d(res.X)
    seen, blends = set(), []
    for x in X:
        w = _clean(x, sub.vector("max_share"))
        key = tuple(w)
        if key in seen:
            continue
        seen.add(key)
        r = evaluate(w, sub, targets.portion_g, targets.processing_kes_per_kg)
        if not _feasible(r, targets):
            continue
        blends.append(r)

    if not blends:
        return {"feasible": False, "blends": [], "message": "Rounded recipes miss a target. Relax a target slightly."}

    out = _annotate(blends, taste)
    out.sort(key=lambda d: (-d["quality_protein_g_per_kes"]))
    out = diverse(out, min_distance=0.12, limit=24)
    return {"feasible": True, "blends": out, "message": f"{len(out)} distinct trade-off blends found."}


def blend_id(shares: dict[str, float]) -> str:
    return "B" + "-".join(f"{k[:3]}{int(round(v * 100))}" for k, v in sorted(shares.items()))


def _annotate(blends, taste: TasteModel) -> list[dict]:
    mean, std = taste.predict([b.shares for b in blends])
    out = []
    for b, mu, sd in zip(blends, mean, std):
        d = b.to_dict()
        d["blend_id"] = blend_id(b.shares)
        d["liking_mean"] = round(float(mu), 2)
        d["liking_std"] = round(float(sd), 2)
        out.append(d)
    return out


def distance(a: dict[str, float], b: dict[str, float]) -> float:
    """Half the L1 distance between two recipes: 0 = identical, 1 = no shared ingredients."""
    keys = set(a) | set(b)
    return 0.5 * sum(abs(a.get(k, 0.0) - b.get(k, 0.0)) for k in keys)


def diverse(blends: list[dict], min_distance: float, limit: int) -> list[dict]:
    """Keep blends in order, skipping any that is near-identical to one already kept."""
    kept: list[dict] = []
    for b in blends:
        if all(distance(b["shares"], k["shares"]) >= min_distance for k in kept):
            kept.append(b)
        if len(kept) >= limit:
            break
    return kept


def explore_pool(ingredients: Ingredients, targets: Targets, taste: TasteModel, n: int = 3000, seed: int = 7) -> list[dict]:
    """Random feasible recipes across the whole design space, for picking a learning blend."""
    allowed = [
        i
        for i in ingredients.ids
        if i not in targets.exclude_ingredients
        and ingredients.table.loc[i, "allergen"] not in targets.exclude_allergens
    ]
    sub = ingredients.subset(allowed)
    rng = np.random.default_rng(seed)
    max_share = sub.vector("max_share")
    found, seen = [], set()
    for _ in range(n):
        k = rng.integers(2, min(4, len(allowed)) + 1)
        idx = rng.choice(len(allowed), size=k, replace=False)
        w = np.zeros(len(allowed))
        w[idx] = rng.dirichlet(np.ones(k))
        if np.any(w > max_share):
            continue
        w = _clean(w, max_share)
        key = tuple(w)
        if key in seen:
            continue
        seen.add(key)
        r = evaluate(w, sub, targets.portion_g, targets.processing_kes_per_kg)
        legume = sum(v for i, v in r.shares.items() if sub.table.loc[i, "group"] == "legume")
        if _feasible(r, targets) and legume >= targets.min_legume_share:
            found.append(r)
    return _annotate(found, taste)
