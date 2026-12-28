"""Cours de Bourse et indicateurs, via yfinance (données Yahoo Finance, gratuites et sans clé)."""

from __future__ import annotations

import logging
import math
import re
import threading
import time
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass, replace
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

import pandas as pd
import yfinance as yf

# Ce que l'on suit sur la page Marchés : (symbole Yahoo, nom affiché, groupe, unité de variation). L'ordre est celui
# du poids des marchés dans le monde : les Amériques d'abord (Wall Street en tête), puis l'Europe, l'Asie, le reste.
# Unité « % » : variation en pourcentage. Unité « pb » : variation en points de base (taux d'intérêt).
WATCHLIST = [
    ("^GSPC", "S&P 500", "Amériques", "%"),
    ("^IXIC", "Nasdaq", "Amériques", "%"),
    ("^DJI", "Dow Jones", "Amériques", "%"),
    ("^GSPTSX", "S&P/TSX", "Amériques", "%"),
    ("^STOXX50E", "Euro Stoxx 50", "Europe", "%"),
    ("^GDAXI", "DAX", "Europe", "%"),
    ("^FTSE", "FTSE 100", "Europe", "%"),
    ("^FCHI", "CAC 40", "Europe", "%"),
    ("^N225", "Nikkei 225", "Asie", "%"),
    ("^HSI", "Hang Seng", "Asie", "%"),
    ("000001.SS", "Shanghai", "Asie", "%"),
    ("EURUSD=X", "EUR/USD", "Devises", "%"),
    ("USDJPY=X", "USD/JPY", "Devises", "%"),
    ("EURGBP=X", "EUR/GBP", "Devises", "%"),
    ("CAD=X", "USD/CAD", "Devises", "%"),
    ("EURCAD=X", "EUR/CAD", "Devises", "%"),
    ("^TNX", "Taux US 10 ans", "Taux et volatilité", "pb"),
    ("^VIX", "VIX", "Taux et volatilité", "%"),
    ("BZ=F", "Pétrole Brent", "Matières premières", "%"),
    ("GC=F", "Or", "Matières premières", "%"),
    ("HG=F", "Cuivre", "Matières premières", "%"),
    ("BTC-USD", "Bitcoin", "Crypto", "%"),
    ("ETH-USD", "Ether", "Crypto", "%"),
]


# Les 40 valeurs du CAC 40 (composition indicative, à mettre à jour si l'indice change) : (symbole, nom, secteur)
CAC40 = [
    ("MC.PA", "LVMH", "Luxe"), ("RMS.PA", "Hermès", "Luxe"), ("OR.PA", "L'Oréal", "Luxe"), ("KER.PA", "Kering", "Luxe"),
    ("BNP.PA", "BNP Paribas", "Finance"), ("CS.PA", "AXA", "Finance"), ("ACA.PA", "Crédit Agricole", "Finance"),
    ("GLE.PA", "Société Générale", "Finance"), ("EDEN.PA", "Edenred", "Finance"),
    ("AIR.PA", "Airbus", "Industrie"), ("SAF.PA", "Safran", "Industrie"), ("SU.PA", "Schneider Electric", "Industrie"),
    ("DG.PA", "Vinci", "Industrie"), ("HO.PA", "Thales", "Industrie"), ("LR.PA", "Legrand", "Industrie"),
    ("EN.PA", "Bouygues", "Industrie"), ("BVI.PA", "Bureau Veritas", "Industrie"),
    ("TTE.PA", "TotalEnergies", "Énergie et services publics"), ("ENGI.PA", "Engie", "Énergie et services publics"),
    ("VIE.PA", "Veolia", "Énergie et services publics"),
    ("SAN.PA", "Sanofi", "Santé"), ("EL.PA", "EssilorLuxottica", "Santé"), ("ERF.PA", "Eurofins", "Santé"),
    ("AI.PA", "Air Liquide", "Matériaux"), ("SGO.PA", "Saint-Gobain", "Matériaux"), ("MT.AS", "ArcelorMittal", "Matériaux"),
    ("CAP.PA", "Capgemini", "Technologie"), ("DSY.PA", "Dassault Systèmes", "Technologie"),
    ("STMPA.PA", "STMicroelectronics", "Technologie"), ("TEP.PA", "Teleperformance", "Technologie"),
    ("ORA.PA", "Orange", "Télécoms et médias"), ("PUB.PA", "Publicis", "Télécoms et médias"),
    ("BN.PA", "Danone", "Consommation"), ("RI.PA", "Pernod Ricard", "Consommation"), ("CA.PA", "Carrefour", "Consommation"),
    ("AC.PA", "Accor", "Consommation"),
    ("STLAP.PA", "Stellantis", "Automobile"), ("RNO.PA", "Renault", "Automobile"), ("ML.PA", "Michelin", "Automobile"),
    ("URW.PA", "Unibail-Rodamco-Westfield", "Immobilier"),
]

