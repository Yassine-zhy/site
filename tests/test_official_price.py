"""Le dernier cours des indices racontés corrigé par le cours officiel de Yahoo (core.market.apply_official)."""

import pandas as pd

from core import market
from core.market import Quote

DAYS = pd.date_range("2026-11-03", periods=4, freq="D", tz="Europe/Paris")  # 3 → 6 novembre


def cac(closes):
    series = pd.Series(closes, index=DAYS[: len(closes)], dtype=float)
    return Quote("^FCHI", "CAC 40", "Indices", "%", float(series.iloc[-1]), float(series.iloc[-2]), series)


def meta(price, when):
    return {"regularMarketPrice": price, "regularMarketTime": pd.Timestamp(when, tz="Europe/Paris"),
            "exchangeTimezoneName": "Europe/Paris"}


def test_une_cloture_du_jour_fausse_est_remplacee_par_le_cours_officiel():
    """Vendredi 6 novembre 2026 : Yahoo donnait 8 130,54 (−0,91 %) au lieu de 8 139,00 (−0,81 %)."""
    quote = market.apply_official(cac([8020.31, 8177.89, 8205.37, 8130.54]), meta(8139.0, "2026-11-06 18:05"))
    assert quote.last == 8139.0 and quote.previous == 8205.37 and round(quote.change, 2) == -0.81
    assert quote.history.iloc[-1] == 8139.0 and len(quote.history) == 4


def test_une_seance_du_jour_absente_est_ajoutee():
    quote = market.apply_official(cac([8020.31, 8177.89, 8205.37]), meta(8139.0, "2026-11-06 18:05"))
    assert quote.last == 8139.0 and quote.previous == 8205.37
    assert quote.history.index[-1].date().isoformat() == "2026-11-06" and len(quote.history) == 4


def test_un_cours_officiel_plus_ancien_ou_invraisemblable_est_ignore():
    base = cac([8020.31, 8177.89, 8205.37, 8130.54])
    assert market.apply_official(base, meta(8100.0, "2026-11-05 18:05")) is base  # séance plus ancienne
    assert market.apply_official(base, meta(1.0, "2026-11-06 18:05")) is base  # écart de plus de 15 %
    assert market.apply_official(base, None) is base and market.apply_official(base, {}) is base


def test_l_heure_en_secondes_de_l_api_brute_est_comprise():
    when = int(pd.Timestamp("2026-11-06 18:05", tz="Europe/Paris").timestamp())
    quote = market.apply_official(cac([8020.31, 8177.89, 8205.37, 8130.54]),
                                  {"regularMarketPrice": 8139.0, "regularMarketTime": when,
                                   "exchangeTimezoneName": "Europe/Paris"})
    assert quote.last == 8139.0


def test_seuls_les_indices_racontes_sont_corriges_et_une_panne_ne_change_rien():
    other = Quote("^GDAXI", "DAX", "Indices", "%", 100.0, 99.0, pd.Series([99.0, 100.0], index=DAYS[2:]))
    asked = []

    def fetch(symbol):
        asked.append(symbol)
        raise OSError("réseau coupé")

    quotes = [cac([8205.37, 8130.54]), other]
    assert market.with_official_prices(quotes, fetch=fetch) == quotes and asked == ["^FCHI"]
    fixed = market.with_official_prices(quotes, fetch=lambda symbol: meta(8139.0, "2026-11-06 18:05"))
    assert fixed[0].last == 8139.0 and fixed[1] is other


