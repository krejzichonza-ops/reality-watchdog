"""
Konfigurace hlídacího psa na byty ke koupi.
Uprav podle potřeby - lokality, cena, dispozice, plocha.
"""

# Lokality - používají se jako:
#  - seo název v URL pro sreality.cz (napr. "brno", "hradec-kralove", "pardubice")
#  - textový filtr pro bazos.cz a bezrealitky.cz (hledá se v adrese/lokalitě inzerátu)
LOCATIONS = [
    {"sreality_seo": "brno", "match_text": ["brno"]},
    {"sreality_seo": "hradec-kralove", "match_text": ["hradec kralove", "hradec králové"]},
    {"sreality_seo": "pardubice", "match_text": ["pardubice"]},
    {"sreality_seo": "rychnov-nad-kneznou", "match_text": ["rychnov"]},
    {"sreality_seo": "usti-nad-orlici", "match_text": ["ústí nad orlicí", "usti nad orlici"]},
]

# Dispozice, které nás zajímají (2+kk a větší)
DISPOSITIONS = ["2+kk", "2+1", "3+kk", "3+1", "4+kk", "4+1", "5+kk", "5+1", "6+"]

# Cenový strop v Kč
MAX_PRICE_CZK = 8_000_000

# Maximální plocha v m2 (0/None = neomezeno)
MAX_AREA_M2 = 120

# --- Byty vhodné k rekonstrukci (flipování) ---
# Netřídíme podle klíčových slov natvrdo (spousta bytů k rekonstrukci to
# v inzerátu vůbec nezmíní) - místo toho posíláme VŠECHNY byty splňující
# cenu/dispozici/plochu, a tyhle dva signály jen ZVÝRAZNÍME v e-mailu:
#
#  🔨 RENOVATION_KEYWORDS - inzerát to sám říká textem (viz níže)
#  💰 UNDERVALUED - cena za m² je výrazně pod průměrem ostatních nalezených
#     bytů ve stejné lokalitě v tomtéž běhu - silnější signál, funguje i
#     u bytů, které o svém stavu mlčí.
#
# Fráze, které i přes výskyt slova "rekonstrukce" znamenají, že byt je
# UŽ ZREKONSTRUOVANÝ, se z RENOVATION_KEYWORDS shody vždy vyloučí
# (viz RENOVATION_EXCLUDE_KEYWORDS níže).
RENOVATION_KEYWORDS = [
    "k rekonstrukci",
    "před rekonstrukcí",
    "nutná rekonstrukce",
    "vyžaduje rekonstrukci",
    "vyžaduje opravu",
    "k opravě",
    "původní stav",
    "původní jádro",
    "k modernizaci",
    "špatný technický stav",
    "špatný stavební stav",
    "horší technický stav",
    "investiční příležitost",
    "developerská příležitost",
    "po babičce",
    "holobyt",
    "nevhodné k bydlení",
]

RENOVATION_EXCLUDE_KEYWORDS = [
    "po rekonstrukci",
    "po kompletní rekonstrukci",
    "po celkové rekonstrukci",
    "kompletně zrekonstruovaný",
    "kompletně zrekonstruovaná",
    "zrekonstruovaný byt",
    "zrekonstruovaná",
    "čerstvě zrekonstruovaný",
    "nově zrekonstruovaný",
    "krásně zrekonstruovaný",
]

# O kolik % musí být cena/m² pod průměrem lokality (v rámci téhož běhu),
# aby se byt označil jako 💰 podhodnocený. 0.15 = o 15 % levnější než
# průměr ostatních nalezených bytů ve stejném městě.
UNDERVALUE_THRESHOLD_PCT = 0.15

# Tvrdý strop na cenu/m² podle lokality (Kč/m²) - posílají se jen byty
# POD touto hranicí. Hlavní páka na omezení počtu e-mailů.
MAX_PRICE_PER_M2 = {
    "brno": 95_000,
    "hradec-kralove": 80_000,
    "pardubice": 80_000,
}

# Kam posílat notifikace
EMAIL_TO = "krejzic.honza@gmail.com"
EMAIL_FROM = "krejzic.honza@gmail.com"  # Gmail účet, ze kterého se bude odesílat

# Kolik nejnovějších inzerátů max kontrolovat za běh na portál
# (dostatečná rezerva, i kdyby přibylo hodně inzerátů mezi dvěma běhy)
MAX_LISTINGS_PER_SOURCE = 120

# Soubor, kam se ukládají už viděné inzeráty (aby se needlo posílat opakovaně)
SEEN_STORE_PATH = "data/seen.json"


# =====================================================================
# V2: cenová mapa, výpočet zisku, webová tabulka
# =====================================================================