# Les grandes valeurs de Toronto (S&P/TSX 60, composition indicative) : (symbole, nom, secteur)
TSX60 = [
    ("RY.TO", "Banque Royale", "Finance"), ("TD.TO", "Banque TD", "Finance"), ("BMO.TO", "BMO", "Finance"),
    ("BNS.TO", "Banque Scotia", "Finance"), ("CM.TO", "CIBC", "Finance"), ("NA.TO", "Banque Nationale", "Finance"),
    ("MFC.TO", "Manuvie", "Finance"), ("SLF.TO", "Financière Sun Life", "Finance"), ("IFC.TO", "Intact", "Finance"),
    ("GWO.TO", "Great-West Lifeco", "Finance"), ("POW.TO", "Power Corporation", "Finance"),
    ("FFH.TO", "Fairfax", "Finance"), ("BN.TO", "Brookfield", "Finance"), ("BAM.TO", "Brookfield Asset Management", "Finance"),
    ("X.TO", "Groupe TMX", "Finance"),
    ("ENB.TO", "Enbridge", "Énergie"), ("CNQ.TO", "Canadian Natural", "Énergie"), ("SU.TO", "Suncor", "Énergie"),
    ("TRP.TO", "TC Énergie", "Énergie"), ("CVE.TO", "Cenovus", "Énergie"), ("IMO.TO", "Pétrolière Impériale", "Énergie"),
    ("TOU.TO", "Tourmaline", "Énergie"), ("CCO.TO", "Cameco", "Énergie"),
    ("AEM.TO", "Agnico Eagle", "Mines et matériaux"), ("ABX.TO", "Barrick", "Mines et matériaux"),
    ("WPM.TO", "Wheaton Precious Metals", "Mines et matériaux"), ("FNV.TO", "Franco-Nevada", "Mines et matériaux"),
    ("K.TO", "Kinross", "Mines et matériaux"), ("AGI.TO", "Alamos Gold", "Mines et matériaux"),
    ("TECK-B.TO", "Teck", "Mines et matériaux"), ("FM.TO", "First Quantum", "Mines et matériaux"),
    ("NTR.TO", "Nutrien", "Mines et matériaux"), ("CCL-B.TO", "CCL Industries", "Mines et matériaux"),
    ("CNR.TO", "CN", "Industrie"), ("CP.TO", "CPKC", "Industrie"), ("WCN.TO", "Waste Connections", "Industrie"),
    ("WSP.TO", "WSP", "Industrie"), ("CAE.TO", "CAE", "Industrie"), ("TFII.TO", "TFI International", "Industrie"),
    ("SHOP.TO", "Shopify", "Technologie"), ("CSU.TO", "Constellation Software", "Technologie"),
    ("GIB-A.TO", "CGI", "Technologie"), ("OTEX.TO", "OpenText", "Technologie"), ("CLS.TO", "Celestica", "Technologie"),
    ("TRI.TO", "Thomson Reuters", "Technologie"),
    ("ATD.TO", "Couche-Tard", "Consommation"), ("L.TO", "Loblaw", "Consommation"), ("DOL.TO", "Dollarama", "Consommation"),
    ("QSR.TO", "Restaurant Brands", "Consommation"), ("MRU.TO", "Metro", "Consommation"),
    ("WN.TO", "George Weston", "Consommation"), ("SAP.TO", "Saputo", "Consommation"),
    ("CTC-A.TO", "Canadian Tire", "Consommation"), ("MG.TO", "Magna", "Consommation"),
    ("BCE.TO", "BCE", "Télécoms"), ("T.TO", "Telus", "Télécoms"), ("RCI-B.TO", "Rogers", "Télécoms"),
    ("FTS.TO", "Fortis", "Services publics"), ("EMA.TO", "Emera", "Services publics"), ("H.TO", "Hydro One", "Services publics"),
]

# Les grandes valeurs de New York : les 30 du Dow Jones, plus cinq géants de la technologie
USA = [
    ("AAPL", "Apple", "Technologie"), ("MSFT", "Microsoft", "Technologie"), ("NVDA", "Nvidia", "Technologie"),
    ("GOOGL", "Alphabet", "Technologie"), ("META", "Meta", "Technologie"), ("AVGO", "Broadcom", "Technologie"),
    ("CSCO", "Cisco", "Technologie"), ("IBM", "IBM", "Technologie"), ("CRM", "Salesforce", "Technologie"),
    ("AMZN", "Amazon", "Consommation"), ("TSLA", "Tesla", "Consommation"), ("WMT", "Walmart", "Consommation"),
    ("HD", "Home Depot", "Consommation"), ("MCD", "McDonald's", "Consommation"), ("NKE", "Nike", "Consommation"),
    ("KO", "Coca-Cola", "Consommation"), ("PG", "Procter & Gamble", "Consommation"),
    ("NFLX", "Netflix", "Télécoms et médias"), ("DIS", "Disney", "Télécoms et médias"), ("VZ", "Verizon", "Télécoms et médias"),
    ("JPM", "JPMorgan", "Finance"), ("GS", "Goldman Sachs", "Finance"), ("V", "Visa", "Finance"),
    ("AXP", "American Express", "Finance"), ("TRV", "Travelers", "Finance"),
    ("UNH", "UnitedHealth", "Santé"), ("JNJ", "Johnson & Johnson", "Santé"), ("MRK", "Merck", "Santé"),
    ("AMGN", "Amgen", "Santé"),
    ("CAT", "Caterpillar", "Industrie"), ("BA", "Boeing", "Industrie"), ("HON", "Honeywell", "Industrie"),
    ("MMM", "3M", "Industrie"), ("SHW", "Sherwin-Williams", "Industrie"), ("CVX", "Chevron", "Énergie"),
]

