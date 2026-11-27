"""FastAPI app: the engine's HTTP interface plus the static web app."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__
from . import ratings as ratings_log
from .data import load_ingredients, load_reference_pattern
from .explain import spec_sheet
from .nutrition import evaluate
from .optimise import Targets, blend_id, explore_pool, optimise
from .taste import train
from .trials import pick_next

WEB_DIR = Path(__file__).resolve().parent.parent / "web"

app = FastAPI(title="Mseto Lab", version=__version__)


class TargetsIn(BaseModel):
    min_protein_g_per_portion: float = Field(15.0, ge=0, le=60)
    min_pdcaas: float = Field(0.85, ge=0, le=1)
    max_cost_kes_per_portion: float = Field(25.0, gt=0, le=500)
    portion_g: float = Field(100.0, gt=10, le=500)
    processing_kes_per_kg: float = Field(20.0, ge=0, le=500)
    exclude_allergens: list[str] = []
    exclude_ingredients: list[str] = []
    min_legume_share: float = Field(0.3, ge=0, le=1)


class RatingIn(BaseModel):
    blend_id: str
    shares: dict[str, float]
    panel: str = Field(..., min_length=1, max_length=80)
    taste: int = Field(..., ge=1, le=5)
    texture: int = Field(..., ge=1, le=5)
    again: int = Field(..., ge=1, le=5)
    source: str = "measured"


class BlendIn(BaseModel):
    shares: dict[str, float]
    targets: TargetsIn = TargetsIn()


def _model():
    rows = ratings_log.load()
    return train(rows, load_ingredients().ids), rows


@app.get("/api/health")
def health():
    return {"ok": True, "version": __version__}


@app.get("/api/ingredients")
def ingredients():
    table = load_ingredients().table.reset_index()
    return {"ingredients": table.to_dict(orient="records"), "reference_pattern": load_reference_pattern()}


BASELINE = {"name": "Githeri-style 50/50 beans and maize (comparison)", "shares": {"beans": 0.5, "maize": 0.5}}


def _baseline(t: TargetsIn) -> dict:
    ing = load_ingredients()
    weights = [BASELINE["shares"].get(i, 0.0) for i in ing.ids]
    r = evaluate(weights, ing, t.portion_g, t.processing_kes_per_kg).to_dict()
    r["name"] = BASELINE["name"]
    return r


@app.post("/api/optimise")
def run_optimise(t: TargetsIn):
    model, rows = _model()
    ing = load_ingredients()
    targets = Targets(**t.model_dump())
    result = optimise(ing, targets, model)
    best = max((r["liking"] for r in rows), default=None)
    pool = explore_pool(ing, targets, model) if result["feasible"] else []
    result["next_trials"] = pick_next(result["blends"], best, pool) if result["feasible"] else []
    if not result["feasible"]:
        relaxed = Targets(**{**t.model_dump(), "min_pdcaas": 0.0})
        reachable = explore_pool(ing, relaxed, model, n=4000)
        if reachable:
            best_q = max(b["pdcaas"] for b in reachable)
            result["message"] += f" With these ingredients, protein, cost and legume limits, the highest PDCAAS reachable is about {best_q:.2f}."
        else:
            result["message"] += " Even ignoring PDCAAS, no recipe meets the protein and cost targets together."
    result["baseline"] = _baseline(t)
    result["taste_model"] = model.info()
    result["ratings"] = ratings_log.summary(rows)
    return result


@app.post("/api/evaluate")
def run_evaluate(b: BlendIn):
    ing = load_ingredients()
    unknown = set(b.shares) - set(ing.ids)
    if unknown:
        raise HTTPException(400, f"Unknown ingredients: {sorted(unknown)}")
    weights = [b.shares.get(i, 0.0) for i in ing.ids]
    r = evaluate(weights, ing, b.targets.portion_g, b.targets.processing_kes_per_kg).to_dict()
    model, _ = _model()
    mean, std = model.predict([r["shares"]])
    r["liking_mean"], r["liking_std"] = round(float(mean[0]), 2), round(float(std[0]), 2)
    return r


@app.post("/api/spec")
def run_spec(b: BlendIn):
    blend = run_evaluate(b)
    blend["blend_id"] = blend_id(blend["shares"])
    return spec_sheet(blend, b.targets.model_dump())


@app.get("/api/ratings")
def get_ratings():
    rows = ratings_log.load()
    for r in rows:
        r.pop("shares_json", None)
    model, _ = _model()
    return {"ratings": rows, "summary": ratings_log.summary(rows), "taste_model": model.info()}


@app.post("/api/ratings")
def post_rating(r: RatingIn):
    try:
        row = ratings_log.append(r.blend_id, r.shares, r.panel, r.taste, r.texture, r.again, r.source)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    model, rows = _model()
    return {"saved": row, "summary": ratings_log.summary(rows), "taste_model": model.info()}


@app.get("/")
def index():
    return FileResponse(WEB_DIR / "index.html")


@app.get("/rate")
def rate():
    return FileResponse(WEB_DIR / "rate.html")


app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")
