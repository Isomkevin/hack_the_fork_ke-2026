"""Blind tasting sessions and cooking cards for Taste Partners.

Each blend gets a random 3-digit code, so tasters (and the person serving) never see
recipe names. Each taster gets a serving order taken from a balanced rotation of all
orders, so no blend always comes first: standard sensory-science practice that removes
order bias. Cooking cards are generated in English and Swahili.
"""

from __future__ import annotations

import itertools
import json
import os
import random
import secrets
import threading
from datetime import datetime, timezone
from pathlib import Path

from .data import DATA_DIR, load_ingredients, load_references

SESSIONS_PATH = DATA_DIR / "sessions.json"
_lock = threading.Lock()

NAME_SW = {
    "beans": "maharagwe", "cowpea": "kunde", "pigeonpea": "mbaazi", "groundnut": "njugu karanga",
    "soybean": "soya", "maize": "mahindi", "sorghum": "mtama", "millet": "wimbi", "amaranth": "mbegu za mchicha",
}
ALLERGEN_SW = {"groundnut": "njugu karanga", "soy": "soya"}
WASTE = 1.2  # buy 20% extra


def sessions_path() -> Path:
    return Path(os.getenv("MSETO_SESSIONS_PATH", SESSIONS_PATH))


def _load_all() -> dict:
    p = sessions_path()
    if not p.exists():
        return {}
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def _save_all(data: dict) -> None:
    p = sessions_path()
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)


def _orders(k: int, n_tasters: int, rng: random.Random) -> list[list[int]]:
    perms = list(itertools.permutations(range(k)))
    rng.shuffle(perms)
    return [list(perms[i % len(perms)]) for i in range(n_tasters)]


def create(blends: list[dict], panel: str, audience: str, n_tasters: int, tasting_portion_g: float, product_format: str) -> dict:
    if not 1 <= len(blends) <= 4:
        raise ValueError("A tasting session takes 1 to 4 blends")
    if audience not in {"child", "adult"}:
        raise ValueError("audience must be child or adult")
    rng = random.Random(secrets.randbits(32))
    codes = rng.sample(range(100, 1000), len(blends))
    sid = "S" + datetime.now(timezone.utc).strftime("%m%d") + "".join(rng.choice("ABCDEFGHJKMNPQRSTUVWXYZ23456789") for _ in range(3))
    session = {
        "id": sid,
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "panel": panel,
        "audience": audience,
        "n_tasters": n_tasters,
        "tasting_portion_g": tasting_portion_g,
        "product_format": product_format,
        "samples": [
            {"code": str(c), "blend_id": b["blend_id"], "name": b.get("name", b["blend_id"]), "shares": b["shares"],
             "role": b.get("role", ""), "allergens": b.get("allergens", []), "soak_h": b.get("soak_h", 0), "cook_min": b.get("cook_min", 0)}
            for c, b in zip(codes, blends)
        ],
        "orders": _orders(len(blends), n_tasters, rng),
    }
    with _lock:
        data = _load_all()
        data[sid] = session
        _save_all(data)
    return session


def get(sid: str) -> dict | None:
    return _load_all().get(sid)


def public_view(session: dict) -> dict:
    """What the rating form may see: codes and serving orders, never recipes."""
    return {
        "id": session["id"],
        "panel": session["panel"],
        "audience": session["audience"],
        "n_tasters": session["n_tasters"],
        "codes": [s["code"] for s in session["samples"]],
        "orders": [[session["samples"][i]["code"] for i in order] for order in session["orders"]],
        "allergens": sorted({a for s in session["samples"] for a in s["allergens"]}),
    }


def resolve(sid: str, code: str) -> dict | None:
    s = get(sid)
    if not s:
        return None
    return next((x for x in s["samples"] if x["code"] == str(code)), None)


