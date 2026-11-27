"""Taste model: predicts overall liking (1–5) for a blend, with honest uncertainty.

Gaussian process regression on blend composition. With no ratings it returns
the scale midpoint and a wide error bar, so it never claims knowledge it lacks.
"""

from __future__ import annotations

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


@dataclass
class TasteModel:
    ingredient_ids: list[str]
    gp: GaussianProcessRegressor | None
    n_ratings: int
    n_measured: int
    cv_mae: float | None

    def features(self, shares_list: list[dict[str, float]]) -> np.ndarray:
        return np.array([[s.get(i, 0.0) for i in self.ingredient_ids] for s in shares_list])

    def predict(self, shares_list: list[dict[str, float]]) -> tuple[np.ndarray, np.ndarray]:
        n = len(shares_list)
        if self.gp is None:
            return np.full(n, PRIOR_MEAN), np.full(n, PRIOR_STD)
        X = self.features(shares_list)
        mean, std = self.gp.predict(X, return_std=True)
        return np.clip(mean, 1.0, 5.0), std

    def predict_matrix(self, X_full: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Predict from a matrix whose columns follow `ingredient_ids`."""
        if self.gp is None:
            return np.full(len(X_full), PRIOR_MEAN), np.full(len(X_full), PRIOR_STD)
        mean, std = self.gp.predict(X_full, return_std=True)
        return np.clip(mean, 1.0, 5.0), std

    def info(self) -> dict:
        return {
            "trained": self.gp is not None,
            "n_ratings": self.n_ratings,
            "n_measured": self.n_measured,
            "cv_mae": None if self.cv_mae is None else round(self.cv_mae, 3),
            "method": "Gaussian process regression (RBF + noise kernel) on blend shares",
            "note": (
                "Prior only: no ratings yet, predictions are the scale midpoint ± 1."
                if self.gp is None
                else "Error is the mean absolute error from 5-fold cross-validation on the ratings."
            ),
        }


def _make_gp() -> GaussianProcessRegressor:
    kernel = ConstantKernel(1.0, (1e-2, 1e2)) * RBF(length_scale=0.3, length_scale_bounds=(0.1, 5.0)) + WhiteKernel(
        noise_level=0.3, noise_level_bounds=(1e-3, 2.0)
    )
    return GaussianProcessRegressor(kernel=kernel, normalize_y=True, n_restarts_optimizer=2, random_state=0)


def train(ratings: list[dict], ingredient_ids: list[str]) -> TasteModel:
    n_measured = sum(1 for r in ratings if r["source"] == "measured")
    if len(ratings) < MIN_RATINGS:
        return TasteModel(ingredient_ids, None, len(ratings), n_measured, None)

    X = np.array([[r["shares"].get(i, 0.0) for i in ingredient_ids] for r in ratings])
    y = np.array([r["liking"] for r in ratings])

    cv_mae = None
    if len(ratings) >= 10:
        errors = []
        for train_idx, test_idx in KFold(n_splits=5, shuffle=True, random_state=0).split(X):
            gp = _make_gp().fit(X[train_idx], y[train_idx])
            errors.extend(np.abs(gp.predict(X[test_idx]) - y[test_idx]))
        cv_mae = float(np.mean(errors))

    gp = _make_gp().fit(X, y)
    return TasteModel(ingredient_ids, gp, len(ratings), n_measured, cv_mae)
