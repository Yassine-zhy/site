"""La fraîcheur des cours : champs `asof` et `live`, garde-fou, pause de Yahoo après un 429, légende « temps réel »."""

import json
import logging
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest
import streamlit as st

import theme
import ui
from core import africa, capacity, crypto, market, realtime
from core.market import Quote, YahooPaused, sanity

NOW = datetime(2026, 12, 10, 15, 45, tzinfo=timezone.utc)  # jeudi 10 décembre 2026, 16 h 45 à Paris
DAYS = pd.date_range(end="2026-12-10", periods=6, freq="D", tz="Europe/Paris")


def quote(symbol="MC.PA", last=100.0, previous=99.0, group="France", **extra):
    history = pd.Series([95.0, 96.0, 97.0, 98.0, previous, last], index=DAYS, dtype=float)
    return Quote(symbol, symbol, group, "%", last, previous, history, **extra)


# --- Quote ---------------------------------------------------------------------------------------------

def test_quote_reste_construisible_avec_les_anciens_arguments():
    history = pd.Series([1.0, 2.0], index=DAYS[:2])
    old = Quote("^FCHI", "CAC 40", "Europe", "%", 2.0, 1.0, history)  # sept arguments positionnels, comme avant
    assert old.asof is None and old.live is False and old.change == 100.0
    assert Quote("X", "X", "g", "%", 2.0, 1.0, history, asof=NOW, live=True).live


# --- Le garde-fou --------------------------------------------------------------------------------------

@pytest.mark.parametrize("last", [0.0, -3.0, float("nan"), float("inf")])
def test_un_cours_nul_negatif_ou_non_numerique_est_rejete(last, capsys):
    old = quote(last=100.0)
    assert sanity(quote(last=last), old) is old
    assert "cours rejeté : MC.PA 100.0 ->" in capsys.readouterr().out


def test_sans_cours_connu_un_cours_valide_passe_un_invalide_disparait(capsys):
    fresh = quote(last=100.0)
    assert sanity(fresh, None) is fresh
    assert sanity(quote(last=0.0), None) is None
    assert "cours rejeté : MC.PA None -> 0.0" in capsys.readouterr().out


def test_un_ecart_de_moins_de_25_pour_cent_est_accepte():
    fresh = quote(last=124.0, previous=123.0)
    assert sanity(fresh, quote(last=100.0)) is fresh
    assert sanity(quote(last=76.0, previous=75.5), quote(last=100.0)) is not None


def test_un_ecart_de_plus_de_25_pour_cent_sans_variation_annoncee_est_rejete(capsys):
    old = quote(last=100.0)
    assert sanity(quote(last=130.0, previous=129.0), old) is old
    assert sanity(quote(last=70.0, previous=70.5), old) is old
    assert capsys.readouterr().out.count("cours rejeté") == 2


def test_une_vraie_chute_annoncee_par_la_source_est_acceptee():
    crash = quote(last=65.0, previous=100.0)  # −35 % annoncés, −35 % par rapport au dernier cours connu
    assert sanity(crash, quote(last=100.0)) is crash


def test_l_erreur_d_unite_cents_contre_rands_est_rejetee(capsys):
    """Naspers : 1 850 rands connus, puis Yahoo envoie 185 000 (cents, ZAc) avec une veille elle aussi en cents."""
    old = quote("NPN.JO", 1850.0, 1840.0, "Afrique du Sud")
    wrong = quote("NPN.JO", 185000.0, 184000.0, "Afrique du Sud")
    assert sanity(wrong, old) is old
    assert sanity(africa.from_cents(wrong), old).last == 1850.0 and sanity(wrong, old).last == 1850.0
    assert "cours rejeté : NPN.JO 1850.0 -> 185000.0" in capsys.readouterr().out
    assert sanity(quote("NPN.JO", 1870.0, 1850.0, "Afrique du Sud"), old).last == 1870.0  # un cours normal passe


def test_une_crypto_tolere_40_pour_cent():
    old = quote("BTC-USD", 100.0, 99.0, "Crypto")
    assert sanity(quote("BTC-USD", 135.0, 134.0, "Crypto"), old).last == 135.0  # 35 % : ok pour une crypto
    assert sanity(quote("BTC-USD", 145.0, 144.0, "Crypto"), old) is old  # 45 % : non
    assert sanity(quote("MC.PA", 135.0, 134.0), quote(last=100.0)).last == 100.0  # 35 % : trop pour une action


