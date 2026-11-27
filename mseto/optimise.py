"""Multi-objective blend optimiser (NSGA-II via pymoo).

Objectives: maximise protein quality (PDCAAS), minimise all-in cost per portion
(ingredients + processing + cooking fuel), maximise predicted liking for the target
audience. Hard constraints come from the developer's targets and ingredient locks.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.core.problem import Problem
from pymoo.optimize import minimize

from .data import Ingredients, load_references, reference_vector
from .nutrition import TRACE, Settings, evaluate
from .taste import TasteModel


@dataclass
class Targets:
    min_protein_g_per_portion: float = 15.0
    min_pdcaas: float = 0.75
    max_cost_kes_per_portion: float = 25.0
    portion_g: float = 100.0
    product_format: str = "flour"
    processing_kes_per_kg: float | None = None
    fuel_kes_per_hour_per_100: float | None = None
    exclude_allergens: list[str] = field(default_factory=list)
    exclude_ingredients: list[str] = field(default_factory=list)
    min_legume_share: float = 0.3
    audience: str = "child"
    ingredient_settings: dict = field(default_factory=dict)  # {id: {min, max, price, include}}

    def settings(self) -> Settings:
        return Settings(self.portion_g, self.product_format, self.processing_kes_per_kg, self.fuel_kes_per_hour_per_100)

    def excluded(self) -> set[str]:
        out = set(self.exclude_ingredients)
        out |= {i for i, s in self.ingredient_settings.items() if s and s.get("include") is False}
        return out


def allowed_ingredients(ingredients: Ingredients, t: Targets) -> Ingredients:
    ing = ingredients.with_overrides(t.ingredient_settings)
    keep = [i for i in ing.ids if i not in t.excluded() and ing.table.loc[i, "allergen"] not in t.exclude_allergens]
    return ing.subset(keep)


def _vector_metrics(W: np.ndarray, ing: Ingredients, t: Targets) -> dict[str, np.ndarray]:
    """Vectorised nutrition and all-in cost for a population of normalised blends (rows of W)."""
    s = t.settings()
    protein = ing.vector("protein_g")
    pc = W * protein
    p100 = pc.sum(axis=1)
    safe = np.where(p100 > 0, p100, 1.0)
    aa = pc @ ing.amino_matrix() / safe[:, None]
    dig = (pc * ing.vector("digestibility")).sum(axis=1) / safe
    pdcaas = np.minimum(1.0, (aa / reference_vector()).min(axis=1)) * dig
    if t.product_format == "flour":
        cook_min = np.full(len(W), float(load_references()["formats"]["flour"]["cook_min"]))
    else:
        cook_min = np.where(W >= TRACE, ing.vector("cook_min_whole"), 0.0).max(axis=1)
    cost = (
        (W * ing.vector("price_kes_per_kg")).sum(axis=1) * t.portion_g / 1000
        + s.processing() * t.portion_g / 1000
        + cook_min / 60 * s.fuel_rate() / 100
    )
    legume = (W * (ing.table["group"].to_numpy() == "legume")).sum(axis=1)
    return {"protein_portion": p100 * t.portion_g / 100, "pdcaas": pdcaas, "cost_portion": cost, "legume_share": legume}


class BlendProblem(Problem):
    def __init__(self, ing: Ingredients, all_ids: list[str], targets: Targets, taste: TasteModel):
        self.ing, self.all_ids, self.targets, self.taste = ing, all_ids, targets, taste
        self.max_share = ing.vector("max_share")
        self.min_share = ing.min_shares()
        self.col_index = [all_ids.index(i) for i in ing.ids]
        n = len(ing.ids)
        super().__init__(n_var=n, n_obj=3, n_ieq_constr=4 + 2 * n, xl=0.0, xu=1.0)

    def _full(self, W: np.ndarray) -> np.ndarray:
        full = np.zeros((len(W), len(self.all_ids)))
        full[:, self.col_index] = W
        return full

    def _evaluate(self, X, out, *args, **kwargs):
        sums = X.sum(axis=1, keepdims=True)
        W = np.where(sums > 0, X / np.where(sums > 0, sums, 1.0), 1.0 / X.shape[1])
        m = _vector_metrics(W, self.ing, self.targets)
        like, _ = self.taste.predict_matrix(self._full(W), self.targets.audience)
        t = self.targets
        out["F"] = np.column_stack([-m["pdcaas"], m["cost_portion"], -like])
        out["G"] = np.column_stack(
            [
                t.min_protein_g_per_portion - m["protein_portion"],
                t.min_pdcaas - m["pdcaas"],
                m["cost_portion"] - t.max_cost_kes_per_portion,
                t.min_legume_share - m["legume_share"],
                W - self.max_share,
                self.min_share - W,
            ]
        )


def _clean(weights: np.ndarray, max_share: np.ndarray, min_share: np.ndarray) -> np.ndarray:
    """Round to whole percentages and drop trace ingredients for a cookable recipe (locks kept)."""
    w = weights / weights.sum()
    w = np.where((w < TRACE) & (min_share <= 0), 0.0, w)
    w = np.clip(w, min_share, max_share)
    w = w / w.sum()
    pct = np.round(w * 100)
    pct[np.argmax(pct)] += 100 - pct.sum()
    return pct / 100


def _feasible(r, t: Targets, ing: Ingredients) -> bool:
    shares = np.array([r.shares.get(i, 0.0) for i in ing.ids])
    return (
        r.protein_g_per_portion >= t.min_protein_g_per_portion - 1e-6
        and r.pdcaas >= t.min_pdcaas - 1e-6
        and r.cost_kes_per_portion <= t.max_cost_kes_per_portion + 1e-6
        and bool(np.all(shares >= ing.min_shares() - 0.011))
        and bool(np.all(shares <= ing.vector("max_share") + 0.011))
    )


def blend_id(shares: dict[str, float]) -> str:
    return "B" + "-".join(f"{k[:3]}{int(round(v * 100))}" for k, v in sorted(shares.items()))


def blend_name(shares: dict[str, float], ingredients: Ingredients) -> str:
    """Readable name from the two largest ingredients, e.g. 'Cowpea–Maize 38/31'."""
    top = sorted(shares.items(), key=lambda kv: -kv[1])[:2]
    short = lambda i: ingredients.table.loc[i, "name"].split(",")[0].split(" (")[0]  # noqa: E731
    return "–".join(short(i) for i, _ in top) + " " + "/".join(str(int(round(v * 100))) for _, v in top)


def annotate(blends, taste: TasteModel, audience: str, ingredients: Ingredients) -> list[dict]:
    mean, std = taste.predict([b.shares for b in blends], audience)
    out = []
    for b, mu, sd in zip(blends, mean, std):
        d = b.to_dict()
        d["blend_id"] = blend_id(b.shares)
        d["name"] = blend_name(b.shares, ingredients)
        d["audience"] = audience
        d["liking_mean"] = round(float(mu), 2)
        d["liking_std"] = round(float(sd), 2)
        out.append(d)
    return out


def distance(a: dict[str, float], b: dict[str, float]) -> float:
    """Half the L1 distance between two recipes: 0 = identical, 1 = no shared ingredients."""
    keys = set(a) | set(b)
    return 0.5 * sum(abs(a.get(k, 0.0) - b.get(k, 0.0)) for k in keys)


def diverse(blends: list[dict], min_distance: float, limit: int) -> list[dict]:
    kept: list[dict] = []
    for b in blends:
        if all(distance(b["shares"], k["shares"]) >= min_distance for k in kept):
            kept.append(b)
        if len(kept) >= limit:
            break
    return kept


def optimise(ingredients: Ingredients, targets: Targets, taste: TasteModel, pop_size: int = 80, generations: int = 120, seed: int = 1) -> dict:
    sub = allowed_ingredients(ingredients, targets)
    if len(sub.ids) < 2:
        return {"feasible": False, "blends": [], "message": "Allow at least two ingredients."}
    if sub.min_shares().sum() > 1.0 + 1e-9:
        return {"feasible": False, "blends": [], "message": "Minimum shares add up to more than 100%."}
    problem = BlendProblem(sub, ingredients.ids, targets, taste)
    res = minimize(problem, NSGA2(pop_size=pop_size), ("n_gen", generations), seed=seed, verbose=False)
    if res.X is None:
        return {"feasible": False, "blends": [], "message": "No blend meets all targets. Relax a target and try again."}

    seen, blends = set(), []
    for x in np.atleast_2d(res.X):
        w = _clean(x, sub.vector("max_share"), sub.min_shares())
        if tuple(w) in seen:
            continue
        seen.add(tuple(w))
        r = evaluate(w, sub, targets.settings())
        if _feasible(r, targets, sub):
            blends.append(r)
    if not blends:
        return {"feasible": False, "blends": [], "message": "Rounded recipes miss a target. Relax a target slightly."}

    out = annotate(blends, taste, targets.audience, sub)
    out.sort(key=lambda d: -d["quality_protein_g_per_kes"])
    out = diverse(out, min_distance=0.12, limit=24)
    return {"feasible": True, "blends": out, "message": f"{len(out)} distinct trade-off blends found."}


def explore_pool(ingredients: Ingredients, targets: Targets, taste: TasteModel, n: int = 3000, seed: int = 7) -> list[dict]:
    """Random feasible recipes across the whole design space, for picking a learning blend."""
    sub = allowed_ingredients(ingredients, targets)
    if len(sub.ids) < 2:
        return []
    rng = np.random.default_rng(seed)
    max_share, min_share = sub.vector("max_share"), sub.min_shares()
    locked = np.flatnonzero(min_share > 0)
    found, seen = [], set()
    for _ in range(n):
        k = int(rng.integers(2, min(4, len(sub.ids)) + 1))
        idx = np.union1d(rng.choice(len(sub.ids), size=k, replace=False), locked)
        w = np.zeros(len(sub.ids))
        w[idx] = rng.dirichlet(np.ones(len(idx)))
        if np.any(w > max_share):
            continue
        w = _clean(w, max_share, min_share)
        if tuple(w) in seen:
            continue
        seen.add(tuple(w))
        r = evaluate(w, sub, targets.settings())
        legume = sum(v for i, v in r.shares.items() if sub.table.loc[i, "group"] == "legume")
        if _feasible(r, targets, sub) and legume >= targets.min_legume_share:
            found.append(r)
    return annotate(found, taste, targets.audience, sub)