# Les géants mondiaux du film du jour (accueil, guide 41) : symbole Yahoo, nom, pays
WORLD = [
    ("NVDA", "Nvidia", "États-Unis"), ("MSFT", "Microsoft", "États-Unis"), ("AAPL", "Apple", "États-Unis"),
    ("GOOGL", "Alphabet", "États-Unis"), ("AMZN", "Amazon", "États-Unis"), ("META", "Meta", "États-Unis"),
    ("AVGO", "Broadcom", "États-Unis"), ("TSM", "TSMC", "Taïwan"), ("2222.SR", "Saudi Aramco", "Arabie saoudite"),
    ("BRK-B", "Berkshire Hathaway", "États-Unis"), ("TSLA", "Tesla", "États-Unis"), ("JPM", "JPMorgan", "États-Unis"),
    ("LLY", "Eli Lilly", "États-Unis"), ("WMT", "Walmart", "États-Unis"), ("V", "Visa", "États-Unis"),
    ("ORCL", "Oracle", "États-Unis"), ("XOM", "ExxonMobil", "États-Unis"), ("0700.HK", "Tencent", "Chine"),
    ("005930.KS", "Samsung", "Corée du Sud"), ("ASML.AS", "ASML", "Pays-Bas"), ("SAP.DE", "SAP", "Allemagne"),
    ("MC.PA", "LVMH", "France"), ("RMS.PA", "Hermès", "France"), ("NOVO-B.CO", "Novo Nordisk", "Danemark"),
    ("NESN.SW", "Nestlé", "Suisse"), ("7203.T", "Toyota", "Japon"), ("RY.TO", "RBC", "Canada"),
    ("SHOP.TO", "Shopify", "Canada"),
]

# Les places suivies sur la page Marchés, chacune avec son indice et ses valeurs, de la plus lourde à la plus légère :
# le CAC 40 n'y est qu'une place parmi d'autres. (clé → nom affiché, indice Yahoo, nom de l'indice, valeurs)
PLACES = {
    "usa": ("États-Unis", "^DJI", "Dow Jones", USA),
    "canada": ("Canada", "^GSPTSX", "S&P/TSX", TSX60),
    "france": ("France", "^FCHI", "CAC 40", CAC40),
}


# Yahoo refuse parfois l'indice de Toronto : à sa place, le fonds qui suit le S&P/TSX 60 (symbole, nom affiché)
FALLBACKS = {"^GSPTSX": ("XIU.TO", "S&P/TSX 60 (fonds XIU)")}


def place_of(symbol: str) -> str | None:
    """La place (« france », « canada », « usa ») dont une valeur fait partie, ou None."""
    return next((key for key, (*_, members) in PLACES.items() if any(s == symbol for s, *_ in members)), None)


CURRENCIES = {
    "EUR": "Euro", "USD": "Dollar américain", "GBP": "Livre sterling", "CHF": "Franc suisse",
    "JPY": "Yen japonais", "CNY": "Yuan chinois", "CAD": "Dollar canadien",
    # étape 67 : les monnaies des bourses africaines du site, et quelques voisines
    "MAD": "Dirham marocain", "XOF": "Franc CFA (Afrique de l'Ouest)", "XAF": "Franc CFA (Afrique centrale)",
    "DZD": "Dinar algérien", "TND": "Dinar tunisien", "EGP": "Livre égyptienne", "NGN": "Naira nigérian",
    "ZAR": "Rand sud-africain", "KES": "Shilling kényan", "HKD": "Dollar de Hong Kong", "SEK": "Couronne suédoise",
}


# --- Protection contre la limite de Yahoo (HTTP 429) -----------------------------------------------------------
# Yahoo refuse les clients trop pressés (429) et prolonge parfois son refus si on insiste. Dès qu'il répond 429, on ne
# l'interroge plus pendant deux minutes (en mémoire) : les appels échouent aussitôt avec `YahooPaused`, et le site sert
# les derniers cours connus (ui.LAST_GOOD).
YAHOO_PAUSE = 120.0  # secondes
_yahoo_pause = {"until": 0.0}


class YahooPaused(RuntimeError):
    """Yahoo a répondu 429 il y a moins de deux minutes : on ne l'interroge pas (pas une panne à mettre en cache)."""


def yahoo_paused(now: float | None = None) -> bool:
    return (time.monotonic() if now is None else now) < _yahoo_pause["until"]


def pause_yahoo(seconds: float = YAHOO_PAUSE, now: float | None = None) -> None:
    """Suspend les appels à Yahoo pendant `seconds` (une pause déjà plus longue n'est jamais raccourcie)."""
    _yahoo_pause["until"] = max(_yahoo_pause["until"], (time.monotonic() if now is None else now) + seconds)


def _is_rate_limit(error: BaseException) -> bool:
    text = f"{type(error).__name__} {error}"
    return "RateLimit" in text or "Too Many Requests" in text or "429" in text


@contextmanager
def yahoo_call():
    """À mettre autour de chaque appel à Yahoo : refusé tout de suite pendant une pause, et un 429 la déclenche."""
    if yahoo_paused():
        raise YahooPaused("Yahoo Finance limite les requêtes : nouvel essai dans quelques minutes")
    try:
        yield
    except YahooPaused:
        raise
    except Exception as error:
        if _is_rate_limit(error):
            pause_yahoo()
            raise YahooPaused("Yahoo Finance a répondu 429 (trop de requêtes)") from error
        raise


class _RateLimitSpy(logging.Handler):
    """yf.download avale les erreurs de chaque symbole et ne fait que les journaliser : on écoute ce journal pour y
    repérer un 429."""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            text = record.getMessage()
        except Exception:
            return
        if "Too Many Requests" in text or "YFRateLimitError" in text:
            pause_yahoo()


logging.getLogger("yfinance").addHandler(_RateLimitSpy(level=logging.ERROR))


