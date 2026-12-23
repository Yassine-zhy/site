"""Des cours en temps réel, gratuits : la crypto (Coinbase, puis Binance) et les actions américaines (Finnhub).

Yahoo Finance, la source du reste du site, est différé d'environ 15 minutes (et parfois plus). Ici :
- `crypto_spot` : le dernier prix en euros et la variation sur 24 h des principales cryptomonnaies, sans clé, d'après
  l'API publique de Coinbase Exchange (https://api.exchange.coinbase.com) ; Binance (https://api.binance.com, puis son
  miroir de données https://data-api.binance.vision) la remplace pour les cryptomonnaies que Coinbase ne cote pas en
  euros ou s'il est en panne. Une paire en USDT est convertie en euros avec le taux dollar-euro que le site connaît ;
- `apply_finnhub` : le dernier prix des actions américaines (symbole sans point ni autre signe) d'après Finnhub
  (https://finnhub.io/docs/api/quote), avec la clé FINNHUB_API_KEY (offre gratuite : 60 requêtes par minute). Sans clé,
  rien n'est demandé. Un limiteur en mémoire (`Limiter`) garde le site sous ce quota, même avec plusieurs visiteurs.

Chaque fonction prend `get` (`requests.get` par défaut) pour que les tests n'aient pas besoin du réseau. Une source en
panne n'est jamais une erreur : on renvoie moins de cours, et l'appelant garde ceux qu'il avait.
"""

from __future__ import annotations

import json
import re
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pandas as pd
import requests

from core.market import Quote, sanity

COINBASE = "https://api.exchange.coinbase.com"
BINANCE_HOSTS = ("https://api.binance.com", "https://data-api.binance.vision")
FINNHUB = "https://finnhub.io/api/v1/quote"
TIMEOUT = 6
WORKERS = 5  # requêtes en parallèle au plus
FINNHUB_MAX_SYMBOLS = 30  # actions demandées à Finnhub en une fois
FINNHUB_PER_MINUTE = 50  # sous les 60 requêtes par minute de l'offre gratuite : de la marge pour la clé
STABLE = frozenset({"USDT", "USDC", "DAI", "FDUSD", "TUSD", "USDE", "PYUSD", "USDS"})  # leur prix ne bouge pas


def _utc_from_iso(text) -> datetime | None:
    try:
        moment = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment.astimezone(timezone.utc) if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def _positive(value) -> float | None:
    """Un nombre fini strictement positif lu dans une réponse (souvent écrit en texte), ou None."""
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number == number and 0 < number < float("inf") else None


def _http_get(*args, **kwargs):
    """`requests.get`, l'accès au réseau par défaut (les tests le remplacent : jamais de réseau pendant les tests)."""
    return requests.get(*args, **kwargs)


