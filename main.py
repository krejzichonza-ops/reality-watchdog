"""
Flip radar - hlavní vstupní bod.

Každý běh: (1) stáhne inzeráty (sreality plošně po okresech + bezrealitky
a bazos), (2) uloží je do data/listings.json včetně historie cen,
(3) spočítá cenovou mapu a potenciální zisk, (4) pošle e-mail jen u zisku
nad config.MIN_PROFIT_CZK, (5) vygeneruje web docs/index.html.
Jednou denně (FULL_SWEEP_UTC_HOUR) proběhne plný průzkum se stránkováním.
"""
import os
import re
import sys
from datetime import datetime, timezone

import requests
from bs4 import BeautifulSoup

import config
import listings_db as ldb
import market
import report
import valuation
from keywords import matches_renovation
from notifier import send_profit_alert
from scrapers import bezrealitky, bazos
from scrapers.sreality import HEADERS
from config import MIN_PROFIT_CZK

MAX_DETAIL_FETCHES = 30


def _is_full_sweep() -> bool:
    if os.environ.get("FULL_SWEEP") == "1":
        return True
    now = datetime.now(timezone.utc)
    return now.hour == config.FULL_SWEEP_UTC_HOUR and now.minute < 15


DATE_KEY_RE = re.compile(
    r'"(?:firstPublished|publishedAt|dateCreated|createdAt|insertDate|created|datePublished)"\s*:\s*"(\d{4}-\d{2}-\d{2})')


def _classify_detail(url: str):
    """Stáhne detail. Vrátí dict: condition, pro, con, published (nebo None při chybě).
    Datum zveřejnění se hledá best-effort v datech stránky; když ho nenajde,
    zůstane prázdné (lze doplnit ručně přes data/overrides.json)."""
    try:
        r = requests.get(url, headers=HEADERS, timeout=15)
        r.raise_for_status()
        raw = r.text
        text = BeautifulSoup(raw, "html.parser").get_text(" ", strip=True).lower()
    except Exception as e:
        print(f"[detail] {url}: {e}")
        return None
    if any(x.lower() in text for x in config.RENOVATION_EXCLUDE_KEYWORDS):
        cond = "zrekonstruováno"
    else:
        cond = "k rekonstrukci" if matches_renovation(text) else "neuvedeno"
    pro = [v for k, v in config.PRO_KEYWORDS.items() if k in text]
    con = [v for k, v in config.CON_KEYWORDS.items() if k in text]
    if "bez výtahu" in text and "výtah v domě" in pro:
        pro.remove("výtah v domě")
    dm = DATE_KEY_RE.search(raw)
    return {"condition": cond, "pro": list(dict.fromkeys(pro)), "con": list(dict.fromkeys(con)),
            "published": dm.group(1) if dm else None}


def _legacy_listings() -> list:
    out = []
    for name, module in [("bezrealitky", bezrealitky), ("bazos", bazos)]:
        try:
            found = module.fetch_all()
            print(f"[{name}] {len(found)} inzerátů")
            for l in found:
                l["district"] = l.get("location_key")
                l["town"] = None
                l["disposition"] = ""
            out.extend(found)
        except Exception as e:
            print(f"[{name}] CHYBA: {e}")
    return out


def _resolve_conditions(db: dict) -> None:
    """Stav (k rekonstrukci / zrekonstruováno) ověříme jen u kandidátů s
    dostatečným ziskem a jen jednou (výsledek se kešuje v db)."""
    for r in db.values():
        if r.get("active") and r.get("condition") is None and r.get("source") != "sreality.cz":
            r["condition"] = "k rekonstrukci" if r.get("renovation_flag") else "neuvedeno"
    cands = [r for r in db.values() if r.get("active") and r.get("condition") is None
             and (r.get("profit") or -1) >= MIN_PROFIT_CZK]
    cands.sort(key=lambda r: r["profit"], reverse=True)
    for r in cands[:MAX_DETAIL_FETCHES]:
        info = _classify_detail(r["url"])
        if info:
            r["condition"] = info["condition"]
            r["notes_pro"], r["notes_con"] = info["pro"], info["con"]
            if info["published"] and not r.get("published_manual"):
                r["published"] = info["published"]


def _alertable(db: dict, first_run: bool) -> list:
    items = []
    for r in db.values():
        r.pop("price_drop", None)
        if not r.get("active") or (r.get("profit") or -1) < MIN_PROFIT_CZK:
            continue
        if config.SKIP_ALREADY_RENOVATED and r.get("condition") == "zrekonstruováno":
            continue
        if not config.ALERT_ALLOW_LOW_CONFIDENCE and r.get("confidence") == "nízká":
            continue
        if not r.get("notified"):
            items.append(r)
        elif r.get("notified_price") and r["price_czk"] <= r["notified_price"] * 0.95:
            r["price_drop"] = True
            items.append(r)
    items.sort(key=lambda r: r["profit"], reverse=True)
    return items[:config.FIRST_RUN_EMAIL_TOP] if first_run else items


def main():
    print("=== Flip radar - start ===")
    full = _is_full_sweep()
    pages = config.FULL_PAGES if full else config.QUICK_PAGES
    print(f"Režim: {'PLNÝ průzkum' if full else 'rychlá kontrola'} ({pages} str./okres)")

    db = ldb.load()
    first_run = not db

    sr, ok_districts = market.sweep(pages)
    listings = sr + _legacy_listings()
    added = ldb.upsert(db, listings)
    if full:
        ldb.mark_missing(db, {l["id"] for l in sr}, ok_districts)
    db = ldb.prune(db)
    print(f"Inzerátů celkem v db: {len(db)}, nových: {added}")

    pm = valuation.build_price_map(db)
    valuation.evaluate(db, pm)
    _resolve_conditions(db)
    # stav mohl změnit cenovou mapu (byty k rekonstrukci se z ní vyřazují)
    pm = valuation.build_price_map(db)
    valuation.evaluate(db, pm)
    ldb.apply_overrides(db)
    for r in db.values():
        if r.get("active") and r.get("profit") is not None:
            valuation.assess(r)

    alerts = _alertable(db, first_run)
    print(f"K odeslání (zisk >= {MIN_PROFIT_CZK}): {len(alerts)}")
    if alerts:
        try:
            send_profit_alert(alerts, web_url=os.environ.get("WEB_URL", ""))
            for r in alerts:
                r["notified"], r["notified_price"] = True, r["price_czk"]
            print("E-mail odeslán.")
        except Exception as e:
            print(f"CHYBA při odesílání e-mailu (zkusí se příště): {e}")
    if first_run:  # první běh: nic dalšího nezasílat zpětně
        for r in db.values():
            r["notified"], r["notified_price"] = True, r.get("price_czk")

    ldb.save(db)
    report.write(db, pm)
    print("=== Hotovo ===")


if __name__ == "__main__":
    main()
    sys.exit(0)