def test_sane_quotes_garde_l_ancien_et_retire_ce_qui_n_a_rien_de_connu(capsys):
    known = [quote("A", 100.0), quote("B", 50.0)]
    new = [quote("A", 300.0, 299.0), quote("B", 51.0, 50.0), quote("C", 0.0), quote("D", 10.0)]
    kept = market.sane_quotes(new, known)
    assert [(q.symbol, q.last) for q in kept] == [("A", 100.0), ("B", 51.0), ("D", 10.0)]


def test_le_garde_fou_s_applique_aux_cryptomonnaies(capsys):
    rows = json.loads((Path(__file__).parent / "fixtures" / "coingecko_markets.json").read_text())
    coins = crypto.parse_markets(rows)
    btc = coins[0]
    jump = crypto.sanity_coin(replace(btc, price=btc.price * 3, change_24h=0.5), btc)
    assert jump is btc and f"cours rejeté : {btc.symbol} {btc.price} ->" in capsys.readouterr().out
    assert crypto.sanity_coin(btc, None) is btc and crypto.sane_coins(coins, coins) == coins


# --- La pause de Yahoo après un 429 ---------------------------------------------------------------------

def test_un_429_suspend_yahoo_deux_minutes(monkeypatch):
    called = []

    def download(*args, **kwargs):
        called.append(args)
        raise RuntimeError("429 Client Error: Too Many Requests")

    monkeypatch.setattr(market.yf, "download", download)
    with pytest.raises(YahooPaused):
        market.fetch_quotes([("MC.PA", "LVMH", "France", "%")])
    assert market.yahoo_paused() and len(called) == 1
    for _ in range(3):  # pendant la pause, Yahoo n'est plus interrogé
        with pytest.raises(YahooPaused):
            market.fetch_quotes([("MC.PA", "LVMH", "France", "%")])
        with pytest.raises(YahooPaused):
            market.price_history("MC.PA")
    assert len(called) == 1


def test_la_pause_dure_deux_minutes_exactement():
    market.pause_yahoo(now=1000.0)
    assert market.yahoo_paused(now=1119.9) and not market.yahoo_paused(now=1120.0)
    market.pause_yahoo(seconds=10, now=1000.0)  # une pause plus courte ne raccourcit pas la première
    assert market.yahoo_paused(now=1100.0)


def test_une_exception_de_yfinance_pour_la_limite_est_reconnue(monkeypatch):
    from yfinance.exceptions import YFRateLimitError

    def history(*args, **kwargs):
        raise YFRateLimitError()

    monkeypatch.setattr(market.yf, "Ticker", lambda symbol: type("T", (), {"history": history})())
    with pytest.raises(YahooPaused):
        market.price_history("MC.PA")
    assert market.yahoo_paused()


def test_le_journal_de_yfinance_declenche_la_pause():
    """yf.download n'a pas d'exception pour un symbole refusé : il l'écrit seulement dans son journal."""
    logging.getLogger("yfinance").error("['MC.PA']: YFRateLimitError('Too Many Requests. Rate limited.')")
    assert market.yahoo_paused()


def test_une_autre_erreur_ne_suspend_pas_yahoo(monkeypatch):
    def download(*args, **kwargs):
        raise OSError("réseau coupé")

    monkeypatch.setattr(market.yf, "download", download)
    with pytest.raises(OSError):
        market.fetch_quotes([("MC.PA", "LVMH", "France", "%")])
    assert not market.yahoo_paused()


def test_pendant_la_pause_le_site_sert_le_dernier_cours_connu(monkeypatch):
    monkeypatch.setattr(ui, "LAST_GOOD", capacity.Memory())
    monkeypatch.setattr(ui, "UNKNOWN", capacity.Memory())
    ui.LAST_GOOD.put("quotes|()", ["dernier cours"])
    market.pause_yahoo()

    def fetch():
        raise YahooPaused("pause")
    assert ui._resilient("quotes", fetch, empty=[]) == ["dernier cours"]
    assert ui._resilient("quotes2", fetch, empty=[]) == [] and ui.UNKNOWN.get("quotes2|()") is None  # rien retenu


# --- asof : les sources qui donnent l'heure --------------------------------------------------------------

