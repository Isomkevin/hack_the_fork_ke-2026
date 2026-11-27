import numpy as np
import pytest
from fastapi.testclient import TestClient

from mseto import ratings
from mseto.api import app
from mseto.data import load_ingredients
from mseto.impact import Programme, impact
from mseto.nutrition import Settings, evaluate
from mseto.optimise import Targets, distance, optimise
from mseto.taste import PRIOR_MEAN, PRIOR_STD, train
from mseto.trials import MIN_GAP, pick_next


@pytest.fixture(autouse=True)
def isolated_logs(tmp_path, monkeypatch):
    monkeypatch.setenv("MSETO_RATINGS_PATH", str(tmp_path / "ratings.csv"))
    monkeypatch.setenv("MSETO_SESSIONS_PATH", str(tmp_path / "sessions.json"))


def vec(shares):
    return np.array([shares.get(i, 0.0) for i in load_ingredients().ids])


def test_values_match_kenya_food_composition_tables():
    t = load_ingredients().table
    assert t.loc["beans", "kenfct_code"] == "03004" and t.loc["beans", "protein_g"] == 20.5
    assert t.loc["cowpea", "protein_g"] == 25.3 and t.loc["maize", "phytate_mg"] == 615
    assert t.loc["beans", "composition_label"].startswith("SOURCED-KenFCT2018")


def test_single_ingredient_protein_and_cost():
    ing = load_ingredients()
    r = evaluate(vec({"maize": 1.0}), ing, Settings(100, "flour", 20, 0))
    assert r.protein_g_per_portion == pytest.approx(ing.table.loc["maize", "protein_g"])
    assert r.cost_kes_per_portion == pytest.approx((ing.table.loc["maize", "price_kes_per_kg"] + 20) / 10)


def test_complementation_beats_cereal_alone():
    ing = load_ingredients()
    mix = evaluate(vec({"beans": 0.5, "maize": 0.5}), ing)
    maize = evaluate(vec({"maize": 1.0}), ing)
    # maize is lysine/tryptophan-limited (KenFCT lists maize Trp as trace; literature value used)
    assert mix.pdcaas > maize.pdcaas and maize.limiting_amino_acid in {"Lysine", "Tryptophan"}


def test_whole_format_cooking_time_and_fuel():
    ing = load_ingredients()
    r = evaluate(vec({"beans": 0.5, "maize": 0.5}), ing, Settings(100, "whole", 0, 150))
    assert r.cook_min == 120 and r.soak_h == 12
    assert r.fuel_kes_per_portion == pytest.approx(120 / 60 * 150 / 100)


def test_phytate_ratios_and_missing_data():
    ing = load_ingredients()
    r = evaluate(vec({"beans": 1.0}), ing)
    expected = (623 / 660.04) / (6.4 / 55.85)
    assert r.phytate_iron_ratio == pytest.approx(expected, abs=0.01)
    assert r.iron_absorption_flag == "inhibited"
    m = evaluate(vec({"beans": 0.5, "millet": 0.5}), ing)
    assert not m.phytate_complete and "lower bound" in m.iron_absorption_flag


def test_taste_model_without_ratings_is_honest():
    model = train([], load_ingredients().ids)
    mean, std = model.predict([{"beans": 1.0}])
    assert mean[0] == PRIOR_MEAN and std[0] == PRIOR_STD


def test_model_uncertainty_excludes_taster_noise():
    ids = load_ingredients().ids
    rows = []
    for i in range(30):
        shares = {"beans": 0.5, "maize": 0.5}
        rows.append({"shares": shares, "age_group": "adult", "source": "synthetic", "liking": 3 + (i % 3 - 1) * 0.8, "round_id": "r1"})
    model = train(rows, ids)
    _, std = model.predict([{"beans": 0.5, "maize": 0.5}], "adult")
    assert std[0] < model.taster_noise_sd  # many ratings of the same blend: little model uncertainty left


