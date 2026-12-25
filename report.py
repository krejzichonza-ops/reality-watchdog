"""
Generuje statickou stránku docs/index.html (GitHub Pages): tabulka
nemovitostí k prodeji se ziskem, historií cen a cenovou mapou.
Data jsou vložená přímo do stránky, vše řeší JavaScript v prohlížeči.
"""
import json
import os
from datetime import datetime, timezone

from config import (WEB_OUTPUT_PATH, MIN_PROFIT_CZK, RENOVATION_COST_PER_M2,
                    SALE_PRICE_DISCOUNT, TRANSACTION_COST_PCT)

TEMPLATE = r"""<!doctype html>
<html lang="cs"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Flip radar</title>
<style>
:root{--bg:#fafaf8;--fg:#1d1d1b;--mut:#6b6b66;--card:#fff;--line:#e4e3de;--acc:#1f6f5c;--bad:#a33a2a}
@media(prefers-color-scheme:dark){:root{--bg:#161614;--fg:#ecebe6;--mut:#9a9992;--card:#1f1f1c;--line:#34332f;--acc:#5fc2a6;--bad:#e0806f}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.45 system-ui,sans-serif}
main{max-width:1200px;margin:0 auto;padding:16px}
h1{font-size:20px;margin:0 0 2px}h2{font-size:16px;margin:28px 0 8px}
.sub{color:var(--mut);font-size:12px}
.bar{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}
.bar input,.bar select{padding:6px 8px;border:1px solid var(--line);border-radius:6px;background:var(--card);color:var(--fg);font:inherit}
.wrap{overflow-x:auto;border:1px solid var(--line);border-radius:8px;background:var(--card)}
table{border-collapse:collapse;width:100%}
th,td{padding:7px 10px;text-align:left;border-bottom:1px solid var(--line);white-space:nowrap}
th{cursor:pointer;font-size:12px;color:var(--mut);position:sticky;top:0;background:var(--card)}
td.n,th.n{text-align:right}tr:last-child td{border-bottom:0}
.pos{color:var(--acc);font-weight:600}.neg{color:var(--bad)}
.tag{font-size:11px;padding:1px 6px;border-radius:9px;border:1px solid var(--line);color:var(--mut)}
.hist{color:var(--mut);font-size:12px}
a{color:var(--acc)}
</style></head><body><main>
<h1>Flip radar</h1>
<div class="sub">Aktualizováno __UPDATED__ · rekonstrukce __RENO__ Kč/m² · sleva z odhadu prodeje __DISC__ % · transakční náklady __TX__ % · e-mail od zisku __MIN__ Kč</div>
<div class="sub">Odhad prodejní ceny vychází z nabídkových cen (ne z reálných prodejů). Datum zveřejnění se bere z inzerátu (nebo z ručního přepisu v data/overrides.json); „(viděno)“ = den, kdy to hlídač poprvé zaznamenal. Zahrnuta jsou jen větší města.</div>
<div class="bar">
<input id="q" placeholder="Hledat (město, text)…">
<select id="district"><option value="">Všechny okresy</option></select>
<label>Min. zisk (Kč) <input id="minp" type="number" step="50000" value="__MIN__" style="width:110px"></label>
<select id="cond"><option value="">Každý stav</option><option value="k rekonstrukci">Jen k rekonstrukci</option></select>
<span id="count" class="sub" style="align-self:center"></span>
</div>
<div class="wrap"><table id="t"><thead><tr>
<th data-k="profit" class="n">Zisk</th><th data-k="price_czk" class="n">Cena</th><th data-k="price_per_m2" class="n">Kč/m²</th>
<th data-k="area_m2" class="n">m²</th><th data-k="disposition">Dispozice</th><th data-k="town">Město</th>
<th data-k="pub">Zveřejněno</th><th>Vývoj ceny</th><th data-k="arv_ppm" class="n">Ref. Kč/m²</th><th data-k="confidence">Jistota</th><th>Stav</th><th>＋ Plusy</th><th>－ Minusy</th><th>ID</th><th></th>
</tr></thead><tbody></tbody></table></div>
<h2>Cenová mapa (medián nabídkových Kč/m², bez bytů k rekonstrukci)</h2>
<div class="wrap"><table id="m"><thead><tr><th>Okres</th><th>Město</th><th class="n">Medián Kč/m²</th><th class="n">Min</th><th class="n">Max</th><th class="n">Počet</th></tr></thead><tbody></tbody></table></div>
<script>
const DATA=__DATA__, MAP=__MAP__;
const fmt=n=>n==null?"–":Math.round(n).toLocaleString("cs-CZ");
const M=n=>(n/1e6).toLocaleString("cs-CZ",{maximumFractionDigits:2})+" M";
const esc=s=>String(s==null?"":s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
let sortK="profit",dir=-1;
const dsel=document.getElementById("district");
[...new Set(DATA.map(r=>r.district))].sort().forEach(d=>dsel.add(new Option(d,d)));
function render(){
  const q=document.getElementById("q").value.toLowerCase(),d=dsel.value,
        mp=+document.getElementById("minp").value||-1e12,c=document.getElementById("cond").value;
  let rows=DATA.filter(r=>r.profit>=mp&&(!d||r.district==d)&&(!c||r.condition==c)&&
    (!q||(r.town+" "+r.title+" "+r.location).toLowerCase().includes(q)));
  rows.sort((a,b)=>{const x=a[sortK],y=b[sortK];return (x>y?1:x<y?-1:0)*dir});
  document.getElementById("count").textContent=rows.length+" nemovitostí";
  document.querySelector("#t tbody").innerHTML=rows.map(r=>{
    const h=r.prices.length>1?r.prices.map(p=>p[0].slice(5)+": "+M(p[1])).join(" → "):"beze změny";
    return `<tr><td class="n ${r.profit>=0?"pos":"neg"}">${fmt(r.profit)}</td><td class="n">${fmt(r.price_czk)}</td>
    <td class="n">${fmt(r.price_per_m2)}</td><td class="n">${fmt(r.area_m2)}</td><td>${esc(r.disposition)}</td>
    <td>${esc(r.town||r.location)}</td><td>${esc(r.published||r.first_seen)}${r.published?"":" <span class=\"sub\">(viděno)</span>"}</td><td class="hist">${esc(h)}</td>
    <td class="n">${fmt(r.arv_ppm)} <span class="sub">${esc(r.arv_level)}</span></td><td>${esc(r.confidence)}</td>
    <td>${r.condition?`<span class="tag">${esc(r.condition)}</span>`:""}</td><td style="white-space:normal;min-width:180px;color:var(--acc)">${esc((r.pros||[]).join("; "))}</td><td style="white-space:normal;min-width:180px;color:var(--bad)">${esc((r.cons||[]).join("; "))}</td><td class="sub">${esc(r.id)}</td><td><a href="${esc(r.url)}" target="_blank" rel="noopener">${esc(r.source)}</a></td></tr>`}).join("");
}
document.querySelectorAll("#t th[data-k]").forEach(th=>th.onclick=()=>{const k=th.dataset.k;dir=sortK==k?-dir:-1;sortK=k;render()});
["q","district","minp","cond"].forEach(i=>document.getElementById(i).oninput=render);
document.querySelector("#m tbody").innerHTML=MAP.map(r=>`<tr><td>${esc(r.district)}</td><td>${esc(r.town||"(celý okres)")}</td><td class="n">${fmt(r.median)}</td><td class="n">${fmt(r.min)}</td><td class="n">${fmt(r.max)}</td><td class="n">${r.n}</td></tr>`).join("");
render();
</script></main></body></html>
"""