def test_une_cloture_vide_au_milieu_est_completee():
    """23 décembre 2026 : Yahoo laisse vide la clôture du 22 ; la variation du jour partait du 21 (−2,6 % au lieu de +2,1 %)."""
    days = pd.to_datetime(["2026-12-18", "2026-12-19", "2026-12-21", "2026-12-22", "2026-12-23"])
    daily = pd.DataFrame({("NVDA", "Close"): [141.22, None, 141.44, None, 137.76],
                          ("BTC-USD", "Close"): [1.0, 2.0, 3.0, 4.0, 5.0]}, index=days)
    bars = pd.DataFrame({("NVDA", "Close"): [135.05, 134.91, 137.76]},
                        index=pd.to_datetime(["2026-12-22 19:30", "2026-12-22 20:30", "2026-12-23 17:30"]).tz_localize("UTC"))
    asked = []
    filled = market.fill_last_closes(daily.copy(), ["NVDA", "BTC-USD"], hourly=lambda s: asked.append(s) or bars)
    assert asked == [["NVDA"]]
    assert filled["NVDA"]["Close"].dropna().tolist() == [141.22, 141.44, 134.91, 137.76]  # le samedi reste vide
    assert "asof" not in filled.attrs  # l'heure de la veille n'est pas celle du dernier cours
    history = daily["NVDA"].tz_localize("America/New_York")
    assert market.fill_history(history, "NVDA", hourly=lambda s: bars)["Close"].dropna().tolist() == [141.22, 141.44, 134.91, 137.76]


def test_la_veille_officielle_d_un_grand_indice():
    closes = pd.Series([7349.16, 7315.88, 7345.9], index=pd.to_datetime(["2026-12-21", "2026-12-22", "2026-12-23"]))
    quote = Quote("^GSPC", "S&P 500", "Indices", "%", 7345.9, 7315.88, closes)
    official = {"regularMarketPrice": 7345.92, "regularMarketTime": pd.Timestamp("2026-12-23 12:50", tz="America/New_York"),
                "exchangeTimezoneName": "America/New_York"}
    fixed = market.apply_official(quote, official | {"previousClose": 7318.07})
    assert fixed.previous == 7318.07 and fixed.history.iloc[-2] == 7318.07
    for other in (7345.92, 7349.16, 7101.0, None):  # la même séance, une autre, ou rien : on garde la nôtre
        assert market.apply_official(quote, official | {"previousClose": other}).previous == 7315.88


def test_la_seance_de_tokyo_n_est_pas_datee_a_new_york():
    """Yahoo date les cours horaires à l'heure de New York : l'ouverture du 23 à Tokyo y porte la date du 22."""
    daily = pd.DataFrame({("^N225", "Close"): [61438.76, None, None]}, index=pd.to_datetime(["2026-12-21", "2026-12-22", "2026-12-23"]))
    stamps = pd.to_datetime(["2026-12-22 15:00", "2026-12-23 09:00", "2026-12-23 15:00"]).tz_localize("Asia/Tokyo")
    bars = pd.DataFrame({("^N225", "Close"): [61232.37, 60310.23, 60252.17]}, index=stamps.tz_convert("America/New_York"))
    filled = market.fill_last_closes(daily, ["^N225"], hourly=lambda s: bars)
    assert filled["^N225"]["Close"].tolist() == [61438.76, 61232.37, 60252.17]


def test_un_jour_que_yahoo_a_supprime_revient():
    """Quand tout le groupe a le trou, la ligne du 22 n'existe pas. Un jour férié, lui, ne revient pas."""
    days = pd.to_datetime(["2026-12-17", "2026-12-21", "2026-12-23"])  # le 18 : « férié », sans cours horaire
    daily = pd.DataFrame({("NVDA", "Close"): [137.77, 141.44, 137.76]}, index=days)
    bars = pd.DataFrame({("NVDA", "Close"): [134.91]}, index=pd.to_datetime(["2026-12-22 20:30"]).tz_localize("UTC"))
    filled = market.fill_last_closes(daily, ["NVDA"], hourly=lambda s: bars)
    assert filled["NVDA"]["Close"].dropna().tolist() == [137.77, 141.44, 134.91, 137.76]
    history = market.fill_history(daily["NVDA"].tz_localize("America/New_York"), "NVDA", hourly=lambda s: bars)
    assert history["Close"].tolist() == [137.77, 141.44, 134.91, 137.76]