def test_optimiser_respects_targets_and_locks():
    ing = load_ingredients()
    t = Targets(min_protein_g_per_portion=15, min_pdcaas=0.7, max_cost_kes_per_portion=25,
                ingredient_settings={"beans": {"min": 0.4}, "soybean": {"include": False}})
    res = optimise(ing, t, train([], ing.ids), pop_size=40, generations=40)
    assert res["feasible"]
    for b in res["blends"]:
        assert b["protein_g_per_portion"] >= 15 and b["pdcaas"] >= 0.7 and b["cost_kes_per_portion"] <= 25
        assert b["shares"].get("beans", 0) >= 0.39 and "soybean" not in b["shares"]
        assert sum(b["shares"].values()) == pytest.approx(1.0, abs=1e-6)


def test_price_override_changes_cost():
    ing = load_ingredients()
    a = evaluate(vec({"beans": 1.0}), ing)
    b = evaluate(vec({"beans": 1.0}), ing.with_overrides({"beans": {"price": 300}}))
    assert b.cost_kes_per_portion > a.cost_kes_per_portion


def test_next_trials_are_distinct():
    ing = load_ingredients()
    res = optimise(ing, Targets(min_pdcaas=0.7), train([], ing.ids), pop_size=40, generations=40)
    picks = pick_next(res["blends"], None, tasted=[{"beans": 0.5, "maize": 0.5}])
    for i, a in enumerate(picks):
        for b in picks[i + 1:]:
            assert distance(a["shares"], b["shares"]) >= MIN_GAP


def test_impact_numbers():
    ing = load_ingredients()
    blend = evaluate(vec({"beans": 0.5, "maize": 0.5}), ing).to_dict()
    out = impact(blend, Programme(learners=100, days_per_term=10, terms_per_year=1, age_band="4-8"))
    assert out["programme_year"]["meals"] == 1000
    assert out["per_child"]["protein_pct_of_daily_need"] == pytest.approx(100 * blend["protein_g_per_portion"] / 19, abs=0.1)
    assert out["programme_year"]["same_protein_from_beef_kgco2e"] > out["programme_year"]["blend_kgco2e"]


def test_child_rating_requires_consent():
    with pytest.raises(ValueError):
        ratings.append("b", {"beans": 1.0}, "p", 3, 3, 3, "measured", age_group="child", consent=False)


def test_api_full_flow():
    c = TestClient(app)
    res = c.post("/api/optimise", json={"min_pdcaas": 0.7}).json()
    assert res["feasible"] and res["baseline"]["pdcaas"] > 0 and len(res["next_trials"]) == 3
    s = c.post("/api/sessions", json={"blends": res["next_trials"], "panel": "test panel", "audience": "adult", "n_tasters": 6}).json()
    sid, codes = s["session"]["id"], [x["code"] for x in s["session"]["samples"]]
    pub = c.get(f"/api/sessions/{sid}").json()
    assert "samples" not in pub and sorted(pub["codes"]) == sorted(codes)  # blind: no recipes exposed
    assert len({tuple(o) for o in pub["orders"]}) == 6  # 3 samples -> all 6 serving orders used
    card = c.get(f"/api/sessions/{sid}/card").json()
    assert card["cards"][0]["steps_sw"] and card["cards"][0]["shopping"]
    body = {"session_id": sid, "sample_code": codes[0], "panel": "test panel", "taste": 4, "texture": 3, "again": 5, "client_id": "x1"}
    saved = c.post("/api/ratings", json=body).json()
    assert saved["summary"]["measured"] == 1
    assert c.post("/api/ratings", json=body).json().get("duplicate")  # offline re-send is ignored
    assert c.post("/api/ratings", json={**body, "sample_code": "000", "client_id": "x2"}).status_code == 404
    spec = c.post("/api/spec", json={"shares": res["next_trials"][0]["shares"]}).json()
    assert spec["recipe"] and spec["explanation"] and spec["minerals"]["thresholds"]
    imp = c.post("/api/impact", json={"shares": res["next_trials"][0]["shares"]}).json()
    assert imp["impact"]["vs_baseline"]["baseline_name"].startswith("Githeri")
    src = c.get("/api/sources").json()
    assert "kenfct" in src["sources"] and len(src["ingredients"]) == 9
