"""Les cours en temps réel (core/realtime.py) : crypto (Coinbase puis Binance) et actions américaines (Finnhub).

Aucun réseau : chaque test donne son propre faux `get`."""

import json
from datetime import datetime, timezone

import pandas as pd
import pytest
import requests

from core import realtime
from core.market import Quote
from core.realtime import Limiter, apply_finnhub, crypto_spot, finnhub_quotes


class Reply:
    """Une réponse HTTP factice."""

    def __init__(self, data=None, status: int = 200):
        self.data, self.status_code = data, status

    def json(self):
        return self.data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


class FakeWeb:
    """Un faux `get` : il enregistre les adresses demandées et répond selon `routes` (préfixe d'adresse → réponse, ou
    fonction (url, params) → réponse) ; une adresse inconnue répond 404."""

    def __init__(self, routes):
        self.routes, self.calls = routes, []

    def __call__(self, url, params=None, timeout=None, **kwargs):
        self.calls.append((url, params))
        for prefix, answer in self.routes.items():
            if url.startswith(prefix):
                result = answer(url, params) if callable(answer) else answer
                if isinstance(result, Exception):
                    raise result
                return result
        return Reply({"message": "NotFound"}, 404)


def coinbase(prices: dict[str, tuple[str, str]]):
    """Les routes de Coinbase pour des cryptomonnaies : {« BTC »: (prix, ouverture sur 24 h)}."""
    def route(url, params):
        symbol = url.split("/products/")[1].split("-")[0]
        if symbol not in prices:
            return Reply({"message": "NotFound"}, 404)
        price, opened = prices[symbol]
        if url.endswith("/ticker"):
            return Reply({"price": price, "time": "2026-12-10T14:41:05.123456789Z"})
        return Reply({"open": opened, "last": price})
    return {realtime.COINBASE: route}


def binance_row(pair: str, last: str, change: str, close_ms: int = 1_781_102_465_000) -> dict:
    return {"symbol": pair, "lastPrice": last, "priceChangePercent": change, "closeTime": close_ms}


def binance(rows: dict[str, dict]):
    """Les routes de Binance : accepte `symbols=[…]` (refus 400 si une paire manque) et `symbol=…`."""
    def route(url, params):
        if "symbols" in params:
            asked = json.loads(params["symbols"])
            if any(pair not in rows for pair in asked):
                return Reply({"code": -1121, "msg": "Invalid symbol."}, 400)
            return Reply([rows[pair] for pair in asked])
        return Reply(rows[params["symbol"]]) if params["symbol"] in rows else Reply({"msg": "Invalid symbol."}, 400)
    return {host: route for host in realtime.BINANCE_HOSTS}


# --- Crypto -------------------------------------------------------------------------------------------

def test_coinbase_donne_le_prix_la_variation_et_l_heure():
    web = FakeWeb(coinbase({"BTC": ("43659.6", "46326.21"), "ETH": ("1500", "1500")}))
    spot = crypto_spot(["btc", "ETH"], get=web)
    price, change, asof = spot["BTC"]
    assert price == 43659.6 and round(change, 2) == -5.76
    assert asof == datetime(2026, 12, 10, 14, 41, 5, 123456, tzinfo=timezone.utc)
    assert spot["ETH"][:2] == (1500.0, 0.0)
    assert not any("binance" in url for url, _ in web.calls)  # Coinbase a tout donné : pas de repli


def test_les_pieces_stables_ne_sont_pas_demandees():
    web = FakeWeb(coinbase({"BTC": ("100", "100")}))
    assert list(crypto_spot(["USDT", "BTC", "usdc"], get=web)) == ["BTC"]
    assert all("USDT" not in url and "USDC" not in url for url, _ in web.calls)
    assert crypto_spot(["USDT"], get=web) == {} and crypto_spot([], get=web) == {}


def test_coinbase_en_panne_binance_prend_le_relais():
    routes = {realtime.COINBASE: OSError("coupé")}
    routes |= binance({"BTCEUR": binance_row("BTCEUR", "43652.32", "-5.927"),
                       "ETHEUR": binance_row("ETHEUR", "1500.5", "1.25")})
    web = FakeWeb(routes)
    spot = crypto_spot(["BTC", "ETH"], get=web)
    assert spot["BTC"][0] == 43652.32 and spot["BTC"][1] == -5.927 and spot["ETH"][1] == 1.25
    assert spot["BTC"][2] == datetime.fromtimestamp(1_781_102_465, timezone.utc)
    sent = [params for url, params in web.calls if "binance" in url]
    assert json.loads(sent[0]["symbols"]) == ["BTCEUR", "ETHEUR"]  # un seul lot


