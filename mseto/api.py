"""FastAPI app: the engine's HTTP interface plus the static web app."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__
from . import ratings as ratings_log
from . import sessions
from .data import load_ingredients, load_reference_pattern, load_references
from .explain import spec_sheet
from .impact import Programme, impact
from .nutrition import Settings, evaluate
from .optimise import Targets, annotate, blend_id, explore_pool, optimise
from .taste import learning_curve, train
from .trials import pick_next

WEB_DIR = Path(__file__).resolve().parent.parent / "web"

app = FastAPI(title="Mseto Lab", version=__version__)


class IngredientSetting(BaseModel):
    include: bool | None = None
    min: float | None = Field(None, ge=0, le=1)
    max: float | None = Field(None, ge=0, le=1)
    price: float | None = Field(None, gt=0, le=5000)
    price_date: str | None = None


class TargetsIn(BaseModel):
    min_protein_g_per_portion: float = Field(15.0, ge=0, le=60)
    min_pdcaas: float = Field(0.75, ge=0, le=1)
    max_cost_kes_per_portion: float = Field(25.0, gt=0, le=500)
    portion_g: float = Field(100.0, gt=10, le=500)
    product_format: str = Field("flour", pattern="^(flour|whole)$")
    processing_kes_per_kg: float | None = Field(None, ge=0, le=500)
    fuel_kes_per_hour_per_100: float | None = Field(None, ge=0, le=5000)
    exclude_allergens: list[str] = []
    exclude_ingredients: list[str] = []
    min_legume_share: float = Field(0.3, ge=0, le=1)
    audience: str = Field("child", pattern="^(child|adult)$")
    ingredient_settings: dict[str, IngredientSetting] = {}

    def to_targets(self) -> Targets:
        d = self.model_dump()
        d["ingredient_settings"] = {k: v for k, v in d["ingredient_settings"].items() if v}
        return Targets(**d)


class RatingIn(BaseModel):
    blend_id: str = ""
    shares: dict[str, float] = {}
    session_id: str = ""
    sample_code: str = ""
    panel: str = Field(..., min_length=1, max_length=80)
    age_group: str = Field("adult", pattern="^(child|adult)$")
    consent: bool = False
    taste: int = Field(..., ge=1, le=5)
    texture: int = Field(..., ge=1, le=5)
    again: int = Field(..., ge=1, le=5)
    source: str = "measured"
    client_id: str = ""  # offline queue de-duplication


class BlendIn(BaseModel):
    shares: dict[str, float]
    targets: TargetsIn = TargetsIn()


class ProgrammeIn(BaseModel):
    learners: int = Field(1000, ge=1, le=10_000_000)
    days_per_term: int = Field(65, ge=1, le=120)
    terms_per_year: int = Field(3, ge=1, le=4)
    age_band: str = Field("4-8", pattern="^(1-3|4-8|9-13|adult)$")


class ImpactIn(BlendIn):
    programme: ProgrammeIn = ProgrammeIn()


class SessionIn(BaseModel):
    blends: list[dict]
    panel: str = Field(..., min_length=1, max_length=80)
    audience: str = Field("adult", pattern="^(child|adult)$")
    n_tasters: int = Field(10, ge=1, le=200)
    tasting_portion_g: float = Field(40, gt=5, le=200)
    product_format: str = Field("flour", pattern="^(flour|whole)$")


def _model():
    rows = ratings_log.load()
    return train(rows, load_ingredients().ids), rows


def _evaluate_shares(shares: dict[str, float], t: TargetsIn, model=None) -> dict:
    ing = load_ingredients().with_overrides({k: v.model_dump() for k, v in t.ingredient_settings.items()})
    unknown = set(shares) - set(ing.ids)
    if unknown:
        raise HTTPException(400, f"Unknown ingredients: {sorted(unknown)}")
    r = evaluate([shares.get(i, 0.0) for i in ing.ids], ing, t.to_targets().settings())
    model = model or _model()[0]
    return annotate([r], model, t.audience, ing)[0]


BASELINE_SHARES = {"beans": 0.5, "maize": 0.5}
BASELINE_NAME = "Githeri 50/50 beans + maize (bought raw, cooked whole)"


def _baseline(t: TargetsIn) -> dict:
    ing = load_ingredients()
    s = Settings(t.portion_g, "whole", 0.0, t.fuel_kes_per_hour_per_100)
    r = evaluate([BASELINE_SHARES.get(i, 0.0) for i in ing.ids], ing, s).to_dict()
    r["name"] = BASELINE_NAME
    r["blend_id"] = blend_id(r["shares"])
    return r


def _before_after(blends: list[dict], rows: list[dict], audience: str) -> dict:
    """Predictions from the model before the latest tasting round vs after it."""
    if not rows or not blends:
        return {"latest_round": None, "items": []}
    latest = rows[-1]["round_id"]
    ids = load_ingredients().ids
    before = train([r for r in rows if r["round_id"] != latest], ids, cross_validate=False)
    after = train(rows, ids, cross_validate=False)
    shares = [b["shares"] for b in blends]
    bm, bs = before.predict(shares, audience)
    am, as_ = after.predict(shares, audience)
    order_b = sorted(range(len(blends)), key=lambda i: -bm[i])
    order_a = sorted(range(len(blends)), key=lambda i: -am[i])
    items = [
        {
            "blend_id": b["blend_id"], "name": b.get("name", b["blend_id"]),
            "before_mean": round(float(bm[i]), 2), "before_std": round(float(bs[i]), 2), "before_rank": order_b.index(i) + 1,
            "after_mean": round(float(am[i]), 2), "after_std": round(float(as_[i]), 2), "after_rank": order_a.index(i) + 1,
        }
        for i, b in enumerate(blends)
    ]
    return {
        "latest_round": latest,
        "ratings_in_latest_round": sum(1 for r in rows if r["round_id"] == latest),
        "ratings_before": before.n_ratings,
        "items": items,
    }


@app.get("/api/health")
def health():
    return {"ok": True, "version": __version__}


@app.get("/api/ingredients")
def ingredients():
    table = load_ingredients().table.reset_index()
    table["phytate_mg"] = table["phytate_mg"].astype(object).where(table["phytate_mg"].notna(), None)
    refs = load_references()
    return {
        "ingredients": table.to_dict(orient="records"),
        "reference_pattern": load_reference_pattern(),
        "formats": refs["formats"],
        "fuel": refs["fuel"],
        "protein_rda": refs["protein_rda_g_per_day"],
    }


@app.get("/api/sources")
def sources():
    refs = load_references()
    table = load_ingredients().table.reset_index()
    cols = ["id", "name", "kenfct_code", "composition_label", "amino_label", "phytate_label", "digestibility_label", "price_kes_per_kg", "price_date", "price_label", "cooking_label"]
    return {
        "sources": refs["sources"],
        "ingredients": table[cols].to_dict(orient="records"),
        "reference_pattern": load_reference_pattern()["name"],
        "factors": {
            "protein_rda": refs["protein_rda_g_per_day"],
            "phytate_thresholds": refs["phytate_thresholds"],
            "ghg": refs["ghg_kgco2e_per_100g_protein"],
            "formats": refs["formats"],
            "fuel": refs["fuel"],
        },
    }


@app.post("/api/optimise")
def run_optimise(t: TargetsIn):
    model, rows = _model()
    ing = load_ingredients()
    targets = t.to_targets()
    result = optimise(ing, targets, model)
    best = max((r["liking"] for r in rows if r["age_group"] == t.audience), default=None)
    if result["feasible"]:
        pool = explore_pool(ing, targets, model)
        tasted = list({r["blend_id"]: r["shares"] for r in rows}.values())
        result["next_trials"] = pick_next(result["blends"], best, pool, tasted)
    else:
        result["next_trials"] = []
        relaxed = Targets(**{**targets.__dict__, "min_pdcaas": 0.0})
        reachable = explore_pool(ing, relaxed, model, n=4000)
        if reachable:
            result["message"] += f" With these ingredients, locks and cost limit, the highest PDCAAS reachable is about {max(b['pdcaas'] for b in reachable):.2f}."
        else:
            result["message"] += " Even ignoring PDCAAS, no recipe meets the protein and cost targets together."
    result["baseline"] = _baseline(t)
    result["taste_model"] = model.info()
    result["ratings"] = ratings_log.summary(rows)
    shown = result["next_trials"] + [b for b in result["blends"][:6] if b["blend_id"] not in {x["blend_id"] for x in result["next_trials"]}]
    result["learning"] = _before_after(shown, rows, t.audience)
    return result


@app.post("/api/evaluate")
def run_evaluate(b: BlendIn):
    return _evaluate_shares(b.shares, b.targets)


@app.post("/api/spec")
def run_spec(b: BlendIn):
    return spec_sheet(_evaluate_shares(b.shares, b.targets), b.targets.model_dump())


@app.post("/api/impact")
def run_impact(b: ImpactIn):
    blend = _evaluate_shares(b.shares, b.targets)
    return {"blend": blend, "impact": impact(blend, Programme(**b.programme.model_dump()), _baseline(b.targets))}


@app.get("/api/learning")
def get_learning():
    rows = ratings_log.load()
    return {"curve": learning_curve(rows, load_ingredients().ids), "summary": ratings_log.summary(rows)}


@app.get("/api/ratings")
def get_ratings():
    rows = ratings_log.load()
    for r in rows:
        r.pop("shares_json", None)
    model, _ = _model()
    return {"ratings": rows, "summary": ratings_log.summary(rows), "taste_model": model.info()}


_seen_clients: set[str] = set()


@app.post("/api/ratings")
def post_rating(r: RatingIn):
    if r.client_id and r.client_id in _seen_clients:
        return {"duplicate": True}
    blend, shares, round_id = r.blend_id, r.shares, ""
    if r.session_id:
        sample = sessions.resolve(r.session_id, r.sample_code)
        if not sample:
            raise HTTPException(404, "Unknown session or sample code")
        blend, shares, round_id = sample["blend_id"], sample["shares"], r.session_id
    if not shares:
        raise HTTPException(400, "Give a session and sample code, or a blend's shares")
    try:
        row = ratings_log.append(
            blend, shares, r.panel, r.taste, r.texture, r.again, r.source,
            age_group=r.age_group, consent=r.consent, round_id=round_id,
            session_id=r.session_id, sample_code=r.sample_code,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    if r.client_id:
        _seen_clients.add(r.client_id)
    model, rows = _model()
    return {"saved": {k: v for k, v in row.items() if k not in {"shares_json", "blend_id"}}, "summary": ratings_log.summary(rows), "taste_model": model.info()}


@app.post("/api/sessions")
def create_session(s: SessionIn):
    try:
        session = sessions.create(s.blends, s.panel, s.audience, s.n_tasters, s.tasting_portion_g, s.product_format)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"session": session, "card": sessions.cooking_card(session)}


@app.get("/api/sessions/{sid}")
def get_session(sid: str):
    s = sessions.get(sid.upper())
    if not s:
        raise HTTPException(404, "Unknown session code")
    return sessions.public_view(s)


@app.get("/api/sessions/{sid}/card")
def get_card(sid: str):
    s = sessions.get(sid.upper())
    if not s:
        raise HTTPException(404, "Unknown session code")
    return sessions.cooking_card(s)


@app.get("/")
def index():
    return FileResponse(WEB_DIR / "index.html")


@app.get("/rate")
def rate():
    return FileResponse(WEB_DIR / "rate.html")


@app.get("/tender")
def tender():
    return FileResponse(WEB_DIR / "tender.html")


@app.get("/card")
def card():
    return FileResponse(WEB_DIR / "card.html")


@app.get("/sw.js")
def service_worker():
    return FileResponse(WEB_DIR / "sw.js", media_type="application/javascript", headers={"Service-Worker-Allowed": "/"})


app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")