def _download(*args, **kwargs) -> pd.DataFrame:
    """yf.download protégé par la pause 429 : un téléchargement vide pendant que Yahoo limite lève YahooPaused."""
    with yahoo_call():
        data = yf.download(*args, **kwargs)
        if yahoo_paused() and (data is None or data.empty):
            raise YahooPaused("Yahoo Finance a répondu 429 (trop de requêtes)")
    return data


def _utc(stamp) -> datetime:
    """Un horodatage (pandas ou datetime, avec ou sans fuseau — sans fuseau, c'est de l'UTC) en datetime UTC."""
    moment = pd.Timestamp(stamp)
    moment = moment.tz_localize("UTC") if moment.tzinfo is None else moment.tz_convert("UTC")
    return moment.to_pydatetime()


@dataclass
class Quote:
    """Le cours d'un instrument et son historique récent.

    `asof` : l'heure (UTC) du dernier cours connu, quand la source la donne ; `live` : vrai si la source est en temps
    réel (Coinbase, Finnhub), faux pour les cours différés ou de clôture (voir `theme.freshness`)."""

    symbol: str
    name: str
    group: str
    unit: str  # "%" ou "pb"
    last: float
    previous: float
    history: pd.Series  # cours de clôture quotidiens, du plus ancien au plus récent
    asof: datetime | None = None
    live: bool = False

    @property
    def change(self) -> float:
        """Variation sur la dernière séance : en % (ou en points de base pour un taux)."""
        if self.unit == "pb":
            return (self.last - self.previous) * 100  # 1 point de pourcentage = 100 points de base
        return (self.last / self.previous - 1) * 100 if self.previous else 0.0

    def change_over(self, sessions: int) -> float:
        """Variation sur les N dernières séances (même unité que `change`)."""
        start = self.history.iloc[-min(sessions + 1, len(self.history))]
        if self.unit == "pb":
            return (self.last - start) * 100
        return (self.last / start - 1) * 100 if start else 0.0


def _hourly(symbols: list[str]) -> pd.DataFrame:
    return _download(symbols, period="5d", interval="60m", group_by="ticker", progress=False, auto_adjust=False)


def _session_day(stamp) -> date:
    """Le jour de séance d'un cours horaire. Yahoo date tout un groupe à l'heure de New York : la séance de Tokyo du 23 y
    commence le 22 au soir. En heure universelle, chaque séance des places suivies tient dans une seule date."""
    return (stamp.tz_convert("UTC") if stamp.tzinfo else stamp).date()


def _with_weekdays(data: pd.DataFrame) -> pd.DataFrame:
    """Les jours de semaine absents des cinq dernières lignes, ajoutés vides : quand aucun instrument du groupe n'a de
    clôture ce jour-là, Yahoo supprime la ligne entière au lieu de la laisser vide."""
    if len(data) < 2 or not isinstance(data.index, pd.DatetimeIndex):
        return data
    present = {stamp.date() for stamp in data.index}
    extra = [day for day in pd.bdate_range(data.index[-5:][0], data.index[-1]) if day.date() not in present]
    return data.reindex(data.index.append(pd.DatetimeIndex(extra)).sort_values()) if extra else data


def fill_last_closes(data: pd.DataFrame, symbols: list[str], hourly=_hourly) -> pd.DataFrame:
    """Yahoo publie parfois la clôture quotidienne d'une action des heures après celle de son indice : la dernière
    ligne reste vide (NaN) alors que la séance a bien eu lieu, et la page mélangerait deux séances. On la complète
    avec le dernier cours horaire de ce jour-là, en une seule requête de plus, pour les seuls instruments concernés.
    On regarde les trois dernières lignes, pas seulement la dernière : le matin à Paris, Tokyo a déjà ouvert une ligne
    « aujourd'hui » et la clôture manquante de New York est celle d'hier (étape 63).
    Un trou peut aussi rester au milieu, la séance suivante étant déjà publiée (23 décembre 2026 : la clôture du 22 vide pour
    tout New York ; la variation du jour partait alors du 21, −3 % pour Nvidia au lieu de +2 %). On regarde donc les jours de
    semaine des cinq dernières lignes (étape 66).
    Un instrument sans cours horaire ce jour-là (jour férié de sa place) reste vide."""
    if data.empty or data.columns.nlevels < 2:
        return data
    data = _with_weekdays(data)
    present = set(data.columns.get_level_values(0))
    holes = {}  # par instrument : les jours récents sans cours, après son dernier cours publié
    for symbol in symbols:
        if symbol in present:
            closes = data[symbol]["Close"]
            known = closes.last_valid_index()
            days = [day for day in data.index[-3:] if pd.isna(closes.loc[day]) and (known is None or day > known)]
            days += [day for day in data.index[-5:]
                     if known is not None and day < known and pd.isna(closes.loc[day]) and day.weekday() < 5]
            if days:
                holes[symbol] = days
    missing = list(holes)
    if not missing:
        return data
    try:
        bars = hourly(missing)
    except Exception:  # le complément échoue : on garde les clôtures publiées
        return data
    if bars is None or bars.empty or bars.columns.nlevels < 2:
        return data
    for symbol in missing:
        if symbol not in set(bars.columns.get_level_values(0)):
            continue
        closes = bars[symbol]["Close"].dropna()
        known = data[symbol]["Close"].last_valid_index()
        for day in holes[symbol]:
            same_day = closes[[_session_day(stamp) == day.date() for stamp in closes.index]]
            if len(same_day):
                data.loc[day, (symbol, "Close")] = float(same_day.iloc[-1])
                if known is None or day > known:  # l'heure du dernier cours horaire, si c'est lui le dernier cours
                    data.attrs.setdefault("asof", {})[symbol] = _utc(same_day.index[-1])
    return data


