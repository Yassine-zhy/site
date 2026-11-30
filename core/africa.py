"""Les grandes bourses africaines : Johannesburg, Le Caire, Lagos, la BRVM (Abidjan) et Nairobi.

Sources publiques, gratuites et sans clé :
- Yahoo Finance (via `core.market.fetch_quotes`) : les indices de Johannesburg (JSE All Share, Top 40) et du Caire
  (EGX 30), et les grandes valeurs de ces deux places. Yahoo cote les actions de Johannesburg en cents sud-africains
  (ZAc) : on les ramène en rands (`from_cents`), pas les indices ;
- la Bourse de Lagos (https://doclib.ngxgroup.com), son JSON officiel des actions, en nairas ;
- la BRVM, bourse régionale de huit pays de l'UEMOA (https://www.brvm.org/fr/cours-actions/0), page HTML, en francs CFA ;
- la Bourse de Nairobi (https://www.nse.co.ke/dataservices/market-statistics/), page HTML : les indices seulement.

Lagos, la BRVM et Nairobi ne donnent qu'une séance : l'historique d'un cours compte deux points (la veille et le jour).
Une source qui tombe en panne est omise, les autres restent.
"""

from __future__ import annotations

import html
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date, timedelta

import pandas as pd
import requests

from core.market import Quote, fetch_quotes

NGX_URL = ("https://doclib.ngxgroup.com/REST/api/statistics/equities/"
           "?market=&sector=&orderby=&pageSize=300&pageNo=0")
BRVM_URL = "https://www.brvm.org/fr/cours-actions/0"
NSE_URL = "https://www.nse.co.ke/dataservices/market-statistics/"
TIMEOUT = 15
USER_AGENT = "Mozilla/5.0 (FinVeille)"

# L'ordre d'affichage des pays
COUNTRIES = ("Afrique du Sud", "Égypte", "Nigeria", "Côte d'Ivoire", "Sénégal", "Burkina Faso", "Bénin", "Mali",
             "Niger", "Togo", "Kenya")

# (symbole Yahoo, nom affiché, groupe, unité de variation)
YAHOO_INDICES = [
    ("^J203.JO", "JSE All Share", "Afrique du Sud", "%"),
    ("^J200.JO", "JSE Top 40", "Afrique du Sud", "%"),
    ("^CASE30", "EGX 30", "Égypte", "%"),
]
YAHOO_STOCKS = [
    ("NPN.JO", "Naspers", "Afrique du Sud", "%"), ("PRX.JO", "Prosus", "Afrique du Sud", "%"),
    ("FSR.JO", "FirstRand", "Afrique du Sud", "%"), ("SBK.JO", "Standard Bank", "Afrique du Sud", "%"),
    ("MTN.JO", "MTN Group", "Afrique du Sud", "%"), ("CPI.JO", "Capitec", "Afrique du Sud", "%"),
    ("GFI.JO", "Gold Fields", "Afrique du Sud", "%"), ("ANG.JO", "AngloGold Ashanti", "Afrique du Sud", "%"),
    ("VOD.JO", "Vodacom", "Afrique du Sud", "%"), ("SHP.JO", "Shoprite", "Afrique du Sud", "%"),
    ("ABG.JO", "Absa", "Afrique du Sud", "%"), ("NED.JO", "Nedbank", "Afrique du Sud", "%"),
    ("SOL.JO", "Sasol", "Afrique du Sud", "%"),
    ("COMI.CA", "CIB", "Égypte", "%"), ("TMGH.CA", "Talaat Moustafa", "Égypte", "%"),
    ("EAST.CA", "Eastern Company", "Égypte", "%"), ("ETEL.CA", "Telecom Egypt", "Égypte", "%"),
    ("HRHO.CA", "EFG Holding", "Égypte", "%"), ("FWRY.CA", "Fawry", "Égypte", "%"),
]