def _json(get, url: str, params: dict | None = None):
    response = get(url, params=params, timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()


# --- Crypto : Coinbase, puis Binance ----------------------------------------------------------------------

def _day_ago(get, symbol: str, now: datetime) -> float | None:
    """Le prix d'il y a 24 h, à cinq minutes près. Les statistiques de Coinbase, elles, partent de l'heure ronde suivante :
    un bond survenu pendant cette heure-là disparaissait (+0,5 % ici, +3,9 % sur la fiche du même bitcoin)."""
    try:
        end = now - timedelta(days=1)
        candles = _json(get, f"{COINBASE}/products/{symbol}-EUR/candles", {
            "granularity": 300, "start": (end - timedelta(minutes=20)).isoformat(), "end": end.isoformat()})
        return _positive(max(candles, key=lambda candle: candle[0])[4])   # [heure, bas, haut, ouverture, clôture, volume]
    except Exception:
        return None


def _coinbase_one(get, symbol: str) -> tuple[float, float | None, datetime] | None:
    """(prix en euros, variation sur 24 h en %, heure) d'une cryptomonnaie d'après Coinbase, ou None (paire inconnue,
    panne, réponse inattendue)."""
    try:
        ticker = _json(get, f"{COINBASE}/products/{symbol}-EUR/ticker")
        price = _positive(ticker.get("price"))
        if price is None:
            return None
        asof = _utc_from_iso(ticker.get("time")) or datetime.now(timezone.utc)
    except Exception:
        return None
    change = None
    try:  # la variation est un plus : sans elle, le prix temps réel reste utile
        opened = _day_ago(get, symbol, asof) or _positive(_json(get, f"{COINBASE}/products/{symbol}-EUR/stats").get("open"))
        change = (price / opened - 1) * 100 if opened else None
    except Exception:
        pass
    return price, change, asof


def _binance_rows(get, pairs: list[str]) -> dict[str, dict]:
    """Les statistiques sur 24 h de Binance pour des paires (« BTCEUR »), par paire. Une paire inconnue fait refuser
    tout le lot (HTTP 400) : on redemande alors chaque paire à part. Plusieurs adresses sont essayées (l'adresse
    principale est refusée depuis certains pays)."""
    def one(host: str, params: dict) -> list[dict]:
        found = _json(get, f"{host}/api/v3/ticker/24hr", params)
        return found if isinstance(found, list) else [found]

    rows: dict[str, dict] = {}
    for host in BINANCE_HOSTS:
        missing = [pair for pair in pairs if pair not in rows]
        if not missing:
            break
        try:
            found = one(host, {"symbols": json.dumps(missing, separators=(",", ":"))})
        except Exception:
            found = []
            for pair in missing:
                try:
                    found += one(host, {"symbol": pair})
                except Exception:
                    continue
        rows.update({row["symbol"]: row for row in found if isinstance(row, dict) and "symbol" in row})
    return rows


def _binance(get, symbols: list[str], usd_eur) -> dict[str, tuple[float, float | None, datetime]]:
    """Le prix en euros des cryptomonnaies demandées d'après Binance : la paire en euros, sinon celle en USDT convertie
    avec `usd_eur` (un taux, ou une fonction qui le donne ; appelée seulement si une paire en USDT sert)."""
    found: dict[str, tuple[float, float | None, datetime]] = {}

    def keep(symbol: str, row: dict, rate: float) -> None:
        price = _positive(row.get("lastPrice"))
        if price is None:
            return
        try:
            change = float(row["priceChangePercent"])
        except (KeyError, TypeError, ValueError):
            change = None
        stamp = row.get("closeTime")
        asof = (datetime.fromtimestamp(stamp / 1000, timezone.utc)
                if isinstance(stamp, (int, float)) and stamp > 0 else datetime.now(timezone.utc))
        found[symbol] = (price * rate, change, asof)

    rows = _binance_rows(get, [f"{symbol}EUR" for symbol in symbols])
    for symbol in symbols:
        if row := rows.get(f"{symbol}EUR"):
            keep(symbol, row, 1.0)
    rest = [symbol for symbol in symbols if symbol not in found]
    if rest:
        try:
            rate = usd_eur() if callable(usd_eur) else usd_eur
        except Exception:
            rate = None
        if _positive(rate):
            rows = _binance_rows(get, [f"{symbol}USDT" for symbol in rest])
            for symbol in rest:
                if row := rows.get(f"{symbol}USDT"):
                    keep(symbol, row, float(rate))
    return found


def crypto_spot(symbols, usd_eur=None, get=None) -> dict[str, tuple[float, float | None, datetime]]:
    """{symbole: (prix en euros, variation sur 24 h en %, heure UTC du prix)} en temps réel.

    Coinbase d'abord (deux requêtes par cryptomonnaie, `WORKERS` à la fois) ; Binance pour toutes celles qu'il n'a pas
    données, en un seul lot. `usd_eur` : combien vaut un dollar en euros (un nombre, ou une fonction), pour les
    paires en USDT de Binance. Les pièces stables sont ignorées. Une cryptomonnaie introuvable chez les deux manque
    simplement ; tout en panne : dictionnaire vide, jamais d'exception."""
    get = get or _http_get
    wanted = list(dict.fromkeys(s.upper() for s in symbols if s and s.upper() not in STABLE))
    if not wanted:
        return {}
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        answers = list(pool.map(lambda symbol: _coinbase_one(get, symbol), wanted))
    found = {symbol: answer for symbol, answer in zip(wanted, answers) if answer}
    rest = [symbol for symbol in wanted if symbol not in found]
    if rest:
        try:
            found.update(_binance(get, rest, usd_eur))
        except Exception:
            pass
    return found


KEEP_CHANGE = 1800  # secondes : au-delà, une variation sur 24 h qu'on n'a pas pu rafraîchir ne veut plus rien dire
_last_changes: dict[str, tuple[float, float]] = {}  # symbole → (heure, variation sur 24 h)


def over_24h(quotes: list, spot=crypto_spot, clock=time.monotonic) -> list:
    """Les cryptomonnaies du bandeau (« BTC-USD ») avec leur variation sur 24 h, celle de la page Crypto : ce marché ne
    ferme jamais, et Yahoo compte depuis minuit (le même bitcoin pouvait monter ici et baisser là). Si la réponse manque une
    fois, la variation connue sert encore une demi-heure : sinon le chiffre sauterait d'une méthode à l'autre."""
    pairs = {quote.symbol: quote.symbol.removesuffix("-USD") for quote in quotes if quote.group == "Crypto" and quote.symbol.endswith("-USD")}
    try:
        found = spot(tuple(pairs.values())) if pairs else {}
    except Exception:  # la variation connue, sinon celle de Yahoo
        found = {}
    now = clock()
    for symbol, coin in pairs.items():
        if coin in found and found[coin][1] is not None and found[coin][1] > -100:
            _last_changes[symbol] = (now, found[coin][1])
    changes = {symbol: _last_changes[symbol][1] for symbol in pairs
               if symbol in _last_changes and now - _last_changes[symbol][0] < KEEP_CHANGE}
    return [replace(quote, previous=quote.last / (1 + changes[quote.symbol] / 100)) if quote.symbol in changes else quote
            for quote in quotes]


# --- Actions américaines : Finnhub ------------------------------------------------------------------------

class Limiter:
    """Un limiteur de débit en mémoire : au plus `per_minute` jetons sur 60 secondes glissantes, pour tous les visiteurs
    (un seul processus : c'est le cas du site). `take(n)` donne jusqu'à n jetons, sans jamais attendre."""

    def __init__(self, per_minute: int = FINNHUB_PER_MINUTE, clock=time.monotonic):
        self.per_minute, self._clock = per_minute, clock
        self._stamps: deque[float] = deque()
        self._lock = threading.Lock()

    def take(self, wanted: int = 1) -> int:
        """Le nombre de requêtes (entre 0 et `wanted`) qu'on peut faire maintenant ; elles sont comptées."""
        with self._lock:
            now = self._clock()
            while self._stamps and now - self._stamps[0] >= 60:
                self._stamps.popleft()
            granted = max(0, min(wanted, self.per_minute - len(self._stamps)))
            self._stamps.extend([now] * granted)
            return granted

    def block(self) -> None:
        """Finnhub a refusé (429) : plus aucune requête avant que la minute passe."""
        with self._lock:
            now = self._clock()
            self._stamps.extend([now] * max(0, self.per_minute - len(self._stamps)))


FINNHUB_LIMITER = Limiter()
# AAPL, JPM… : ni point (« RY.TO »), ni ^ (indice), ni = (devise), ni - (« BRK-B », « BTC-USD »)
_US_STOCK = re.compile(r"[A-Z]{1,5}")


def is_us_stock(symbol: str) -> bool:
    return _US_STOCK.fullmatch(symbol or "") is not None


def finnhub_quotes(symbols, key: str | None, get=None, limiter: Limiter | None = None
                   ) -> dict[str, tuple[float, float, datetime]]:
    """{symbole: (dernier prix, clôture de la veille, heure UTC du dernier échange)} d'après Finnhub.

    Sans clé, rien n'est demandé. Au plus `FINNHUB_MAX_SYMBOLS` symboles, `WORKERS` requêtes en parallèle, et jamais
    plus que ne l'autorise le limiteur. Un symbole sans prix (Finnhub répond alors des zéros), une erreur ou un
    refus : il manque, les autres restent."""
    if not key:
        return {}
    get = get or _http_get
    limiter = limiter or FINNHUB_LIMITER
    wanted = list(dict.fromkeys(s for s in symbols if is_us_stock(s)))[:FINNHUB_MAX_SYMBOLS]
    wanted = wanted[:limiter.take(len(wanted))]
    if not wanted:
        return {}

    def one(symbol: str):
        try:
            response = get(FINNHUB, params={"symbol": symbol, "token": key}, timeout=TIMEOUT)
            if response.status_code == 429:
                limiter.block()
                return None
            response.raise_for_status()
            data = response.json()
            last, previous, stamp = _positive(data.get("c")), _positive(data.get("pc")), data.get("t")
            if last is None or previous is None or isinstance(stamp, bool) or not isinstance(stamp, (int, float)) \
                    or stamp <= 0:
                return None
            return last, previous, datetime.fromtimestamp(stamp, timezone.utc)
        except Exception:  # réseau, clé refusée, format inattendu : cette action garde son cours de Yahoo
            return None

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        answers = list(pool.map(one, wanted))
    return {symbol: answer for symbol, answer in zip(wanted, answers) if answer}


def _with_finnhub_price(quote: Quote, last: float, previous: float, asof: datetime) -> Quote:
    """Le cours avec le prix temps réel de Finnhub : dernier cours, veille, heure, et dernier point de l'historique."""
    history = quote.history.copy()
    day = asof.astimezone(ZoneInfo("America/New_York")).date()
    if len(history) and hasattr(history.index[-1], "date"):
        last_day = history.index[-1].date()
        if day < last_day:  # un échange plus ancien que l'historique de Yahoo : on ne remplace rien
            return quote
        if day == last_day:
            history.iloc[-1] = last
        else:  # Yahoo n'a pas encore la séance du jour
            index = history.index
            history.loc[pd.Timestamp(day, tz=index.tz) if index.tz is not None else pd.Timestamp(day)] = last
    return replace(quote, last=last, previous=previous, history=history, asof=asof, live=True)


def apply_finnhub(quotes: list[Quote], key: str | None, get=None, limiter: Limiter | None = None) -> list[Quote]:
    """Les cours de Yahoo des actions américaines remplacés par ceux de Finnhub (temps réel : `live`, `asof`, veille =
    clôture donnée par Finnhub). Les autres cours, et tous si la clé manque ou si Finnhub ne répond pas, ne changent
    pas."""
    if not key:
        return quotes
    fresh = finnhub_quotes([q.symbol for q in quotes], key, get, limiter)
    if not fresh:
        return quotes
    # le garde-fou compare au cours de Yahoo : un prix de Finnhub à plus de 25 % de lui (sans variation qui l'explique)
    # est écarté, et l'action garde son cours de Yahoo
    return [sanity(_with_finnhub_price(q, *fresh[q.symbol]), q) if q.symbol in fresh else q for q in quotes]