def without_sunday(symbol: str, closes: pd.Series) -> pd.Series:
    """Le pétrole, l'or et le cuivre rouvrent le dimanche soir : c'est le début de la séance du lundi, pas une séance. Yahoo lui
    donne parfois sa ligne ; dès que le lundi a la sienne, celle du dimanche s'efface, et la variation part du vendredi. Avant
    (28 décembre 2026), un Brent passé de 90,80 à 87,27 était annoncé stable. Les cryptos, elles, cotent vraiment le dimanche."""
    if not symbol.endswith("=F") or not len(closes) or not hasattr(closes.index[-1], "weekday"):
        return closes
    last = len(closes) - 1
    return closes[[stamp.weekday() != 6 or place == last for place, stamp in enumerate(closes.index)]]


def fetch_quotes(watchlist: list[tuple[str, str, str, str]] = WATCHLIST, period: str = "3mo") -> list[Quote]:
    """Télécharge en une seule requête les cours quotidiens de tous les instruments."""
    symbols = [symbol for symbol, *_ in watchlist]
    data = _download(symbols, period=period, interval="1d", group_by="ticker", progress=False, auto_adjust=False)
    data = fill_last_closes(data, symbols)
    asof = data.attrs.get("asof", {})  # Yahoo ne donne l'heure que du cours complété par un cours horaire

    quotes = []
    for symbol, name, group, unit in watchlist:
        if symbol not in data.columns.get_level_values(0):
            continue  # symbole inconnu ou indisponible aujourd'hui
        # Chaque marché a ses jours fériés (et la crypto cote le week-end) : on retire les jours sans cours.
        closes = without_sunday(symbol, data[symbol]["Close"].dropna())
        if len(closes) < 2:
            continue
        quotes.append(Quote(symbol, name, group, unit, float(closes.iloc[-1]), float(closes.iloc[-2]), closes,
                            asof=asof.get(symbol)))
    return with_official_prices(quotes)


# Les indices racontés par l'accueil (theme.story_html) : leur dernier cours doit être exact au centième de point.
# Les grands indices du bandeau aussi : sinon leur clôture, tant qu'elle n'est pas publiée, vaut le dernier cours horaire.
STORY_INDEXES = frozenset(place[1] for place in PLACES.values()) | {"^GSPC", "^IXIC", "^STOXX50E"}


def official_price(symbol: str) -> dict | None:
    """Le cours officiel affiché par Yahoo (regularMarketPrice), sa date et le fuseau de la place : une requête."""
    with yahoo_call():
        ticker = yf.Ticker(symbol)
        ticker.history(period="1d", interval="5m", timeout=8)  # sur une journée, Yahoo donne aussi la clôture de la veille
        meta = ticker.history_metadata or {}
    return {key: meta.get(key) for key in ("regularMarketPrice", "regularMarketTime", "exchangeTimezoneName", "previousClose")}


def apply_official(quote: Quote, meta: dict | None) -> Quote:
    """Le dernier cours quotidien remplacé par le cours officiel de la même séance, ou complété d'une séance de plus.

    Le cours quotidien de Yahoo pour la séance du jour est parfois faux pendant des heures (vendredi 6 novembre 2026 :
    8 130,54 pour le CAC 40, soit −0,91 %, au lieu de 8 139,00, −0,81 %), ou absent. Un cours officiel invraisemblable
    (écart de plus de 15 %) ou d'une séance plus ancienne est ignoré."""
    price, stamp = (meta or {}).get("regularMarketPrice"), (meta or {}).get("regularMarketTime")
    if not price or not stamp or not len(quote.history) or not hasattr(quote.history.index[-1], "date"):
        return quote
    zone = ZoneInfo((meta or {}).get("exchangeTimezoneName") or "UTC")
    # yfinance donne un horodatage (pandas), l'API brute un nombre de secondes
    moment = pd.Timestamp(stamp).tz_localize("UTC") if hasattr(stamp, "date") and pd.Timestamp(stamp).tzinfo is None \
        else pd.Timestamp(stamp) if hasattr(stamp, "date") else pd.Timestamp(datetime.fromtimestamp(int(stamp), zone))
    day, last_day = moment.tz_convert(zone).date(), quote.history.index[-1].date()
    if abs(float(price) / quote.last - 1) > 0.15 or day < last_day:
        return quote
    history = quote.history.copy()
    asof = _utc(moment)  # l'heure du cours officiel
    if day == last_day:
        history.iloc[-1] = float(price)
        # Une veille complétée par un cours horaire est juste à quelques dixièmes près : on prend la clôture officielle. Si
        # elle s'écarte plus, ou si elle est égale au cours ou à une clôture plus ancienne, Yahoo parle d'une autre séance.
        before = (meta or {}).get("previousClose")
        others = [float(price), *history.iloc[-6:-2].dropna()]
        if before and len(history) > 1 and abs(float(before) / quote.previous - 1) < 0.006 \
                and all(abs(float(before) / other - 1) > 1e-5 for other in others):
            history.iloc[-2] = float(before)
            return replace(quote, last=float(price), previous=float(before), history=history, asof=asof)
        return replace(quote, last=float(price), history=history, asof=asof)
    stamp_day = pd.Timestamp(day, tz=history.index.tz) if history.index.tz is not None else pd.Timestamp(day)
    history.loc[stamp_day] = float(price)
    return replace(quote, last=float(price), previous=quote.last, history=history, asof=asof)


