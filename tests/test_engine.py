import numpy as np
import pytest
from fastapi.testclient import TestClient

from mseto.api import app
from mseto.data import load_ingredients
from mseto.nutrition import evaluate
from mseto.optimise import Targets, distance, optimise
from mseto.taste import PRIOR_MEAN, PRIOR_STD, train
from mseto.trials import MIN_GAP, pick_next


def shares_vec(shares):
    return np.array([shares.get(i, 0.0) for i in load_ingredients().ids])


def test_single_ingredient_protein_matches_table():
    ing = load_ingredients()
    r = evaluate(shares_vec({"beans": 1.0}), ing, portion_g=100)
    assert r.protein_g_per_portion == pytest.approx(ing.table.loc["beans", "protein_g"])


def test_pdcaas_is_bounded_and_uses_limiting_amino_acid():
    ing = load_ingredients()
    maize = evaluate(shares_vec({"maize": 1.0}), ing)
    assert maize.limiting_amino_acid == "Lysine"  # cereals are lysine-limited
    assert 0 < maize.pdcaas < 1


def test_complementation_beats_either_part():
    """Beans (low in methionine) + maize (low in lysine) score higher together than maize alone."""
    ing = load_ingredients()
    mix = evaluate(shares_vec({"beans": 0.5, "maize": 0.5}), ing)
    maize = evaluate(shares_vec({"maize": 1.0}), ing)
    assert mix.pdcaas > maize.pdcaas


def test_cost_includes_processing():
    ing = load_ingredients()
    r = evaluate(shares_vec({"maize": 1.0}), ing, portion_g=100, processing_kes_per_kg=20)
    assert r.cost_kes_per_kg == pytest.approx(ing.table.loc["maize", "price_kes_per_kg"] + 20)
    assert r.cost_kes_per_portion == pytest.approx(r.cost_kes_per_kg / 10)


def test_taste_model_without_ratings_is_honest():
    model = train([], load_ingredients().ids)
    mean, std = model.predict([{"beans": 1.0}])
    assert mean[0] == PRIOR_MEAN and std[0] == PRIOR_STD


def test_optimiser_respects_targets():
    ing = load_ingredients()
    t = Targets(min_protein_g_per_portion=15, min_pdcaas=0.8, max_cost_kes_per_portion=25)
    res = optimise(ing, t, train([], ing.ids), pop_size=40, generations=40)
    assert res["feasible"]
    for b in res["blends"]:
        assert b["protein_g_per_portion"] >= 15
        assert b["pdcaas"] >= 0.8
        assert b["cost_kes_per_portion"] <= 25
        assert sum(b["shares"].values()) == pytest.approx(1.0, abs=1e-6)


def test_allergen_exclusion():
    ing = load_ingredients()
    t = Targets(min_pdcaas=0.7, exclude_allergens=["groundnut", "soy"])
    res = optimise(ing, t, train([], ing.ids), pop_size=40, generations=40)
    for b in res["blends"]:
        assert "groundnut" not in b["shares"] and "soybean" not in b["shares"]


def test_next_trials_are_distinct():
    ing = load_ingredients()
    res = optimise(ing, Targets(min_pdcaas=0.8), train([], ing.ids), pop_size=40, generations=40)
    picks = pick_next(res["blends"], None)
    for i, a in enumerate(picks):
        for b in picks[i + 1 :]:
            assert distance(a["shares"], b["shares"]) >= MIN_GAP


def test_api_flow(tmp_path, monkeypatch):
    monkeypatch.setenv("MSETO_RATINGS_PATH", str(tmp_path / "ratings.csv"))
    c = TestClient(app)
    assert c.get("/api/health").json()["ok"]
    res = c.post("/api/optimise", json={"min_pdcaas": 0.8}).json()
    assert res["feasible"] and res["baseline"]["pdcaas"] > 0
    b = res["next_trials"][0]
    saved = c.post("/api/ratings", json={"blend_id": b["blend_id"], "shares": b["shares"], "panel": "test", "taste": 4, "texture": 3, "again": 5}).json()
    assert saved["summary"]["measured"] == 1
    assert c.post("/api/ratings", json={"blend_id": "x", "shares": {}, "panel": "t", "taste": 9, "texture": 3, "again": 3}).status_code == 422
    spec = c.post("/api/spec", json={"shares": b["shares"]}).json()
    assert spec["recipe"] and spec["explanation"]
