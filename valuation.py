"""
Cenová mapa (medián Kč/m² podle města a okresu) a výpočet potenciálního zisku.

Odhad prodejní ceny (ARV) = medián Kč/m² inzerátů ve městě, které NEJSOU
označené jako "k rekonstrukci" (cenová mapa je z nabídkových cen, ne z
reálných prodejů - proto ještě 5% sleva a transakční náklady).
"""
from datetime import date
from statistics import median

from config import STALE_DAYS

from config import (RENOVATION_COST_PER_M2, SALE_PRICE_DISCOUNT, TRANSACTION_COST_PCT,
                    MIN_SAMPLES_TOWN, MIN_SAMPLES_DISTRICT)


def build_price_map(db: dict) -> dict:
    """{'town': {(město): {...}}, 'district': {(okres): {...}}} z aktivních inzerátů."""
    towns, districts = {}, {}
    for r in db.values():
        if not r.get("active") or not r.get("price_per_m2"):
            continue
        if r.get("renovation_flag") or r.get("condition") == "k rekonstrukci":
            continue  # do ceny "po rekonstrukci" nepočítáme byty k rekonstrukci
        towns.setdefault((r.get("district"), r.get("town")), []).append(r["price_per_m2"])
        districts.setdefault(r.get("district"), []).append(r["price_per_m2"])

    def stat(vals):
        return {"median": round(median(vals)), "n": len(vals),
                "min": min(vals), "max": max(vals)}

    return {
        "town": {k: stat(v) for k, v in towns.items()},
        "district": {k: stat(v) for k, v in districts.items()},
    }


def reference_price(pm: dict, district: str, town: str):
    """Vrátí (Kč/m², úroveň, jistota). Město s dost vzorky > okres > nízká jistota."""
    t = pm["town"].get((district, town))
    if t and t["n"] >= MIN_SAMPLES_TOWN:
        return t["median"], "město", "vysoká" if t["n"] >= 10 else "střední"
    d = pm["district"].get(district)
    if d and d["n"] >= MIN_SAMPLES_DISTRICT:
        return d["median"], "okres", "střední" if d["n"] >= 20 else "nízká"
    if d:
        return d["median"], "okres", "nízká"
    return None, None, None


def compute_profit(price: int, area: float, arv_ppm: float,
                   reno_per_m2: float = None) -> dict:
    reno_per_m2 = RENOVATION_COST_PER_M2 if reno_per_m2 is None else reno_per_m2
    sale = arv_ppm * area * (1 - SALE_PRICE_DISCOUNT)
    reno = reno_per_m2 * area
    tx = sale * TRANSACTION_COST_PCT
    profit = sale - price - reno - tx
    return {"sale_price": round(sale), "reno_cost": round(reno),
            "tx_cost": round(tx), "profit": round(profit)}


def evaluate(db: dict, pm: dict) -> None:
    """Doplní do každého aktivního záznamu odhad prodeje a zisk (in-place)."""
    for r in db.values():
        r.pop("profit", None)
        if not r.get("active") or not r.get("price_czk") or not r.get("area_m2"):
            continue
        ref, level, conf = reference_price(pm, r.get("district"), r.get("town") or r.get("location"))
        if not ref:
            continue
        calc = compute_profit(r["price_czk"], r["area_m2"], ref)
        r.update(calc)
        r["arv_ppm"], r["arv_level"], r["confidence"] = ref, level, conf


def days_listed(r: dict):
    day = r.get("published") or r.get("first_seen")
    try:
        return (date.today() - date.fromisoformat(day)).days
    except (TypeError, ValueError):
        return None


def assess(r: dict) -> None:
    """Vygeneruje r['pros'] / r['cons'] z dat (cena vs. okolí, vývoj ceny,
    stáří inzerátu, jistota odhadu) + z textových poznámek z detailu."""
    pros, cons = [], []
    ref, ppm = r.get("arv_ppm"), r.get("price_per_m2")
    if ref and ppm:
        diff = (ref - ppm) / ref
        if diff >= 0.25:
            pros.append(f"cena/m² o {round(diff*100)} % pod referencí")
        elif diff >= 0.10:
            pros.append(f"cena/m² o {round(diff*100)} % pod referencí")
        if diff >= 0.45:
            cons.append("extrémně nízká cena - ověř důvod (stav, právní vady)")
    pr = r.get("prices") or []
    if len(pr) > 1 and pr[-1][1] < pr[0][1]:
        pros.append(f"cena snížena o {round((1 - pr[-1][1]/pr[0][1])*100)} %")
    elif len(pr) > 1 and pr[-1][1] > pr[0][1]:
        cons.append("cena byla zvýšena")
    dl = days_listed(r)
    if dl is not None and dl > STALE_DAYS:
        cons.append(f"v nabídce {dl} dní")
    elif dl is not None and dl <= 7:
        pros.append("čerstvý inzerát")
    if r.get("confidence") == "nízká":
        cons.append("odhad prodeje s nízkou jistotou (málo srovnatelných)")
    if r.get("arv_level") == "okres":
        cons.append("reference z okresu, ne z města")
    if r.get("condition") == "k rekonstrukci":
        pros.append("inzerát zmiňuje rekonstrukci/původní stav")
    if r.get("condition") in (None, "neuvedeno"):
        cons.append("stav neověřen")
    if (r.get("area_m2") or 0) > 90:
        cons.append("velká plocha - dražší rekonstrukce")
    for p in r.get("notes_pro", []):
        pros.append(p)
    for c in r.get("notes_con", []):
        cons.append(c)
    r["pros"], r["cons"] = list(dict.fromkeys(pros)), list(dict.fromkeys(cons))