def with_official_prices(quotes: list[Quote], fetch=official_price) -> list[Quote]:
    """Les indices racontés corrigés par leur cours officiel (en parallèle) ; une source en panne ne change rien."""
    wanted = [quote for quote in quotes if quote.symbol in STORY_INDEXES]
    if not wanted:
        return quotes

    def one(symbol: str) -> dict | None:
        try:
            return fetch(symbol)
        except Exception:  # réseau, quota, format inattendu : on garde le cours quotidien
            return None

    with ThreadPoolExecutor(max_workers=len(wanted)) as pool:
        metas = dict(zip((q.symbol for q in wanted), pool.map(one, [q.symbol for q in wanted])))
    def corrected(quote: Quote) -> Quote:
        try:
            return apply_official(quote, metas[quote.symbol]) if quote.symbol in metas else quote
        except Exception:  # un format inattendu : le cours quotidien reste
            return quote

    return [corrected(quote) for quote in quotes]


# --- Garde-fou : un cours absurde n'écrase jamais le dernier cours connu ------------------------------------------
STOCK_LIMIT = 0.25   # actions, indices, devises : écart maximal toléré avec le dernier cours connu
CRYPTO_LIMIT = 0.40  # cryptomonnaies, plus volatiles
JUSTIFIED_GAP = 10.0  # points de % : l'écart est « justifié » s'il colle à la variation annoncée à ce point près


def sane_price(new: float | None, old: float | None, announced: float | None = 0.0, limit: float = STOCK_LIMIT) -> bool:
    """Ce nouveau cours est-il plausible ? Non s'il est absent, NaN, infini ou ≤ 0. Sans cours connu avant, oui. Sinon
    il doit rester à moins de `limit` (0,25 = 25 %) du dernier cours connu, à moins que la variation annoncée par la
    source (`announced`, en %, celle du nouveau cours sur sa propre veille) explique l'écart : une vraie chute de 30 %
    passe, une erreur d'unité (cents au lieu de rands, ×100) non, puisque la source n'annonce alors presque rien."""
    if new is None or not math.isfinite(new) or new <= 0:
        return False
    if old is None or not math.isfinite(old) or old <= 0:
        return True
    gap = (new / old - 1) * 100
    if abs(gap) <= limit * 100:
        return True
    return announced is not None and math.isfinite(announced) and abs(gap - announced) <= JUSTIFIED_GAP


def _announced(quote: Quote) -> float:
    """La variation de la séance annoncée par la source, en % (même pour un taux : `change` est alors en pb)."""
    previous = quote.previous
    return (quote.last / previous - 1) * 100 if previous and math.isfinite(previous) and previous > 0 else 0.0


def is_crypto(quote: Quote) -> bool:
    pair = re.fullmatch(r"[A-Z0-9]+-(USD|EUR|USDT)", quote.symbol)
    return quote.group.lower().startswith("crypto") or pair is not None


def sanity(new: Quote, old: Quote | None, limit: float | None = None) -> Quote | None:
    """Le cours à garder : `new` s'il est plausible (voir `sane_price` ; 25 % d'écart toléré, 40 % pour une crypto),
    sinon `old` (le dernier cours connu de la même source, ou None), avec une ligne « cours rejeté » dans le journal."""
    limit = limit or (CRYPTO_LIMIT if is_crypto(new) else STOCK_LIMIT)
    if sane_price(new.last, old.last if old else None, _announced(new), limit):
        return new
    print(f"cours rejeté : {new.symbol} {old.last if old else None} -> {new.last}", flush=True)
    return old


def sane_quotes(quotes: list[Quote], known: list[Quote] | None) -> list[Quote]:
    """`sanity` appliqué à chaque cours d'une liste, comparé au cours du même symbole dans `known` (les derniers cours
    connus). Un cours rejeté sans cours connu disparaît de la liste."""
    before = {quote.symbol: quote for quote in known or []}
    kept = (sanity(quote, before.get(quote.symbol)) for quote in quotes)
    return [quote for quote in kept if quote is not None]


def _until(quote: Quote, day: date) -> Quote:
    """Le cours tel qu'il était à la clôture du jour `day` (inchangé s'il n'a rien de plus récent)."""
    history = quote.history[[stamp.date() <= day for stamp in quote.history.index]]
    if len(history) < 2 or len(history) == len(quote.history):
        return quote
    return replace(quote, last=float(history.iloc[-1]), previous=float(history.iloc[-2]), history=history)


def align_session(index: Quote | None, members: list[Quote], share: float = 0.8) -> tuple[Quote | None, list[Quote], date | None]:
    """Un indice et ses valeurs ramenés à la même séance : la plus récente que l'indice et au moins 80 % des valeurs
    ont tous les deux (sinon le récit dirait « le CAC 40 monte » d'une séance et « 16 valeurs en hausse » d'une
    autre). Renvoie (indice, valeurs, date de la séance) ; tels quels si aucune séance commune n'est trouvée."""
    if not members:
        return index, members, None
    counts = Counter(day for q in members for day in {stamp.date() for stamp in q.history.index})
    index_days = {stamp.date() for stamp in index.history.index} if index else None
    session = next((day for day in sorted(counts, reverse=True)
                    if counts[day] >= share * len(members) and (index_days is None or day in index_days)), None)
    if session is None:
        return index, members, None
    return (_until(index, session) if index else None), [_until(q, session) for q in members], session