def test_binance_mele_a_coinbase_une_paire_manquante_et_l_usdt_converti():
    """Coinbase n'a pas ZZZ ; Binance non plus en euros (lot refusé, chaque paire est redemandée), mais en USDT."""
    routes = coinbase({"BTC": ("100", "100")})
    routes |= binance({"ZZZUSDT": binance_row("ZZZUSDT", "10", "2.5")})
    web = FakeWeb(routes)
    spot = crypto_spot(["BTC", "ZZZ"], usd_eur=lambda: 0.9, get=web)
    assert spot["BTC"][0] == 100.0 and spot["ZZZ"][0] == pytest.approx(9.0) and spot["ZZZ"][1] == 2.5
    assert crypto_spot(["BTC", "ZZZ"], usd_eur=None, get=web).keys() == {"BTC"}  # sans taux, pas de conversion


def test_binance_la_premiere_adresse_refusee_la_seconde_sert():
    refused = Reply({"code": 0, "msg": "Service unavailable from a restricted location"}, 451)
    rows = {"BTCEUR": binance_row("BTCEUR", "43000", "1")}
    routes = {realtime.BINANCE_HOSTS[0]: refused, realtime.BINANCE_HOSTS[1]: lambda url, params: Reply(
        [rows[pair] for pair in json.loads(params["symbols"])])}
    web = FakeWeb({realtime.COINBASE: OSError("coupé")} | routes)
    assert crypto_spot(["BTC"], get=web)["BTC"][0] == 43000.0


def test_tout_en_panne_ne_donne_rien_sans_erreur():
    web = FakeWeb({realtime.COINBASE: OSError("coupé"), "https://api.binance.com": OSError("coupé"),
                   "https://data-api.binance.vision": Reply({}, 500)})
    assert crypto_spot(["BTC", "ETH"], usd_eur=0.9, get=web) == {}


def test_une_reponse_illisible_ou_a_zero_est_ignoree():
    web = FakeWeb({realtime.COINBASE: Reply({"price": "0", "time": "?"})})
    assert crypto_spot(["BTC"], get=web) == {}  # Coinbase : prix nul ; Binance : 404 de la fausse route


# --- Finnhub ------------------------------------------------------------------------------------------

DAYS = pd.date_range("2026-12-07", periods=4, freq="D", tz="America/New_York")  # lundi 7 → jeudi 10
STAMP = int(datetime(2026, 12, 10, 19, 59, 58, tzinfo=timezone.utc).timestamp())


def quote(symbol="AAPL", last=100.0, previous=99.0, days=DAYS):
    history = pd.Series([95.0, 97.0, previous, last][-len(days):], index=days[-4:], dtype=float)
    return Quote(symbol, symbol, "États-Unis", "%", last, previous, history)


def finnhub(prices: dict[str, dict]):
    def route(url, params):
        assert params["token"] == "clé-secrète"
        return Reply(prices[params["symbol"]]) if params["symbol"] in prices else Reply({"c": 0, "pc": 0, "t": 0})
    return {realtime.FINNHUB: route}


def test_sans_cle_finnhub_n_est_pas_appele():
    web = FakeWeb({realtime.FINNHUB: Reply({"c": 1, "pc": 1, "t": STAMP})})
    quotes = [quote()]
    assert finnhub_quotes(["AAPL"], None, get=web) == {} and finnhub_quotes(["AAPL"], "", get=web) == {}
    assert apply_finnhub(quotes, None, get=web) is quotes and web.calls == []


def test_avec_cle_le_cours_temps_reel_remplace_celui_de_yahoo():
    web = FakeWeb(finnhub({"AAPL": {"c": 105.5, "pc": 100.0, "t": STAMP}}))
    result = apply_finnhub([quote("AAPL", 100.0, 99.0), quote("MC.PA"), quote("^GSPC")], "clé-secrète", get=web,
                           limiter=Limiter())
    aapl = result[0]
    assert (aapl.last, aapl.previous, aapl.live) == (105.5, 100.0, True)
    assert aapl.asof == datetime.fromtimestamp(STAMP, timezone.utc)
    assert round(aapl.change, 2) == 5.5 and aapl.history.iloc[-1] == 105.5 and len(aapl.history) == 4
    assert not result[1].live and not result[2].live and result[1].asof is None  # ni « MC.PA » ni « ^GSPC »
    assert [params["symbol"] for _, params in web.calls] == ["AAPL"]