def test_yahoo_donne_l_heure_du_cours_officiel_et_celle_du_dernier_cours_horaire():
    base = Quote("^FCHI", "CAC 40", "Europe", "%", 8130.54, 8205.37,
                 pd.Series([8177.89, 8205.37, 8130.54], index=pd.date_range("2026-11-04", periods=3, freq="D",
                                                                            tz="Europe/Paris")))
    when = pd.Timestamp("2026-11-06 18:05", tz="Europe/Paris")
    official = market.apply_official(base, {"regularMarketPrice": 8139.0, "regularMarketTime": when,
                                            "exchangeTimezoneName": "Europe/Paris"})
    assert official.asof == datetime(2026, 11, 6, 17, 5, tzinfo=timezone.utc) and not official.live

    daily = pd.concat({"MC.PA": pd.DataFrame({"Close": [100.0, float("nan")]},
                                             index=pd.to_datetime(["2026-12-09", "2026-12-10"]))}, axis=1)
    bars = pd.concat({"MC.PA": pd.DataFrame({"Close": [101.0, 102.5]}, index=pd.DatetimeIndex(
        ["2026-12-10 15:00", "2026-12-10 16:00"], tz="Europe/Paris"))}, axis=1)
    filled = market.fill_last_closes(daily, ["MC.PA"], hourly=lambda symbols: bars)
    assert filled.attrs["asof"]["MC.PA"] == datetime(2026, 12, 10, 15, 0, tzinfo=timezone.utc)


def test_fetch_quotes_range_l_heure_dans_le_cours(monkeypatch):
    daily = pd.concat({"MC.PA": pd.DataFrame({"Close": [100.0, 101.0, float("nan")]},
                                             index=pd.to_datetime(["2026-12-08", "2026-12-09", "2026-12-10"]))}, axis=1)
    bars = pd.concat({"MC.PA": pd.DataFrame({"Close": [102.5]}, index=pd.DatetimeIndex(["2026-12-10 16:00"],
                                                                                     tz="Europe/Paris"))}, axis=1)
    monkeypatch.setattr(market.yf, "download", lambda symbols, **kw: bars if kw.get("interval") == "60m" else daily)
    (found,) = market.fetch_quotes([("MC.PA", "LVMH", "France", "%")])
    assert found.last == 102.5 and found.asof == datetime(2026, 12, 10, 15, 0, tzinfo=timezone.utc)


def test_les_bourses_africaines_ont_la_cloture_de_la_seance():
    # Lagos clôture à 14 h 30 (heure du Nigeria, UTC+1) : 13 h 30 UTC
    rows = [{"Symbol": "DANGCEM", "ClosePrice": 500.0, "PrevClosingPrice": 490.0, "TradeDate": "2026-11-27T00:00:00"}]
    (dangote,) = africa.parse_ngx(rows)
    assert dangote.asof == datetime(2026, 11, 27, 13, 30, tzinfo=timezone.utc)
    # un jour de séance pas encore terminé : l'heure n'est pas connue
    today = date(2026, 11, 26)   # un jeudi : avec la date du jour, ce test échouait le week-end
    assert africa.session_close("BRVM:SNTS", today, now=datetime.combine(today, datetime.min.time(),
                                                                        tzinfo=timezone.utc)) is None
    # BRVM un dimanche : la dernière séance est celle du vendredi, clôturée à 15 h 30
    sunday = date(2026, 11, 29)
    assert africa.session_close("BRVM:SNTS", sunday, now=NOW + timedelta(days=30)) == datetime(
        2026, 11, 27, 15, 30, tzinfo=timezone.utc)
    assert africa.session_close("NPN.JO", sunday) is None  # une valeur de Yahoo : pas dans cette liste


# --- La crypto en temps réel ---------------------------------------------------------------------------

@pytest.fixture
def coins():
    rows = json.loads((Path(__file__).parent / "fixtures" / "coingecko_markets.json").read_text())
    return crypto.parse_markets(rows)


def test_les_coins_gardent_l_horodatage_de_coingecko(coins):
    assert coins[0].asof == datetime(2026, 10, 10, 13, 40, 56, tzinfo=timezone.utc) and not coins[0].live


def test_le_prix_temps_reel_remplace_le_prix_et_la_variation_mais_pas_le_reste(coins):
    btc = coins[0]
    stamp = datetime(2026, 12, 10, 15, 44, tzinfo=timezone.utc)
    merged = crypto.with_spot(coins, {"BTC": (btc.price * 1.01, 3.21, stamp)})
    assert merged[0].price == pytest.approx(btc.price * 1.01) and merged[0].change_24h == 3.21
    assert merged[0].live and merged[0].asof == stamp
    assert (merged[0].market_cap, merged[0].rank, merged[0].image) == (btc.market_cap, btc.rank, btc.image)
    assert merged[1:] == coins[1:] and not merged[1].live  # les autres n'ont pas de prix temps réel


