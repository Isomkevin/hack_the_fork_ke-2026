"""Taste model: predicts overall liking (1–5) for a blend and an audience, with honest uncertainty.

Gaussian process regression on blend composition plus the taster's age group.
The ± range reported is the MODEL's uncertainty (what more ratings would teach us),
excluding the irreducible taster-to-taster noise, which is reported separately.
With no ratings it returns the scale midpoint and a wide range.
"""

from __future__ import annotations

import copy
import warnings
from dataclasses import dataclass

import numpy as np
from sklearn.exceptions import ConvergenceWarning
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import ConstantKernel, RBF, WhiteKernel
from sklearn.model_selection import KFold

warnings.filterwarnings("ignore", category=ConvergenceWarning)

PRIOR_MEAN = 3.0
PRIOR_STD = 1.0
MIN_RATINGS = 3
AUDIENCES = ("child", "adult")


@dataclass
class TasteModel:
    ingredient_ids: list[str]
    gp: GaussianProcessRegressor | None
    gp_latent: GaussianProcessRegressor | None  # same fit, noise term removed for prediction
    n_ratings: int
    n_measured: int
    n_children: int
    cv_mae: float | None
    taster_noise_sd: float | None

    def features(self, shares_list: list[dict[str, float]], audience: str) -> np.ndarray:
        child = 1.0 if audience == "child" else 0.0
        return np.array([[s.get(i, 0.0) for i in self.ingredient_ids] + [child] for s in shares_list])

    def predict(self, shares_list: list[dict[str, float]], audience: str = "child") -> tuple[np.ndarray, np.ndarray]:
        n = len(shares_list)
        if self.gp is None or n == 0:
            return np.full(n, PRIOR_MEAN), np.full(n, PRIOR_STD)
        X = self.features(shares_list, audience)
        mean, std = self.gp_latent.predict(X, return_std=True)
        return np.clip(mean, 1.0, 5.0), std

    def predict_matrix(self, X_shares: np.ndarray, audience: str = "child") -> tuple[np.ndarray, np.ndarray]:
        """Predict from a share matrix whose columns follow `ingredient_ids`."""
        if self.gp is None:
            return np.full(len(X_shares), PRIOR_MEAN), np.full(len(X_shares), PRIOR_STD)
        child = np.full((len(X_shares), 1), 1.0 if audience == "child" else 0.0)
        mean, std = self.gp_latent.predict(np.hstack([X_shares, child]), return_std=True)
        return np.clip(mean, 1.0, 5.0), std

    def info(self) -> dict:
        return {
            "trained": self.gp is not None,
            "n_ratings": self.n_ratings,
            "n_measured": self.n_measured,
            "n_children": self.n_children,
            "cv_mae": None if self.cv_mae is None else round(self.cv_mae, 3),
            "taster_noise_sd": None if self.taster_noise_sd is None else round(self.taster_noise_sd, 2),
            "method": "Gaussian process regression (RBF + noise kernel) on blend shares + age group",
            "note": (
                "Prior only: no ratings yet, predictions are the scale midpoint ± 1."
                if self.gp is None
                else "± is model uncertainty (shrinks with more ratings). Taster-to-taster spread is reported separately. "
                "Error is cross-validated mean absolute error."
            ),
        }


def _make_gp() -> GaussianProcessRegressor:
    kernel = ConstantKernel(1.0, (1e-2, 1e2)) * RBF(length_scale=0.3, length_scale_bounds=(0.1, 5.0)) + WhiteKernel(
        noise_level=0.3, noise_level_bounds=(1e-3, 2.0)
    )
    return GaussianProcessRegressor(kernel=kernel, normalize_y=True, n_restarts_optimizer=2, random_state=0)


def _latent(gp: GaussianProcessRegressor) -> GaussianProcessRegressor:
    """Copy of a fitted GP that predicts the latent function: the training noise stays in the
    fit (L_, alpha_), but the white-noise term is dropped from the prediction kernel."""
    g = copy.copy(gp)
    g.kernel_ = gp.kernel_.k1
    return g


def _xy(ratings: list[dict], ids: list[str]) -> tuple[np.ndarray, np.ndarray]:
    X = np.array([[r["shares"].get(i, 0.0) for i in ids] + [1.0 if r["age_group"] == "child" else 0.0] for r in ratings])
    y = np.array([r["liking"] for r in ratings])
    return X, y


def train(ratings: list[dict], ingredient_ids: list[str], cross_validate: bool = True) -> TasteModel:
    n_measured = sum(1 for r in ratings if r["source"] == "measured")
    n_children = sum(1 for r in ratings if r["age_group"] == "child")
    if len(ratings) < MIN_RATINGS:
        return TasteModel(ingredient_ids, None, None, len(ratings), n_measured, n_children, None, None)

    X, y = _xy(ratings, ingredient_ids)
    cv_mae = None
    if cross_validate and len(ratings) >= 10:
        errors = []
        for train_idx, test_idx in KFold(n_splits=5, shuffle=True, random_state=0).split(X):
            gp = _make_gp().fit(X[train_idx], y[train_idx])
            errors.extend(np.abs(gp.predict(X[test_idx]) - y[test_idx]))
        cv_mae = float(np.mean(errors))

    gp = _make_gp().fit(X, y)
    noise_sd = float(np.sqrt(gp.kernel_.k2.noise_level)) * float(np.std(y) or 1.0)
    return TasteModel(ingredient_ids, gp, _latent(gp), len(ratings), n_measured, n_children, cv_mae, noise_sd)


def learning_curve(ratings: list[dict], ingredient_ids: list[str], steps: int = 6) -> list[dict]:
    """Train on the first k ratings (in time order), score on all later ones.
    Shows whether each tasting round makes predictions more accurate."""
    n = len(ratings)
    if n < 16:
        return []
    ks = sorted({int(k) for k in np.linspace(6, n - 10, num=min(steps, n - 15))})
    out = []
    for k in ks:
        model = train(ratings[:k], ingredient_ids, cross_validate=False)
        future = ratings[k:]
        if model.gp is None or not future:
            continue
        X, y = _xy(future, ingredient_ids)
        pred = model.gp.predict(X)
        out.append({"trained_on": k, "tested_on": len(future), "mae": round(float(np.mean(np.abs(pred - y))), 3)})
    return out