def test_une_seance_du_jour_absente_de_yahoo_est_ajoutee_a_l_historique():
    old_days = pd.date_range("2026-12-06", periods=4, freq="D", tz="America/New_York")  # jusqu'au 9
    web = FakeWeb(finnhub({"AAPL": {"c": 105.5, "pc": 100.0, "t": STAMP}}))
    aapl = apply_finnhub([quote("AAPL", 100.0, 99.0, old_days)], "clé-secrète", get=web, limiter=Limiter())[0]
    assert len(aapl.history) == 5 and aapl.history.iloc[-1] == 105.5
    assert aapl.history.index[-1].date().isoformat() == "2026-12-10"


def test_seules_les_actions_americaines_sont_demandees_et_au_plus_30():
    letters = "BCDEFGHIJKLMNOPQRSTUVWXYZ"
    symbols = ["AAPL", "RY.TO", "^DJI", "EURUSD=X", "BTC-USD", "BRK-B", "AAPL"] + [f"A{c}" for c in letters] * 2
    asked = []

    def route(url, params):
        asked.append(params["symbol"])
        return Reply({"c": 10, "pc": 9, "t": STAMP})
    web = FakeWeb({realtime.FINNHUB: route})
    found = finnhub_quotes(symbols, "clé-secrète", get=web, limiter=Limiter(per_minute=100))
    assert len(asked) == len(set(asked)) == 26 and asked[0] == "AAPL"  # 1 + 25 lettres, sans doublon, sans « RY.TO »…
    assert set(found) == set(asked)
    many = [f"{a}{b}" for a in "ABCDEFGH" for b in "ABCDEFGH"]  # 64 symboles valides
    asked.clear()
    assert len(finnhub_quotes(many, "clé-secrète", get=FakeWeb({realtime.FINNHUB: route}), limiter=Limiter(100))) == 30


def test_un_symbole_sans_prix_ou_une_erreur_laisse_les_autres():
    def route(url, params):
        symbol = params["symbol"]
        if symbol == "BAD":
            return Reply({"c": 0, "pc": 0, "t": 0})
        if symbol == "BOOM":
            return OSError("coupé")
        return Reply({"c": 10, "pc": 9, "t": STAMP})
    found = finnhub_quotes(["GOOD", "BAD", "BOOM"], "clé-secrète", get=FakeWeb({realtime.FINNHUB: route}),
                           limiter=Limiter())
    assert list(found) == ["GOOD"]


def test_un_cours_de_finnhub_absurde_est_ecarte_par_le_garde_fou(capsys):
    web = FakeWeb(finnhub({"AAPL": {"c": 10000.0, "pc": 9990.0, "t": STAMP}}))
    result = apply_finnhub([quote("AAPL", 100.0, 99.0)], "clé-secrète", get=web, limiter=Limiter())
    assert result[0].last == 100.0 and not result[0].live
    assert "cours rejeté : AAPL 100.0 -> 10000.0" in capsys.readouterr().out


def test_le_limiteur_garde_le_site_sous_le_quota():
    now = [0.0]
    limiter = Limiter(per_minute=5, clock=lambda: now[0])
    assert limiter.take(3) == 3 and limiter.take(3) == 2 and limiter.take(1) == 0  # 5 par minute, pas un de plus
    now[0] = 59.9
    assert limiter.take(1) == 0
    now[0] = 60.0  # la première minute est écoulée
    assert limiter.take(10) == 5


def test_finnhub_ne_depasse_pas_le_budget_meme_en_plusieurs_lots():
    web = FakeWeb({realtime.FINNHUB: Reply({"c": 10, "pc": 9, "t": STAMP})})
    limiter = Limiter(per_minute=40, clock=lambda: 0.0)
    symbols = [f"{a}{b}" for a in "ABCDEFGH" for b in "ABCDEFGH"]
    first = finnhub_quotes(symbols[:30], "clé-secrète", get=web, limiter=limiter)
    second = finnhub_quotes(symbols[30:60], "clé-secrète", get=web, limiter=limiter)
    assert len(first) == 30 and len(second) == 10 and len(web.calls) == 40