# Les valeurs de Lagos que l'on garde : code NGX -> nom affiché
NGX_STOCKS = {
    "DANGCEM": "Dangote Cement", "AIRTELAFRI": "Airtel Africa", "MTNN": "MTN Nigeria", "BUAFOODS": "BUA Foods",
    "SEPLAT": "Seplat Energy", "BUACEMENT": "BUA Cement", "GTCO": "GTCO", "ZENITHBANK": "Zenith Bank",
    "NESTLE": "Nestlé Nigeria", "UBA": "UBA", "ACCESSCORP": "Access Holdings",
}

# Les principales valeurs de la BRVM : code -> (nom affiché, pays). Les autres prennent le nom de la page, sans le pays.
BRVM_STOCKS = {
    "SNTS": ("Sonatel", "Sénégal"),
    "ORAC": ("Orange Côte d'Ivoire", "Côte d'Ivoire"),
    "SGBC": ("SGBCI", "Côte d'Ivoire"),
    "ECOC": ("Ecobank Côte d'Ivoire", "Côte d'Ivoire"),
    "SIBC": ("SIB", "Côte d'Ivoire"),
    "ONTBF": ("Onatel", "Burkina Faso"),
    "PALC": ("Palm Côte d'Ivoire", "Côte d'Ivoire"),
    "SDCC": ("Sodeci", "Côte d'Ivoire"),
    "CIEC": ("CIE", "Côte d'Ivoire"),
    "BOAC": ("BOA Côte d'Ivoire", "Côte d'Ivoire"),
    "ETIT": ("Ecobank Transnational", "Togo"),
    "NTLC": ("Nestlé Côte d'Ivoire", "Côte d'Ivoire"),
    "TTLC": ("TotalEnergies Côte d'Ivoire", "Côte d'Ivoire"),
}

# Les indices de la BRVM : code sur la page -> (symbole, nom affiché)
BRVM_INDICES = {
    "BRVM-C": ("BRVM:BRVM-C", "BRVM Composite"),
    "BRVM-30": ("BRVM:BRVM-30", "BRVM 30"),
    "BRVM-PRES": ("BRVM:BRVM-PRES", "BRVM Prestige"),
}

# Le pays se lit à la fin du nom d'une action de la BRVM : fin du nom (sans accent, en majuscules) -> pays
BRVM_COUNTRIES = {
    "COTE D'IVOIRE": "Côte d'Ivoire", "SENEGAL": "Sénégal", "BURKINA FASO": "Burkina Faso", "BENIN": "Bénin",
    "MALI": "Mali", "NIGER": "Niger", "TOGO": "Togo",
}
_COUNTRY_END = re.compile(r"\s+(" + "|".join(re.escape(c) for c in BRVM_COUNTRIES) + r")\s*$")

# Les indices de Nairobi : nom sur la page -> (symbole, nom affiché)
NSE_INDICES = {
    "NSE ALL SHARE INDEX": ("NSE:ASI", "NSE All Share"),
    "NSE 20 SHARE INDEX": ("NSE:N20", "NSE 20"),
    "NSE 25 SHARE INDEX": ("NSE:N25", "NSE 25"),
}

# Capitalisation approchée, en milliards de dollars : elle donne la hauteur des immeubles de la maquette 3D
WEIGHTS = {
    "NPN.JO": 45, "PRX.JO": 110, "FSR.JO": 25, "SBK.JO": 22, "MTN.JO": 14, "CPI.JO": 20, "GFI.JO": 28,
    "ANG.JO": 32, "VOD.JO": 13, "SHP.JO": 9, "ABG.JO": 9, "NED.JO": 6, "SOL.JO": 4,
    "COMI.CA": 7, "TMGH.CA": 3, "EAST.CA": 2, "ETEL.CA": 1.5, "HRHO.CA": 1.5, "FWRY.CA": 0.8,
    "NGX:DANGCEM": 15, "NGX:AIRTELAFRI": 15, "NGX:MTNN": 11, "NGX:BUAFOODS": 9, "NGX:SEPLAT": 6.5,
    "NGX:BUACEMENT": 6.5, "NGX:GTCO": 3, "NGX:ZENITHBANK": 2.5, "NGX:NESTLE": 1.4, "NGX:UBA": 1,
    "NGX:ACCESSCORP": 0.9,
    "BRVM:SNTS": 4.5, "BRVM:ORAC": 4.5, "BRVM:SGBC": 1.5, "BRVM:ECOC": 1,
}
DEFAULT_WEIGHT = 0.5  # les autres valeurs