def fetch_quotes_with_fallback(watchlist: list[tuple[str, str, str, str]] = WATCHLIST, period: str = "3mo",
                               fetch=None) -> list[Quote]:
    """Comme `fetch_quotes` (ou `fetch`, si on en donne une autre), mais un instrument introuvable est remplacé par
    son secours (`FALLBACKS`), à sa place."""
    fetch = fetch or fetch_quotes
    quotes = fetch(watchlist, period)
    found = {q.symbol: q for q in quotes}
    spare = [(FALLBACKS[symbol][0], FALLBACKS[symbol][1], group, unit)
             for symbol, _, group, unit in watchlist if symbol in FALLBACKS and symbol not in found]
    if spare:
        try:
            found.update({q.symbol: q for q in fetch(spare, period)})
        except Exception:  # le secours échoue aussi : la page s'affiche sans cet instrument
            pass
    # L'ordre de la liste suivie est conservé : le secours prend la place de l'instrument manquant.
    result = []
    for symbol, *_ in watchlist:
        chosen = symbol if symbol in found else FALLBACKS.get(symbol, (None,))[0]
        if chosen in found:
            result.append(found[chosen])
    return result


def place_index(key: str, quotes: list[Quote]) -> Quote | None:
    """Le cours de l'indice d'une place parmi des cours (l'indice lui-même, sinon son secours), ou None."""
    symbol = PLACES[key][1]
    wanted = {symbol, FALLBACKS.get(symbol, (symbol,))[0]}
    return next((q for q in quotes if q.symbol in wanted), None)


def fetch_place(key: str, fetch=None) -> tuple[Quote | None, list[Quote]]:
    """Les cours d'une place, en une seule requête : (son indice, ses valeurs avec leur secteur comme groupe)."""
    _, index, index_name, members = PLACES[key]
    watchlist = [(index, index_name, "Indice", "%")] + [(symbol, name, sector, "%") for symbol, name, sector in members]
    quotes = fetch_quotes_with_fallback(watchlist, fetch=fetch)
    head = place_index(key, quotes)
    return head, [q for q in quotes if q is not head]


def mood(quotes: list[Quote], sessions: int = 1) -> dict | None:
    """L'ambiance d'une cote sur N séances : valeurs en hausse / en baisse / stables, variation moyenne, meilleure
    valeur et plus forte baisse (chacune sous la forme (variation, cours)). None sans aucun cours."""
    if not quotes:
        return None
    changes = sorted(((q.change_over(sessions), q) for q in quotes), key=lambda item: item[0], reverse=True)
    return {
        "count": len(changes),
        "up": sum(1 for change, _ in changes if change > 0),
        "down": sum(1 for change, _ in changes if change < 0),
        "average": sum(change for change, _ in changes) / len(changes),
        "best": changes[0],
        "worst": changes[-1],
    }


def top_moves(quotes: list[Quote], sessions: int = 1, count: int = 5) -> tuple[list, list]:
    """Les plus fortes hausses et les plus fortes baisses : deux listes de (variation, cours), les extrêmes d'abord."""
    changes = sorted(((q.change_over(sessions), q) for q in quotes), key=lambda item: item[0], reverse=True)
    return [c for c in changes if c[0] > 0][:count], [c for c in changes[::-1] if c[0] < 0][:count]


# Les vues de la page Marchés, et les autres écritures acceptées dans l'adresse (`markets?view=…`)
VIEW_KEYS = ("monde", "usa", "canada", "france", "afrique", "devises")
VIEW_ALIASES = {"etats-unis": "usa", "états-unis": "usa", "us": "usa", "world": "monde", "cac40": "france",
                "cac-40": "france", "devise": "devises", "change": "devises", "africa": "afrique"}


def resolve_view(value, default: str = "monde") -> str:
    """La vue demandée par le paramètre d'adresse `view` ; la vue par défaut si elle est absente ou inconnue."""
    if isinstance(value, (list, tuple)):
        value = value[-1] if value else None
    text = str(value or "").strip().lower()
    text = VIEW_ALIASES.get(text, text)
    return text if text in VIEW_KEYS else default


def search_companies(query: str, limit: int = 8) -> list[dict]:
    """Cherche des actions ou des ETF par nom ou symbole : [{"symbol", "name", "exchange"}, …]."""
    with yahoo_call():
        results = yf.Search(query, max_results=limit).quotes
    return [
        {"symbol": r["symbol"], "name": r.get("shortname") or r.get("longname") or r["symbol"],
         "exchange": r.get("exchDisp", "")}
        for r in results
        if r.get("quoteType") in ("EQUITY", "ETF") and r.get("symbol")
    ]


# Indicateurs affichés sur la fiche : clé yfinance -> (libellé, format, explication)
# Formats : "money" (montant), "x" (multiple), "pct" (déjà en %), "ratio" (fraction à convertir en %), "num"
INDICATORS = {
    "marketCap": ("Capitalisation", "money", "Valeur de l'entreprise en Bourse : cours × nombre d'actions."),
    "trailingPE": ("PER (12 derniers mois)", "x",
                   "Price Earnings Ratio : cours ÷ bénéfice par action. Combien d'années de bénéfices le marché paie."),
    "forwardPE": ("PER prévisionnel", "x", "Le même ratio, calculé sur le bénéfice attendu par les analystes."),
    "priceToBook": ("Cours / valeur comptable", "x", "Supérieur à 1 : le marché valorise l'entreprise au-dessus de ses fonds propres."),
    "enterpriseToEbitda": ("VE / EBITDA", "x", "Valeur d'entreprise (dette comprise) ÷ excédent brut d'exploitation."),
    "dividendYield": ("Rendement du dividende", "pct", "Dividende annuel ÷ cours de l'action."),
    "profitMargins": ("Marge nette", "ratio", "Part du chiffre d'affaires qui reste en bénéfice net."),
    "returnOnEquity": ("Rentabilité des capitaux propres (ROE)", "ratio", "Bénéfice net ÷ capitaux propres."),
    "revenueGrowth": ("Croissance du chiffre d'affaires", "ratio", "Sur un an, dernier trimestre publié."),
    "beta": ("Bêta", "num", "Sensibilité au marché : 1,2 = bouge en moyenne 20 % de plus que l'indice."),
}