# Okresy pro plošný průzkum sreality.cz (cca 60 km od Záměl + Brno).
# "seo" = slug okresu v URL sreality (/hledani/prodej/byty/{seo}).
# Pokud některý slug sreality nezná, log vypíše chybu jen u něj.
SWEEP_DISTRICTS = [
    "rychnov-nad-kneznou",
    "usti-nad-orlici",
    "hradec-kralove",
    "pardubice",
    "nachod",
    "chrudim",
    "svitavy",
    "brno",
]

# Počet stránek výpisu na okres: rychlá kontrola (každých 15 min) / plný průzkum (1x denně)
QUICK_PAGES = 2
FULL_PAGES = 15
FULL_SWEEP_UTC_HOUR = 3   # v tuto hodinu UTC (první běh) se dělá plný průzkum

# --- Model zisku ---
RENOVATION_COST_PER_M2 = 10_000      # Kč/m² - nahraď reálnými čísly z Pardubic
SALE_PRICE_DISCOUNT = 0.05           # 5 % sleva z odhadu prodejní ceny (rezerva)
TRANSACTION_COST_PCT = 0.05          # provize, daně, financování, držení - % z prodejní ceny
MIN_PROFIT_CZK = 500_000             # pod touto hranicí se e-mail neposílá
MIN_SAMPLES_TOWN = 5                 # min. počet inzerátů pro cenu města (jinak okres)
MIN_SAMPLES_DISTRICT = 8             # min. počet pro okres (jinak "nízká jistota")
FIRST_RUN_EMAIL_TOP = 10             # při prvním běhu pošli jen top N podle zisku

# Neposílat/neukazovat zjevně už zrekonstruované byty
SKIP_ALREADY_RENOVATED = True

# Kde se generuje web (GitHub Pages: Settings -> Pages -> main /docs)
LISTINGS_DB_PATH = "data/listings.json"
WEB_OUTPUT_PATH = "docs/index.html"
DB_KEEP_INACTIVE_DAYS = 90

# E-mail jen u odhadů s dostatečnou jistotou (město s >=5 inzeráty nebo velký okres).
# Nízká jistota (např. malá obec -> odhad z okresu) se ukáže jen na webu.
ALERT_ALLOW_LOW_CONFIDENCE = False

# --- Jen větší města (malé obce a vesnice se ignorují) ---
# Porovnává se bez diakritiky a velikosti písmen, název města ze sreality
# musí začínat některým z těchto názvů. Přidej další podle potřeby
# (např. satelity aglomerace).
ALLOWED_TOWNS = [
    "Brno", "Hradec Králové", "Pardubice",
    "Rychnov nad Kněžnou", "Kostelec nad Orlicí", "Ústí nad Orlicí", "Choceň",
    "Vysoké Mýto", "Česká Třebová", "Litomyšl", "Polička", "Svitavy",
    "Náchod", "Jaroměř", "Dobruška", "Chrudim", "Holice", "Týniště nad Orlicí",
    "Hlinsko", "Slatiňany",
]

# Ručně přepsaná data zveřejnění: soubor data/overrides.json ve tvaru
# {"sreality-123456789": "2026-11-30"}  (viz README / popis v odpovědi)
OVERRIDES_PATH = "data/overrides.json"

# Inzerát starší než tolik dní se v plusech/minusech označí jako "dlouho v nabídce"
STALE_DAYS = 60

# Slova v textu detailu, ze kterých se generují plusy/minusy (malá písmena)
PRO_KEYWORDS = {
    "výtah": "výtah v domě", "balkon": "balkon", "lodžie": "lodžie", "terasa": "terasa",
    "sklep": "sklep", "garáž": "garáž/parkování", "parkov": "garáž/parkování",
    "cihlov": "cihlový dům", "po revitalizaci": "zateplený/revitalizovaný dům",
    "zateplen": "zateplený dům", "osobní vlastnictví": "osobní vlastnictví",
    "centrum": "poloha v centru",
}
CON_KEYWORDS = {
    "bez výtahu": "bez výtahu", "přízemí": "přízemí", "družstevní": "družstevní vlastnictví",
    "exekuc": "zmínka o exekuci", "věcné břemeno": "věcné břemeno", "předkupní právo": "předkupní právo",
    "nájemník": "obsazeno nájemníkem", "podnájem": "obsazeno nájemníkem",
    "statické": "statické problémy", "vlhk": "vlhkost", "plísn": "plísně", "azbest": "azbest",
    "umakart": "umakartové jádro", "nezkolaud": "nezkolaudováno", "ve spoluvlastnictví": "spoluvlastnictví",
}