def _weight(symbol: str) -> float:
    return WEIGHTS.get(symbol, DEFAULT_WEIGHT)


# --- Lecture des réponses -------------------------------------------------------------------------------

def _number(text, decimal: str = ",") -> float | None:
    """Un nombre écrit à la française (« 7 310 », « -7,34 ») ou à l'anglaise (« 4,103.55 », avec decimal="."), ou None."""
    cleaned = re.sub(r"\s", "", str(text or "")).replace("−", "-").strip("%+")
    cleaned = cleaned.replace(",", ".") if decimal == "," else cleaned.replace(",", "")
    try:
        value = float(cleaned)
    except ValueError:
        return None
    return value if value == value and abs(value) != float("inf") else None


def _price(value) -> float | None:
    """Un cours lu dans le JSON de Lagos : un nombre strictement positif, ou None."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    number = _number(value, ".")
    return number if number is not None and number > 0 else None


def _one_day(symbol: str, name: str, group: str, last: float, previous: float, day: date) -> Quote:
    """Le cours d'une source qui ne donne qu'une séance : l'historique compte la veille et le jour."""
    history = pd.Series([previous, last], index=[pd.Timestamp(day - timedelta(days=1)), pd.Timestamp(day)],
                        dtype=float)
    return Quote(symbol, name, group, "%", last, previous, history)