FIELDS = ("id", "source", "title", "disposition", "price_czk", "area_m2", "price_per_m2", "town",
          "location", "district", "url", "first_seen", "published", "published_manual", "pros", "cons", "prices", "profit", "sale_price", "arv_ppm",
          "arv_level", "confidence", "condition")


def _pct(x):
    return f"{x * 100:.0f}".replace(".", ",")


def build_html(db: dict, pm: dict) -> str:
    rows = []
    for r in db.values():
        if not r.get("active") or r.get("profit") is None or r.get("profit") < 0:
            continue
        if r.get("condition") == "zrekonstruováno":
            continue
        rows.append({**{k: r.get(k) for k in FIELDS}, "pub": r.get("published") or r.get("first_seen")})
    mp = [{"district": d, "town": None, **s} for d, s in pm["district"].items()]
    mp += [{"district": k[0], "town": k[1], **s} for k, s in pm["town"].items()]
    mp.sort(key=lambda x: (x["district"] or "", x["town"] or ""))
    data = json.dumps(rows, ensure_ascii=False).replace("</", "<\\/")
    mapj = json.dumps(mp, ensure_ascii=False).replace("</", "<\\/")
    updated = datetime.now(timezone.utc).strftime("%d. %m. %Y %H:%M UTC")
    return (TEMPLATE.replace("__DATA__", data).replace("__MAP__", mapj)
            .replace("__UPDATED__", updated)
            .replace("__RENO__", f"{RENOVATION_COST_PER_M2:,}".replace(",", " "))
            .replace("__DISC__", _pct(SALE_PRICE_DISCOUNT)).replace("__TX__", _pct(TRANSACTION_COST_PCT))
            .replace("__MIN__", str(MIN_PROFIT_CZK)))


def write(db: dict, pm: dict) -> None:
    os.makedirs(os.path.dirname(WEB_OUTPUT_PATH), exist_ok=True)
    with open(WEB_OUTPUT_PATH, "w", encoding="utf-8") as f:
        f.write(build_html(db, pm))
