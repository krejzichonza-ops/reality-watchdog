"""
Plošný průzkum sreality.cz po okresech (se stránkováním).

Na rozdíl od scrapers/sreality.py vrací VŠECHNY byty (i bez filtru na cenu
a dispozici) - potřebujeme je pro cenovou mapu. Detail inzerátu se tu
nestahuje (to řeší main.py jen pro zajímavé kandidáty).
"""
import time
import unicodedata
import requests

from config import SWEEP_DISTRICTS, ALLOWED_TOWNS
from scrapers.sreality import HEADERS, _extract_next_data, _parse_area, _build_detail_url


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    return "".join(ch for ch in s if not unicodedata.combining(ch)).lower().strip()


_ALLOWED = [_norm(t) for t in ALLOWED_TOWNS]


def town_allowed(city: str) -> bool:
    c = _norm(city)
    return any(c == a or c.startswith(a + " ") or c.startswith(a + "-") for a in _ALLOWED)


def _fetch_page(seo: str, page: int):
    url = f"https://www.sreality.cz/hledani/prodej/byty/{seo}"
    if page > 1:
        url += f"?strana={page}"
    resp = requests.get(url, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    data = _extract_next_data(resp.text)
    if not data:
        raise RuntimeError(f"nenalezen __NEXT_DATA__ na {url}")
    queries = data["props"]["pageProps"]["dehydratedState"]["queries"]
    q = next((q for q in queries if q["queryKey"][0] == "estatesSearch"), None)
    if not q:
        raise RuntimeError(f"nenalezen 'estatesSearch' na {url}")
    return q["state"]["data"].get("results", [])


def _to_listing(item: dict, district: str):
    price = item.get("priceCzk") or item.get("priceSummaryCzk")
    area = _parse_area(item.get("name", ""))
    if not price or price <= 0 or not area or area < 15:
        return None
    loc = item.get("locality", {}) or {}
    city = loc.get("city") or district
    if not town_allowed(city):
        return None
    return {
        "source": "sreality.cz",
        "id": f"sreality-{item['id']}",
        "title": item.get("name", "Byt"),
        "disposition": (item.get("categorySubCb") or {}).get("name", ""),
        "price_czk": price,
        "area_m2": area,
        "price_per_m2": round(price / area),
        "town": city,
        "location": f"{loc.get('cityPart', '')}, {city}".strip(", "),
        "district": district,
        "location_key": district,
        "url": _build_detail_url(item),
    }


def sweep(pages: int, districts=None):
    """Vrátí (listings, swept_districts). swept_districts = okresy, které
    se podařilo projít úspěšně (jen u nich smíme označovat zmizelé inzeráty)."""
    out, ok_districts = [], []
    for seo in (districts or SWEEP_DISTRICTS):
        seen_ids, got_any = set(), False
        try:
            for page in range(1, pages + 1):
                results = _fetch_page(seo, page)
                new = [r for r in results if r.get("id") not in seen_ids]
                if not new:
                    break
                got_any = True
                for r in new:
                    seen_ids.add(r["id"])
                    lst = _to_listing(r, seo)
                    if lst:
                        out.append(lst)
                time.sleep(0.7)
            if got_any:
                ok_districts.append(seo)
            print(f"[sweep] {seo}: {len(seen_ids)} inzerátů")
        except Exception as e:
            print(f"[sweep] {seo}: CHYBA {e}")
    return out, ok_districts