def company_profile(symbol: str) -> dict:
    """Fiche d'une entreprise (nom, secteur, site, indicateurs…). Dictionnaire vide si indisponible."""
    with yahoo_call():
        info = yf.Ticker(symbol).info or {}
    if not info.get("shortName") and not info.get("longName"):
        return {}
    return info


def price_history(symbol: str, period: str = "6mo") -> pd.DataFrame:
    """Historique quotidien (Open, High, Low, Close, Volume), index = dates."""
    with yahoo_call():
        history = yf.Ticker(symbol).history(period=period, auto_adjust=False)
    return fill_history(history, symbol)


def fill_history(history: pd.DataFrame, symbol: str, hourly=None) -> pd.DataFrame:
    """Les séances récentes dont Yahoo n'a pas publié la clôture quotidienne (la dernière, ou une au milieu) : le dernier
    cours horaire de ce jour-là (comme `fill_last_closes`), pour que le graphique d'une fiche suive les cours affichés."""
    if len(history) < 2 or "Close" not in history or history["Close"].isna().all():
        return history
    wide = _with_weekdays(history)
    holes = [day for day in wide.index[-5:] if pd.isna(wide["Close"].loc[day])]
    if not holes:
        return history
    try:
        closes = (hourly or _hourly)([symbol])[symbol]["Close"].dropna()
        by_day = {_session_day(stamp): float(price) for stamp, price in closes.items()}  # le dernier de chaque jour
    except Exception:  # le complément échoue : le graphique garde les clôtures publiées
        return history
    wide = wide.copy()
    for day in holes:
        if day.date() in by_day:
            wide.loc[day, "Close"] = by_day[day.date()]
    added = [day for day in wide.index if day not in history.index and pd.isna(wide["Close"].loc[day])]
    return wide.drop(added)  # un jour férié ajouté pour rien repart


def euro_rates() -> dict[str, float]:
    """Combien vaut 1 euro dans chaque devise de CURRENCIES : {"USD": 1.12, "GBP": 0.85, …}."""
    pairs = [f"EUR{code}=X" for code in CURRENCIES if code != "EUR"]
    data = _download(pairs, period="5d", interval="1d", group_by="ticker", progress=False, auto_adjust=False)
    rates = {"EUR": 1.0}
    for code in CURRENCIES:
        pair = f"EUR{code}=X"
        if code != "EUR" and pair in data.columns.get_level_values(0):
            closes = data[pair]["Close"].dropna()
            if not closes.empty:
                rates[code] = float(closes.iloc[-1])
    return rates


def convert(amount: float, source: str, target: str, rates: dict[str, float]) -> float:
    """Convertit un montant d'une devise à l'autre en passant par l'euro (taux « croisé »)."""
    return amount / rates[source] * rates[target]


def company_calendar(symbol: str) -> dict:
    """Prochains rendez-vous d'une entreprise (dates passées ignorées) et consensus des analystes."""
    with yahoo_call():
        calendar = yf.Ticker(symbol).calendar or {}
    today = date.today()

    def upcoming(value):
        return value if isinstance(value, date) and value >= today else None

    earnings = [d for d in calendar.get("Earnings Date", []) if upcoming(d)]
    return {
        "earnings": earnings[0] if earnings else None,
        "ex_dividend": upcoming(calendar.get("Ex-Dividend Date")),
        "dividend": upcoming(calendar.get("Dividend Date")),
        "eps_average": calendar.get("Earnings Average"),
        "revenue_average": calendar.get("Revenue Average"),
    }


def closes_table(symbols: list[str], period: str = "1y") -> pd.DataFrame:
    """Cours de clôture ajustés (dividendes et divisions d'actions pris en compte), une colonne par symbole.

    Les Bourses n'ont pas les mêmes jours fériés : on reporte le dernier cours connu (ffill) pour aligner les dates.
    """
    data = _download(symbols, period=period, interval="1d", group_by="ticker", progress=False, auto_adjust=True)
    available = [s for s in symbols if s in data.columns.get_level_values(0)]
    table = pd.DataFrame({s: data[s]["Close"] for s in available})
    return table.dropna(how="all").ffill().dropna()


def up_to_quote(closes: pd.Series, quote) -> pd.Series:
    """Les clôtures, terminées par le cours affiché (étape 65) : l'historique de Yahoo a parfois une séance de retard sur le
    cours, et le graphique d'une fiche s'arrêtait alors à un autre prix que son en-tête."""
    days = getattr(getattr(quote, "history", None), "index", None)
    if days is None or not len(days) or not len(closes) or not hasattr(days[-1], "date"):
        return closes
    day, last = days[-1].date(), closes.index[-1]
    if day < last.date():
        return closes
    closes = closes.copy()
    stamp = last if day == last.date() else pd.Timestamp(day, tz=last.tz)
    closes.loc[stamp] = float(quote.last)
    return closes