def test_un_prix_temps_reel_absurde_laisse_celui_de_la_liste(coins, capsys):
    btc = coins[0]
    merged = crypto.with_spot(coins, {"BTC": (btc.price * 4, 0.1, NOW)})
    assert merged[0] is btc and "cours rejeté : BTC" in capsys.readouterr().out


def test_load_crypto_branche_le_temps_reel(monkeypatch, coins):
    st.cache_data.clear()
    monkeypatch.setattr(ui, "LAST_GOOD", capacity.Memory())
    monkeypatch.setattr(ui, "UNKNOWN", capacity.Memory())
    monkeypatch.setattr(crypto, "fetch_markets", lambda count=20: coins)
    monkeypatch.setattr(crypto, "fetch_global", lambda: {"market_cap": 1.0})
    asked = []

    def spot(symbols, usd_eur=None, get=None):
        asked.append(tuple(symbols))
        return {"BTC": (coins[0].price * 1.02, 1.5, NOW)}
    monkeypatch.setattr(realtime, "crypto_spot", spot)
    loaded, overview = ui.load_crypto()
    assert loaded[0].live and loaded[0].change_24h == 1.5 and overview == {"market_cap": 1.0}
    assert asked and "BTC" in asked[0]
    # le temps réel en panne : la liste garde ses prix (live faux)
    st.cache_data.clear()
    monkeypatch.setattr(realtime, "crypto_spot", lambda *a, **k: {})
    ui.LAST_GOOD.clear()
    again, _ = ui.load_crypto()
    assert not again[0].live and again[0].price == coins[0].price


def test_les_ttl_de_rafraichissement():
    """Les durées de cache : 60 s les cours, 2 min le monde et le CAC 40 (Yahoo limite le nombre d'appels), 5 min l'Afrique, 20 s le prix crypto."""
    import inspect
    source = inspect.getsource(ui)
    for func, ttl in [("_quotes", 60), ("_world", 120), ("_cac40", 120), ("_africa", 300), ("_crypto_spot", 20)]:
        assert f"@st.cache_data(ttl={ttl}," in source.split(f"def {func}(")[0].rsplit("\n\n\n", 1)[-1], func


# --- freshness ------------------------------------------------------------------------------------------

def test_freshness_temps_reel():
    assert theme.freshness(quote(asof=NOW - timedelta(seconds=8), live=True), NOW) == "temps réel"
    assert theme.freshness(quote(live=True), NOW) == "temps réel"  # source en temps réel sans heure


def test_freshness_un_prix_temps_reel_trop_vieux_n_est_plus_temps_reel():
    assert theme.freshness(quote(asof=NOW - timedelta(minutes=30), live=True), NOW) == "à 16:15"
    # Finnhub, marché américain fermé : le dernier échange date de la veille au soir
    yesterday = datetime(2026, 12, 9, 21, 0, tzinfo=timezone.utc)
    assert theme.freshness(quote(asof=yesterday, live=True), NOW) == "clôture du 9 déc."


def test_freshness_heure_du_dernier_cours_en_heure_de_paris():
    assert theme.freshness(quote(asof=datetime(2026, 12, 10, 14, 42, tzinfo=timezone.utc)), NOW) == "à 15:42"
    assert theme.freshness(quote(asof=datetime(2026, 12, 10, 14, 42)), NOW) == "à 15:42"  # sans fuseau : UTC


def test_freshness_cloture_d_un_autre_jour():
    assert theme.freshness(quote(asof=datetime(2026, 12, 9, 16, 30, tzinfo=timezone.utc)), NOW) == "clôture du 9 déc."
    assert theme.freshness(quote(asof=datetime(2026, 7, 1, 16, 30, tzinfo=timezone.utc)), NOW) == "clôture du 1 juil."


def test_freshness_sans_heure_on_lit_la_date_de_l_historique():
    assert theme.freshness(quote(), NOW) == "différé 15 min"  # le dernier point est celui du jour (10 déc.)
    old = quote()
    old.history.index = old.history.index - pd.Timedelta(days=2)  # dernier point : mardi 8 décembre
    assert theme.freshness(old, NOW) == "clôture du 8 déc."


def test_freshness_accepte_un_objet_sans_asof_ni_live():
    class Bare:
        pass
    assert theme.freshness(Bare(), NOW) == "différé 15 min"


def test_la_legende_des_cours():
    assert theme.quotes_note(True) == ("Cours : temps réel pour la crypto et les actions américaines, différés "
                                       "d'environ 15 min pour les autres places.")
    without = theme.quotes_note(False)
    assert "actions américaines" not in without and "temps réel pour la crypto" in without