def test_un_429_de_finnhub_bloque_les_requetes_jusqu_a_la_minute_suivante():
    now = [0.0]
    limiter = Limiter(per_minute=50, clock=lambda: now[0])
    web = FakeWeb({realtime.FINNHUB: Reply({"error": "API limit reached"}, 429)})
    assert finnhub_quotes(["AAPL"], "clé-secrète", get=web, limiter=limiter) == {}
    assert limiter.take(1) == 0
    now[0] = 61.0
    assert limiter.take(1) == 1


def test_les_requetes_de_finnhub_sont_au_plus_cinq_a_la_fois():
    import threading
    active, peak, lock = [0], [0], threading.Lock()

    def route(url, params):
        with lock:
            active[0] += 1
            peak[0] = max(peak[0], active[0])
        threading.Event().wait(0.02)
        with lock:
            active[0] -= 1
        return Reply({"c": 10, "pc": 9, "t": STAMP})
    symbols = [f"{a}{b}" for a in "ABCDEFGH" for b in "ABCDEFGH"][:30]
    finnhub_quotes(symbols, "clé-secrète", get=FakeWeb({realtime.FINNHUB: route}), limiter=Limiter(100))
    assert 1 < peak[0] <= realtime.WORKERS


def test_le_reseau_est_coupe_pendant_les_tests():
    """Le conftest remplace l'accès réseau par défaut : sans `get`, tout échoue aussitôt, rien ne sort."""
    assert crypto_spot(["BTC"]) == {} and finnhub_quotes(["AAPL"], "clé", limiter=Limiter()) == {}


def test_le_bitcoin_du_bandeau_a_la_variation_de_la_page_crypto():
    closes = pd.Series([48000.0, 47000.0])
    quotes = [Quote("BTC-USD", "Bitcoin", "Crypto", "%", 47000.0, 48000.0, closes), Quote("GC=F", "Or", "Matières premières", "%", 10.0, 9.0, closes)]
    now = datetime.now(timezone.utc)
    bitcoin, gold = realtime.over_24h(quotes, spot=lambda symbols: {"BTC": (44000.0, 4.0, now)})
    assert bitcoin.change == pytest.approx(4.0) and bitcoin.last == 47000.0
    assert gold is quotes[1]

    def down(symbols):
        raise requests.ConnectionError

    kept = realtime.over_24h(quotes, spot=down)[0]   # Coinbase manque une fois : la variation connue sert encore
    assert kept.change == pytest.approx(4.0)
    later = lambda: realtime.time.monotonic() + realtime.KEEP_CHANGE + 1  # noqa: E731
    assert realtime.over_24h(quotes, spot=down, clock=later) == quotes   # trop vieille : les chiffres de Yahoo
    realtime._last_changes.clear()


def test_la_variation_part_du_prix_d_il_y_a_24_heures_pas_de_l_heure_ronde():
    class Answer:
        def __init__(self, payload): self.payload = payload
        def raise_for_status(self): pass
        def json(self): return self.payload

    def get(url, params=None, timeout=None):
        if url.endswith("/ticker"):
            return Answer({"price": "104", "time": "2026-12-23T20:20:00Z"})
        if url.endswith("/candles"):
            assert params["end"].startswith("2026-12-22T20:20")
            return Answer([[200, 99, 101, 100, 100, 5], [100, 1, 2, 1, 1, 5]])   # la plus récente des bougies
        return Answer({"open": "103.5"})   # les statistiques : un prix pris 40 minutes trop tard

    assert realtime._coinbase_one(get, "BTC")[1] == pytest.approx(4.0)


def test_la_variation_du_marche_crypto_suit_celle_de_ses_pieces():
    from core.crypto import Coin, market_change

    def coin(cap, change):
        return Coin(1, "A", "a", "", 1.0, cap, 0.0, change, None, None, None, [])

    assert market_change([coin(110.0, 10.0), coin(100.0, 0.0)]) == pytest.approx(5.0)
    assert market_change([coin(110.0, None), coin(100.0, None)]) is None and market_change([]) is None