def _table_rows(page: str) -> list[list[str]]:
    """Toutes les lignes de tableau d'une page HTML : la liste du texte de leurs cellules."""
    rows = []
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", page or "", re.DOTALL | re.IGNORECASE):
        cells = re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", row, re.DOTALL | re.IGNORECASE)
        rows.append([re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", "", cell))).strip() for cell in cells])
    return rows


def _plain(text: str) -> str:
    """Le texte en majuscules, sans accent et avec l'apostrophe droite (la page écrit « COTE D'IVOIRE » ou « CÔTE D’IVOIRE »).
    Chaque lettre reste une lettre : les positions sont celles du texte d'origine."""
    letters = "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c))
    return letters.replace("’", "'").upper()


def _title_case(text: str) -> str:
    """« BANQUE POUR L’INDUSTRIE DU BENIN » -> « Banque pour l’Industrie du Benin » (les petits mots restent en bas de casse)."""
    small = {"de", "du", "des", "la", "le", "les", "et", "pour", "l", "d", "of"}
    done = re.sub(r"[^\W\d_]+", lambda m: m.group(0) if m.group(0) in small else m.group(0).capitalize(), text.lower())
    return done[:1].upper() + done[1:]


def parse_ngx(rows: list[dict]) -> list[Quote]:
    """Réponse de l'API de Lagos (liste d'actions) → les Quote des valeurs de NGX_STOCKS, en nairas.

    Une ligne sans cours (absent, zéro, texte) est ignorée, jamais d'erreur."""
    quotes = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict) or row.get("Symbol") not in NGX_STOCKS:
            continue
        last, previous = _price(row.get("ClosePrice")), _price(row.get("PrevClosingPrice"))
        if last is None or previous is None:
            continue
        try:
            day = date.fromisoformat(str(row.get("TradeDate") or "")[:10])
        except ValueError:
            day = date.today()
        symbol = row["Symbol"]
        quotes.append(_one_day(f"NGX:{symbol}", NGX_STOCKS[symbol], "Nigeria", last, previous, day))
    return quotes


def parse_brvm(html: str, today: date | None = None) -> tuple[list[Quote], list[Quote]]:
    """Page des cours de la BRVM → (indices, actions), en francs CFA. La séance est celle du jour (`today`).

    Les indices sont des lignes « BRVM-C | 453,34 | -0,05% » : le cours veille se déduit de la variation. Les actions
    sont les lignes à sept colonnes (Symbole, Nom, Volume, veille, ouverture, clôture, variation) : cours = clôture,
    veille déduit de la variation publiée. Le pays est la fin du nom. Une ligne illisible est ignorée."""
    day = today or date.today()
    indices, stocks = [], []
    for cells in _table_rows(html):
        if len(cells) >= 3 and cells[0] in BRVM_INDICES:
            last, change = _number(cells[1]), _number(cells[2])
            if last is None or last <= 0 or change is None or change <= -100:
                continue
            symbol, name = BRVM_INDICES[cells[0]]
            indices.append(_one_day(symbol, name, "BRVM", last, last / (1 + change / 100), day))
        elif len(cells) >= 7 and re.fullmatch(r"[A-Z0-9]{3,6}", cells[0]):
            last, change = _number(cells[5]), _number(cells[6])
            if last is None or last <= 0:
                continue
            # La variation publiée est la référence (la colonne « Cours veille » ne la reproduit pas toujours) : le
            # cours veille s'en déduit, comme pour les indices ; sans variation lisible, on prend la colonne.
            previous = last / (1 + change / 100) if change is not None and change > -100 else _number(cells[3])
            if previous is None or previous <= 0:
                continue
            code, page_name = cells[0], cells[1]
            found = _COUNTRY_END.search(_plain(page_name))
            country = BRVM_COUNTRIES[found.group(1)] if found else None
            name = BRVM_STOCKS[code][0] if code in BRVM_STOCKS else _title_case(
                page_name[:found.start()] if found else page_name)
            stocks.append(_one_day(f"BRVM:{code}", name, country or "BRVM", last, previous, day))
    return indices, stocks


def parse_nse_kenya(html: str, today: date | None = None) -> list[Quote]:
    """Page des statistiques de Nairobi → les Quote des indices NSE, en points.

    La page donne la valeur et la variation en points : le cours veille est la valeur moins la variation."""
    day = today or date.today()
    quotes = []
    for cells in _table_rows(html):
        if len(cells) < 3 or cells[0].upper() not in NSE_INDICES:
            continue
        last, change = _number(cells[1], "."), _number(cells[2], ".")
        if last is None or change is None or last <= 0 or last - change <= 0:
            continue
        symbol, name = NSE_INDICES[cells[0].upper()]
        quotes.append(_one_day(symbol, name, "Kenya", last, last - change, day))
    return quotes


def from_cents(quote: Quote) -> Quote:
    """Un cours de Yahoo en cents sud-africains (ZAc) ramené en rands : dernier cours, veille et historique ÷ 100."""
    return replace(quote, last=quote.last / 100, previous=quote.previous / 100, history=quote.history / 100)


# --- Téléchargement -------------------------------------------------------------------------------------

def _rank(group: str) -> int:
    """La place d'un groupe dans l'ordre des pays ; la BRVM (ses indices) passe avec ses pays, avant le Kenya."""
    group = "Côte d'Ivoire" if group == "BRVM" else group
    return COUNTRIES.index(group) if group in COUNTRIES else len(COUNTRIES)


def _sorted(quotes: list[Quote], by_weight: bool) -> list[Quote]:
    """Par pays, puis (pour les actions) par capitalisation décroissante ; l'ordre d'origine départage les égalités."""
    return sorted(quotes, key=lambda q: (_rank(q.group), -_weight(q.symbol) if by_weight else 0))


def _page(get, url: str) -> requests.Response:
    response = get(url, timeout=TIMEOUT, headers={"User-Agent": USER_AGENT})
    if response.status_code != 200:
        raise LookupError(f"statut HTTP {response.status_code}")
    return response


def _text(response) -> str:
    """Le texte d'une page, lu en UTF-8 (sans charset annoncé, requests supposerait Latin-1 : « Côte » serait abîmé)."""
    try:
        response.encoding = "utf-8"
    except AttributeError:
        pass
    return response.text


def _single(row: tuple[str, str, str, str]) -> list[Quote]:
    """Le cours d'un seul instrument Yahoo, demandé à part (yf.Ticker) : le secours du téléchargement groupé."""
    import yfinance as yf

    symbol, name, group, unit = row
    closes = yf.Ticker(symbol).history(period="3mo", auto_adjust=False)["Close"].dropna()
    if len(closes) < 2:
        return []
    closes.index = closes.index.tz_localize(None) if closes.index.tz is not None else closes.index
    return [Quote(symbol, name, group, unit, float(closes.iloc[-1]), float(closes.iloc[-2]), closes)]


def fetch_africa(fetch=None, get=None, today: date | None = None) -> tuple[list[Quote], list[Quote]]:
    """(indices, actions) des bourses africaines, triés par pays (COUNTRIES) puis par capitalisation décroissante.

    `fetch` : le téléchargeur de cours Yahoo (`fetch_quotes` par défaut) ; `get` : `requests.get` par défaut. Chaque
    source qui échoue (exception, statut HTTP ≠ 200, format inattendu) est simplement omise : les autres restent."""
    fetch = fetch or fetch_quotes
    get = get or requests.get
    yahoo_indices = {symbol for symbol, *_ in YAHOO_INDICES}

    def yahoo() -> tuple[list[Quote], list[Quote]]:
        quotes = fetch(YAHOO_INDICES + YAHOO_STOCKS)
        # Le téléchargement groupé de Yahoo perd parfois l'EGX 30 (erreur « tradingPeriods ») : un indice absent est
        # redemandé seul, ce qui marche
        got = {q.symbol for q in quotes}
        for row in YAHOO_INDICES:
            if row[0] not in got:
                try:
                    quotes += fetch([row], "3mo") if fetch is not fetch_quotes else _single(row)
                except Exception:  # cet indice manque, les autres restent
                    pass
        indices = [q for q in quotes if q.symbol in yahoo_indices]
        # Johannesburg cote ses actions en cents (ZAc), pas ses indices
        stocks = [from_cents(q) if q.symbol.endswith(".JO") else q for q in quotes if q.symbol not in yahoo_indices]
        return indices, stocks

    def lagos() -> tuple[list[Quote], list[Quote]]:
        rows = _page(get, NGX_URL).json()
        if not isinstance(rows, list):
            raise ValueError("format inattendu")
        return [], parse_ngx(rows)

    def brvm() -> tuple[list[Quote], list[Quote]]:
        return parse_brvm(_text(_page(get, BRVM_URL)), today)

    def nairobi() -> tuple[list[Quote], list[Quote]]:
        return parse_nse_kenya(_text(_page(get, NSE_URL)), today), []

    def safe(source) -> tuple[list[Quote], list[Quote]]:
        try:
            return source()
        except Exception:  # réseau, statut, format inattendu : cette source manque, les autres restent
            return [], []

    with ThreadPoolExecutor(max_workers=4) as pool:
        answers = list(pool.map(safe, [yahoo, lagos, brvm, nairobi]))
    indices = [q for found, _ in answers for q in found]
    stocks = [q for _, found in answers for q in found]
    return _sorted(indices, by_weight=False), _sorted(stocks, by_weight=True)


def members() -> dict[str, tuple[str, str]]:
    """Les actions connues : symbole (tel que dans les Quote) -> (nom, pays)."""
    known = {symbol: (name, group) for symbol, name, group, _ in YAHOO_STOCKS}
    known.update({f"NGX:{code}": (name, "Nigeria") for code, name in NGX_STOCKS.items()})
    known.update({f"BRVM:{code}": (name, country) for code, (name, country) in BRVM_STOCKS.items()})
    return known
