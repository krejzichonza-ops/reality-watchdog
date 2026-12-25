"""
Databáze inzerátů (data/listings.json): první spatření, historie cen,
stav (aktivní/zmizelý), kešovaný stav z detailu a příznak odeslání e-mailu.
"""
import json
import os
from datetime import datetime, timezone, timedelta

from config import LISTINGS_DB_PATH, DB_KEEP_INACTIVE_DAYS


def today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def load() -> dict:
    if not os.path.exists(LISTINGS_DB_PATH):
        return {}
    try:
        with open(LISTINGS_DB_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def save(db: dict) -> None:
    os.makedirs(os.path.dirname(LISTINGS_DB_PATH), exist_ok=True)
    with open(LISTINGS_DB_PATH, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=1, sort_keys=True)


def upsert(db: dict, listings: list) -> int:
    """Zapíše nalezené inzeráty. Vrátí počet nově přidaných."""
    d, added = today(), 0
    for l in listings:
        rec = db.get(l["id"])
        price = l.get("price_czk")
        if rec is None:
            rec = {
                "id": l["id"], "first_seen": d, "prices": [[d, price]],
                "notified": False, "missed": 0, "condition": None,
            }
            db[l["id"]] = rec
            added += 1
        elif price and rec["prices"][-1][1] != price:
            rec["prices"].append([d, price])
        for k in ("source", "title", "disposition", "price_czk", "area_m2",
                  "price_per_m2", "town", "location", "district", "location_key", "url"):
            if l.get(k) is not None:
                rec[k] = l[k]
        if l.get("renovation_flag"):
            rec["renovation_flag"] = True
        rec["last_seen"] = d
        rec["active"] = True
        rec["missed"] = 0
    return added


def mark_missing(db: dict, seen_ids: set, swept_districts: list) -> None:
    """Po plném průzkumu: inzerát v prošlém okrese, který nebyl nalezen
    2x po sobě, je označen jako neaktivní (prodaný/stažený)."""
    for rec in db.values():
        if rec.get("source") != "sreality.cz" or not rec.get("active"):
            continue
        if rec.get("district") in swept_districts and rec["id"] not in seen_ids:
            rec["missed"] = rec.get("missed", 0) + 1
            if rec["missed"] >= 2:
                rec["active"] = False


def prune(db: dict) -> dict:
    cutoff = (datetime.now(timezone.utc) - timedelta(days=DB_KEEP_INACTIVE_DAYS)).date().isoformat()
    return {k: v for k, v in db.items() if v.get("active") or v.get("last_seen", "9999") >= cutoff}


def apply_overrides(db: dict) -> None:
    """Ruční data zveřejnění z data/overrides.json mají přednost."""
    from config import OVERRIDES_PATH
    try:
        with open(OVERRIDES_PATH, "r", encoding="utf-8") as f:
            ov = json.load(f)
    except (OSError, json.JSONDecodeError):
        return
    for lid, day in ov.items():
        rec = db.get(lid)
        if rec and isinstance(day, str) and len(day) == 10:
            rec["published"] = day
            rec["published_manual"] = True