def cooking_card(session: dict) -> dict:
    """Shopping list and steps for each coded sample, in English and Swahili."""
    ing = load_ingredients().table
    fmt = session["product_format"]
    fmt_ref = load_references()["formats"][fmt]
    total_g = session["n_tasters"] * session["tasting_portion_g"] * WASTE
    cards = []
    for s in session["samples"]:
        items = sorted(s["shares"].items(), key=lambda kv: -kv[1])
        shopping = [
            {"ingredient": ing.loc[i, "name"], "ingredient_sw": NAME_SW.get(i, i), "grams": round(v * total_g)}
            for i, v in items
        ]
        en, sw = [], []
        soakers = [i for i, _ in items if ing.loc[i, "soak_h"] > 0]
        if fmt == "flour":
            if "groundnut" in s["shares"]:
                en.append("Lightly roast the groundnuts.")
                sw.append("Kaanga njugu karanga kidogo.")
            en.append("Clean and dry all ingredients, then mill them together into fine flour (a posho mill is fine).")
            sw.append("Safisha na kausha viambato vyote, kisha visage pamoja kuwa unga laini (posho mill inafaa).")
            en.append(f"Porridge: mix about 100 g of flour with a little cold water, add to 1 litre of boiling water, stir and cook for {fmt_ref['cook_min']} minutes.")
            sw.append(f"Uji: changanya takriban gramu 100 za unga na maji baridi kidogo, ongeza kwenye lita 1 ya maji yanayochemka, koroga na upike kwa dakika {fmt_ref['cook_min']}.")
        else:
            if soakers:
                h = int(max(ing.loc[i, "soak_h"] for i in soakers))
                en.append(f"Soak {', '.join(ing.loc[i, 'name'] for i in soakers)} in water for {h} hours (overnight). Drain.")
                sw.append(f"Loweka {', '.join(NAME_SW[i] for i in soakers)} kwenye maji kwa saa {h} (usiku mzima). Chuja maji.")
            by_time = sorted(items, key=lambda kv: -ing.loc[kv[0], "cook_min_whole"])
            longest = int(ing.loc[by_time[0][0], "cook_min_whole"])
            en.append(f"Boil {ing.loc[by_time[0][0], 'name']} first; total cooking time about {longest} minutes.")
            sw.append(f"Chemsha {NAME_SW[by_time[0][0]]} kwanza; muda wote wa kupika ni takriban dakika {longest}.")
            for i, _ in by_time[1:]:
                m = int(ing.loc[i, "cook_min_whole"])
                en.append(f"Add {ing.loc[i, 'name']} when about {m} minutes of cooking remain.")
                sw.append(f"Ongeza {NAME_SW[i]} zikibaki takriban dakika {m} za kupika.")
            en.append("Season the same way for every sample (onion, tomato, a little salt and oil). No meat, milk or eggs.")
            sw.append("Weka viungo vilevile kwa kila sampuli (kitunguu, nyanya, chumvi na mafuta kidogo). Bila nyama, maziwa wala mayai.")
        en.append(f"Serve each taster about {int(session['tasting_portion_g'])} g (dry weight) in a cup marked only with the code {s['code']}.")
        sw.append(f"Mpe kila anayeonja takriban gramu {int(session['tasting_portion_g'])} (uzito mkavu) kwenye kikombe chenye namba {s['code']} pekee.")
        warn_en = f"Contains {', '.join(s['allergens'])}: ask every taster about allergies first." if s["allergens"] else ""
        warn_sw = f"Ina {', '.join(ALLERGEN_SW.get(a, a) for a in s['allergens'])}: uliza kila anayeonja kuhusu mzio kwanza." if s["allergens"] else ""
        cards.append({"code": s["code"], "name": s["name"], "shopping": shopping, "steps_en": en, "steps_sw": sw, "allergy_en": warn_en, "allergy_sw": warn_sw})
    return {
        "session": public_view(session),
        "format": fmt_ref["name"],
        "format_sw": fmt_ref["name_sw"],
        "total_dry_g_per_sample": round(total_g),
        "cards": cards,
        "rules_en": [
            "Keep the code sheet away from tasters. Never say which recipe is which.",
            "Serve samples in each taster's own order (shown on the rating form). Water between samples.",
            "Children taste only with written consent from the school and parents.",
        ],
        "rules_sw": [
            "Weka karatasi ya namba mbali na wanaoonja. Usiseme mchanganyiko upi ni upi.",
            "Pakua sampuli kwa mpangilio wa kila mtu (unaonekana kwenye fomu). Maji kati ya sampuli.",
            "Watoto wanaonja tu kwa idhini ya maandishi kutoka shule na wazazi.",
        ],
        "label": "Cooking steps and times: ASSUMED typical practice; adjust to the partner's kitchen.",
    }
