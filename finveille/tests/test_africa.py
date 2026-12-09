"""Les bourses africaines (core/africa.py) : lecture des pages et du JSON, rands, tri et sources en panne."""

import json
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from core import africa
from core.africa import (COUNTRIES, CSE_ACTIONS_URL, CSE_INDICES_URL, CSE_INTERMEDIATE, CSE_STOCKS, NGX_STOCKS, NGX_URL,
                         BRVM_URL, NSE_URL, WEIGHTS, YAHOO_INDICES, YAHOO_STOCKS, _cse_ca_bundle, fetch_africa,
                         from_cents, members, parse_brvm, parse_cse, parse_ngx, parse_nse_kenya)
from core.market import Quote

FIXTURES = Path(__file__).parent / "fixtures"
DAY = date(2026, 11, 27)


def read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


@pytest.fixture
def ngx_rows():
    return json.loads(read("ngx_equities.json"))


@pytest.fixture
def brvm_html():
    return read("brvm_cours.html")


@pytest.fixture
def nse_html():
    return read("nse_kenya.html")


@pytest.fixture
def cse_actions():
    return read("cse_actions.html")


@pytest.fixture
def cse_indices():
    return read("cse_indices.html")


def by_symbol(quotes):
    return {q.symbol: q for q in quotes}


# --- Lagos ---------------------------------------------------------------------------------------------

def test_parse_ngx_garde_les_valeurs_suivies(ngx_rows):
    quotes = parse_ngx(ngx_rows)
    assert {q.symbol for q in quotes} == {f"NGX:{code}" for code in NGX_STOCKS}  # ABBEYBANK et ABCTRANS écartées
    assert all(q.group == "Nigeria" and q.unit == "%" for q in quotes)


def test_parse_ngx_nom_et_variation(ngx_rows):
    raw = next(r for r in ngx_rows if r["Symbol"] == "DANGCEM")
    quote = by_symbol(parse_ngx(ngx_rows))["NGX:DANGCEM"]
    assert quote.name == "Dangote Cement"
    assert quote.last == raw["ClosePrice"] and quote.previous == raw["PrevClosingPrice"]
    assert quote.change == pytest.approx((raw["ClosePrice"] / raw["PrevClosingPrice"] - 1) * 100)
    assert quote.change == pytest.approx(raw["CalculateChangePercent"], abs=0.01)
    assert by_symbol(parse_ngx(ngx_rows))["NGX:NESTLE"].name == "Nestlé Nigeria"


def test_parse_ngx_historique_de_deux_jours(ngx_rows):
    quote = by_symbol(parse_ngx(ngx_rows))["NGX:GTCO"]
    assert list(quote.history.index) == [pd.Timestamp("2026-11-26"), pd.Timestamp("2026-11-27")]
    assert list(quote.history) == [quote.previous, quote.last]


def test_parse_ngx_ignore_une_ligne_illisible():
    rows = [
        {"Symbol": "UBA", "ClosePrice": 0.0, "PrevClosingPrice": 30.0, "TradeDate": "2026-11-27T00:00:00"},
        {"Symbol": "GTCO", "ClosePrice": None, "PrevClosingPrice": 90.0, "TradeDate": "2026-11-27T00:00:00"},
        {"Symbol": "MTNN", "ClosePrice": "abc", "PrevClosingPrice": 90.0},
        {"Symbol": "NESTLE", "PrevClosingPrice": 90.0},
        "n'importe quoi",
        {"Symbol": "ZENITHBANK", "ClosePrice": 60.0, "PrevClosingPrice": 55.0, "TradeDate": "pas une date"},
    ]
    quotes = parse_ngx(rows)
    assert [q.symbol for q in quotes] == ["NGX:ZENITHBANK"]  # la date illisible ne fait pas perdre la ligne
    assert parse_ngx({"pas": "une liste"}) == []


# --- BRVM ----------------------------------------------------------------------------------------------

def test_parse_brvm_indices(brvm_html):
    indices, _ = parse_brvm(brvm_html, DAY)
    found = by_symbol(indices)
    assert list(found) == ["BRVM:BRVM-C", "BRVM:BRVM-30", "BRVM:BRVM-PRES"]
    assert [q.name for q in indices] == ["BRVM Composite", "BRVM 30", "BRVM Prestige"]
    assert all(q.group == "BRVM" for q in indices)
    composite = found["BRVM:BRVM-C"]
    assert composite.last == 453.34
    assert composite.change == pytest.approx(-0.05)  # « -0,05% »
    assert found["BRVM:BRVM-30"].change == pytest.approx(0.06)
    assert found["BRVM:BRVM-PRES"].change == pytest.approx(-0.81)


def test_parse_brvm_actions_nombres_et_variation(brvm_html):
    _, stocks = parse_brvm(brvm_html, DAY)
    found = by_symbol(stocks)
    bank = found["BRVM:BOABF"]  # clôture « 7 310 », variation « 7,50 » : la veille se déduit (6 800)
    assert bank.last == 7310.0
    assert bank.previous == pytest.approx(6800.0, abs=1)
    assert bank.change == pytest.approx(7.50, abs=0.005)
    servair = found["BRVM:ABJC"]  # variation « -7,34 » sur la page
    assert servair.last == 2400.0
    assert servair.change == pytest.approx(-7.34, abs=0.005)
    assert servair.previous == pytest.approx(2590.0, abs=1)
    assert found["BRVM:UNLC"].change == 0.0  # « 38 850 », variation « 0,00 »
    assert all(q.unit == "%" for q in stocks)


def test_parse_brvm_sonatel_variation_de_la_page(brvm_html):
    sonatel = by_symbol(parse_brvm(brvm_html, DAY)[1])["BRVM:SNTS"]
    assert sonatel.last == 3575.0
    assert sonatel.change == pytest.approx(-3.12, abs=0.005)


def test_parse_brvm_sans_variation_lisible_on_prend_la_colonne_veille(brvm_html):
    abimee = brvm_html.replace('<span class="text-bad">-3,12</span>', '<span class="text-bad">n/d</span>')
    sonatel = by_symbol(parse_brvm(abimee, DAY)[1])["BRVM:SNTS"]
    assert (sonatel.previous, sonatel.last) == (3515.0, 3575.0)


def test_parse_brvm_pays_avec_accents(brvm_html):
    _, stocks = parse_brvm(brvm_html, DAY)
    found = by_symbol(stocks)
    assert found["BRVM:SNTS"].group == "Sénégal"  # Sonatel est au Sénégal
    assert found["BRVM:SNTS"].name == "Sonatel"
    assert found["BRVM:ORAC"].group == "Côte d'Ivoire"
    assert found["BRVM:ORAC"].name == "Orange Côte d'Ivoire"
    assert found["BRVM:SIVC"].group == "Côte d'Ivoire"  # « COTE D’IVOIRE » avec l'apostrophe typographique
    assert found["BRVM:BOABF"].group == "Burkina Faso"
    assert found["BRVM:BICB"].group == "Bénin"
    assert found["BRVM:TTLS"].group == "Sénégal"
    assert found["BRVM:ETIT"].group == "Togo"
    assert found["BRVM:ETIT"].name == "Ecobank Transnational"
    assert {q.group for q in stocks} <= set(COUNTRIES)


def test_parse_brvm_nom_sans_pays_en_casse_de_titre(brvm_html):
    found = by_symbol(parse_brvm(brvm_html, DAY)[1])
    assert found["BRVM:ABJC"].name == "Servair Abidjan"
    assert found["BRVM:UNLC"].name == "Unilever"
    # le pays est retiré de la fin du nom, les petits mots restent en bas de casse
    assert found["BRVM:BICB"].name == "Banque Internationale pour l’Industrie et le Commerce du"
    assert found["BRVM:BICB"].group == "Bénin"


def test_parse_brvm_ignore_les_lignes_de_classement(brvm_html):
    """Les tableaux « plus fortes hausses / baisses » ont des lignes à trois colonnes (ORAC, SNTS…) : pas des actions."""
    _, stocks = parse_brvm(brvm_html, DAY)
    assert len([q for q in stocks if q.symbol == "BRVM:SNTS"]) == 1
    assert by_symbol(stocks)["BRVM:SNTS"].last == 3575.0


def test_parse_brvm_historique_et_jour(brvm_html):
    stocks = parse_brvm(brvm_html, DAY)[1]
    quote = stocks[0]
    assert list(quote.history.index) == [pd.Timestamp("2026-11-26"), pd.Timestamp("2026-11-27")]
    assert list(quote.history) == [quote.previous, quote.last]


def test_parse_brvm_ligne_illisible_ignoree(brvm_html):
    abimee = brvm_html.replace('<td class="text-right">3 575</td><td class="text-right"><span class="text-bad">-3,12',
                               '<td class="text-right">-</td><td class="text-right"><span class="text-bad">-3,12')
    assert abimee != brvm_html
    _, stocks = parse_brvm(abimee, DAY)
    assert "BRVM:SNTS" not in by_symbol(stocks)
    assert "BRVM:ORAC" in by_symbol(stocks)
    assert parse_brvm("<html>rien</html>", DAY) == ([], [])
    assert parse_brvm("", DAY) == ([], [])


# --- Nairobi -------------------------------------------------------------------------------------------

def test_parse_nse_kenya_previous_est_valeur_moins_variation(nse_html):
    quotes = by_symbol(parse_nse_kenya(nse_html, DAY))
    assert list(quotes) == ["NSE:ASI", "NSE:N20", "NSE:N25"]
    asi = quotes["NSE:ASI"]
    assert asi.name == "NSE All Share" and asi.group == "Kenya"
    assert asi.last == 232.57 and asi.previous == pytest.approx(232.57 + 1.42)
    assert asi.change < 0


def test_parse_nse_kenya_nombre_a_virgule_de_milliers(nse_html):
    n20 = by_symbol(parse_nse_kenya(nse_html, DAY))["NSE:N20"]
    assert n20.name == "NSE 20"
    assert n20.last == 4103.55
    assert n20.previous == pytest.approx(4103.55 - 11.63)
    assert n20.change > 0
    n25 = by_symbol(parse_nse_kenya(nse_html, DAY))["NSE:N25"]
    assert n25.last == 6585.75 and n25.previous == pytest.approx(6585.75 + 37.65)


def test_parse_nse_kenya_historique_et_page_vide(nse_html):
    quote = parse_nse_kenya(nse_html, DAY)[0]
    assert list(quote.history.index) == [pd.Timestamp("2026-11-26"), pd.Timestamp("2026-11-27")]
    assert parse_nse_kenya("<html></html>", DAY) == []


# --- Casablanca ----------------------------------------------------------------------------------------

def cse_page(market: dict) -> str:
    """Une page de Casablanca factice : le JSON des réglages Drupal, avec cette clé `live_market`."""
    return ('<html><script type="application/json" data-drupal-selector="drupal-settings-json">'
            + json.dumps({"path": {"baseUrl": "/"}, "live_market": market}) + "</script></html>")


def cse_row(symbol, last, reference, name="SOCIETE TEST"):
    return {"symbol": symbol, "emetteur": {"fr": name}, "dernierCours": last, "reference": reference}


def test_parse_cse_actions_de_la_page(cse_actions, cse_indices):
    _, stocks = parse_cse(cse_actions, cse_indices, DAY)
    assert len(stocks) >= 80
    found = by_symbol(stocks)
    assert all(q.symbol.startswith("CSE:") and q.group == "Maroc" and q.unit == "%" for q in stocks)
    assert len(found) == len(stocks)  # pas de doublon
    atw = found["CSE:ATW"]
    assert atw.name == "Attijariwafa Bank"
    assert (atw.last, atw.previous) == (675.0, 671.0)
    assert atw.change == pytest.approx(0.60, abs=0.005)
    # le nom d'usage des grandes valeurs, celui de la page pour les autres
    assert found["CSE:IAM"].name == "Maroc Telecom"
    assert found["CSE:MSA"].name == "Marsa Maroc"
    assert found["CSE:ALM"].name == "Aluminium du Maroc"  # les espaces doubles de la page sont rognés
    assert found["CSE:MNG"].change == pytest.approx(4.12, abs=0.005)


def test_parse_cse_historique_et_date_de_la_seance(cse_actions, cse_indices):
    indices, stocks = parse_cse(cse_actions, cse_indices, date(2020, 1, 1))
    for quote in (stocks[0], indices[0]):  # la date est celle de la page (session.timestamp), pas `today`
        assert list(quote.history.index) == [pd.Timestamp("2026-12-08"), pd.Timestamp("2026-12-09")]
        assert list(quote.history) == [quote.previous, quote.last]


def test_parse_cse_les_plus_grosses_d_abord(cse_actions, cse_indices):
    _, stocks = parse_cse(cse_actions, cse_indices, DAY)
    assert [q.symbol for q in stocks[:4]] == ["CSE:MNG", "CSE:ATW", "CSE:IAM", "CSE:MSA"]


def test_parse_cse_indices_principaux(cse_actions, cse_indices):
    indices, _ = parse_cse(cse_actions, cse_indices, DAY)
    found = by_symbol(indices)
    assert list(found) == ["CSE:MASI", "CSE:MSI20", "CSE:ESGI", "CSE:MASIMS"]  # le MASI en tête
    assert found["CSE:MASI"].name == "MASI" and found["CSE:MSI20"].name == "MASI 20"
    assert found["CSE:MASIMS"].name == "MASI Mid and Small Cap"  # l'espace final de la page est rogné
    assert all(q.group == "Maroc" for q in indices)
    masi = found["CSE:MASI"]
    assert masi.last == pytest.approx(16683.9453)
    assert masi.change == pytest.approx(0.4683161281, abs=1e-6)  # « previous_close » vaut 0 : déduit de la variation
    assert masi.previous == pytest.approx(16683.9453 / (1 + 0.4683161281 / 100))


def test_parse_cse_valeur_sans_cours_ou_illisible():
    page = cse_page({"actions": [
        cse_row("AAA", None, None),  # ni cours ni référence : ignorée
        cse_row("BBB", 0, 0),
        cse_row("CCC", None, 50.0),  # non cotée ce jour : cours = veille = référence
        cse_row(" DDD ", 12.0, 10.0),  # espaces à rogner
        cse_row("DDD", 99.0, 90.0),  # doublon : ignoré
        cse_row("EEE", "abc", 5.0),
        cse_row("", 1.0, 1.0),
        "pas une ligne",
    ]})
    _, stocks = parse_cse(page, "", DAY)
    found = by_symbol(stocks)
    assert set(found) == {"CSE:CCC", "CSE:DDD", "CSE:EEE"}
    assert (found["CSE:CCC"].last, found["CSE:CCC"].previous, found["CSE:CCC"].change) == (50.0, 50.0, 0.0)
    assert (found["CSE:DDD"].last, found["CSE:DDD"].previous) == (12.0, 10.0)
    assert found["CSE:EEE"].last == found["CSE:EEE"].previous == 5.0
    assert found["CSE:DDD"].name == "Societe Test"
    assert list(found["CSE:DDD"].history.index)[-1] == pd.Timestamp(DAY)  # pas de session lisible : le jour donné


def test_parse_cse_indice_sans_variation_et_doublon():
    page = cse_page({"indices": {"principaux": [
        {"code": "MASI", "value": 100.0, "previous_close": 0, "change_pct": 1.0, "label": {"fr": "MASI"}},
        {"code": "MASI", "value": 5.0, "change_pct": 1.0},
        {"code": "SANS", "value": 200.0, "previous_close": 190.0, "label": {"fr": " Indice  sans variation "}},
        {"code": "ZERO", "value": 0, "change_pct": 1.0},
        {"code": "TOUT", "value": 10.0},
        "n'importe quoi"], "all": [{"code": "AUTRE", "value": 1.0, "change_pct": 1.0}]}})
    indices, _ = parse_cse("", page, DAY)
    found = by_symbol(indices)
    assert list(found) == ["CSE:MASI", "CSE:SANS", "CSE:TOUT"]  # « principaux » seulement, dédoublonnés
    assert found["CSE:MASI"].previous == pytest.approx(100 / 1.01)
    assert (found["CSE:SANS"].previous, found["CSE:SANS"].name) == (190.0, "Indice sans variation")
    assert found["CSE:TOUT"].previous == 10.0 and found["CSE:TOUT"].name == "TOUT"


def test_parse_cse_json_absent_ou_inattendu():
    assert parse_cse("", "", DAY) == ([], [])
    assert parse_cse("<html>maintenance</html>", None, DAY) == ([], [])
    assert parse_cse('<script type="application/json" data-drupal-selector="drupal-settings-json">{abîmé</script>',
                     "<html></html>", DAY) == ([], [])
    for market in ({}, {"actions": "rien", "indices": []}, {"actions": [None, 3], "indices": {"principaux": "x"}}):
        assert parse_cse(cse_page(market), cse_page(market), DAY) == ([], [])
    assert parse_cse(cse_page({"actions": {"ATW": 1}}), cse_page({"session": "x"}), DAY) == ([], [])


def test_cse_ca_bundle_certifi_et_intermediaire():
    path = _cse_ca_bundle()
    content = Path(path).read_text(encoding="utf-8")
    assert "BEGIN CERTIFICATE" in content
    assert CSE_INTERMEDIATE.read_text(encoding="utf-8").strip() in content
    assert content.count("BEGIN CERTIFICATE") > 100  # le magasin de certifi en entier, pas seulement l'intermédiaire
    assert _cse_ca_bundle() == path  # créé une seule fois


def test_cse_ca_bundle_recree_le_fichier_disparu():
    path = Path(_cse_ca_bundle())
    path.unlink()
    again = Path(_cse_ca_bundle())
    assert again.is_file() and "BEGIN CERTIFICATE" in again.read_text(encoding="utf-8")


# --- Rands ---------------------------------------------------------------------------------------------

def make_quote(symbol, last=10000.0, previous=9900.0, group="Afrique du Sud", name=None):
    index = pd.to_datetime(["2026-11-25", "2026-11-26", "2026-11-27"])
    return Quote(symbol, name or symbol, group, "%", last, previous, pd.Series([9800.0, previous, last], index=index))


def test_from_cents_divise_par_cent():
    quote = from_cents(make_quote("NPN.JO", last=123456.0, previous=120000.0))
    assert quote.last == pytest.approx(1234.56) and quote.previous == pytest.approx(1200.0)
    assert list(quote.history) == pytest.approx([98.0, 1200.0, 1234.56])
    assert quote.history.index[-1] == pd.Timestamp("2026-11-27")
    assert quote.change == pytest.approx((123456 / 120000 - 1) * 100)  # la variation en % ne change pas


def test_from_cents_ne_modifie_pas_l_original():
    original = make_quote("NPN.JO")
    from_cents(original)
    assert original.last == 10000.0 and original.history.iloc[-1] == 10000.0


# --- fetch_africa --------------------------------------------------------------------------------------

class Reponse:
    def __init__(self, text="", status=200, data=None):
        self.text, self.status_code, self._data = text, status, data
        self.encoding = None

    def json(self):
        if self._data is None:
            raise ValueError("pas du JSON")
        return self._data


def fake_get(ngx_rows, brvm_html, nse_html, fails=(), calls=None):
    """Un `get` factice : les pages des fixtures, ou une exception pour les adresses de `fails`."""
    pages = {NGX_URL: Reponse(data=ngx_rows), BRVM_URL: Reponse(text=brvm_html), NSE_URL: Reponse(text=nse_html),
             CSE_ACTIONS_URL: Reponse(text=read("cse_actions.html")),
             CSE_INDICES_URL: Reponse(text=read("cse_indices.html"))}

    def get(url, **kwargs):
        if calls is not None:
            calls.append((url, kwargs))
        if url in fails:
            raise ConnectionError(f"{url} injoignable")
        return pages[url]
    return get


def fake_fetch(watchlist):
    """Un `fetch` factice : un cours pour chaque symbole demandé ; les actions .JO sont en cents."""
    quotes = []
    for symbol, name, group, unit in watchlist:
        level = 50000.0 if symbol.endswith(".JO") and not symbol.startswith("^") else 1000.0
        quotes.append(make_quote(symbol, last=level * 1.01, previous=level, group=group, name=name))
    return quotes


def test_fetch_africa_assemble_les_cinq_sources(ngx_rows, brvm_html, nse_html):
    indices, stocks = fetch_africa(fake_fetch, fake_get(ngx_rows, brvm_html, nse_html), DAY)
    assert {q.symbol for q in indices} == {
        "^J203.JO", "^J200.JO", "^CASE30", "BRVM:BRVM-C", "BRVM:BRVM-30", "BRVM:BRVM-PRES",
        "NSE:ASI", "NSE:N20", "NSE:N25", "CSE:MASI", "CSE:MSI20", "CSE:ESGI", "CSE:MASIMS"}
    symbols = {q.symbol for q in stocks}
    assert {s for s, *_ in YAHOO_STOCKS} <= symbols
    assert {f"NGX:{code}" for code in NGX_STOCKS} <= symbols
    assert {"BRVM:SNTS", "BRVM:ORAC", "CSE:ATW", "CSE:IAM"} <= symbols
    assert len([s for s in symbols if s.startswith("CSE:")]) >= 80


def test_fetch_africa_casablanca_verifie_avec_l_intermediaire(ngx_rows, brvm_html, nse_html):
    appels = []
    fetch_africa(fake_fetch, fake_get(ngx_rows, brvm_html, nse_html, calls=appels), DAY)
    cse = [kwargs for url, kwargs in appels if url in (CSE_ACTIONS_URL, CSE_INDICES_URL)]
    assert len(cse) == 2
    for kwargs in cse:
        assert kwargs["verify"] is not True and Path(kwargs["verify"]).is_file()
        content = Path(kwargs["verify"]).read_text(encoding="utf-8")
        assert CSE_INTERMEDIATE.read_text(encoding="utf-8").strip() in content and "BEGIN CERTIFICATE" in content
    assert all("verify" not in kwargs for url, kwargs in appels if url not in (CSE_ACTIONS_URL, CSE_INDICES_URL))


def test_fetch_africa_actions_de_johannesburg_en_rands(ngx_rows, brvm_html, nse_html):
    indices, stocks = fetch_africa(fake_fetch, fake_get(ngx_rows, brvm_html, nse_html), DAY)
    naspers, cib = by_symbol(stocks)["NPN.JO"], by_symbol(stocks)["COMI.CA"]
    assert naspers.last == pytest.approx(505.0) and naspers.previous == pytest.approx(500.0)  # 50 500 cents
    assert naspers.history.iloc[-1] == pytest.approx(505.0)
    assert cib.last == pytest.approx(1010.0)  # Le Caire n'est pas en cents
    assert by_symbol(indices)["^J203.JO"].last == pytest.approx(1010.0)  # ni les indices de Johannesburg


def test_fetch_africa_appelle_yahoo_une_fois_avec_la_liste(ngx_rows, brvm_html, nse_html):
    demandes = []

    def fetch(watchlist):
        demandes.append(list(watchlist))
        return fake_fetch(watchlist)

    fetch_africa(fetch, fake_get(ngx_rows, brvm_html, nse_html), DAY)
    assert demandes == [YAHOO_INDICES + YAHOO_STOCKS]


def test_fetch_africa_une_source_en_panne_les_autres_restent(ngx_rows, brvm_html, nse_html):
    for url, perdu in ((BRVM_URL, "BRVM:"), (NGX_URL, "NGX:"), (NSE_URL, "NSE:")):
        indices, stocks = fetch_africa(fake_fetch, fake_get(ngx_rows, brvm_html, nse_html, fails={url}), DAY)
        found = [q.symbol for q in indices + stocks]
        assert not any(s.startswith(perdu) for s in found)
        for gardee in {"BRVM:", "NGX:", "NSE:", "CSE:"} - {perdu}:
            assert any(s.startswith(gardee) for s in found), (url, gardee)
        assert "NPN.JO" in found


def test_fetch_africa_casablanca_en_panne_les_autres_restent(ngx_rows, brvm_html, nse_html):
    for fails in ({CSE_ACTIONS_URL, CSE_INDICES_URL}, {CSE_ACTIONS_URL}, {CSE_INDICES_URL}):
        indices, stocks = fetch_africa(fake_fetch, fake_get(ngx_rows, brvm_html, nse_html, fails=fails), DAY)
        found = [q.symbol for q in indices + stocks]
        for gardee in ("BRVM:", "NGX:", "NSE:"):
            assert any(s.startswith(gardee) for s in found), (fails, gardee)
        assert "NPN.JO" in found
        assert any(q.symbol.startswith("CSE:") for q in indices) == (CSE_INDICES_URL not in fails)  # une page à la fois
        assert any(q.symbol.startswith("CSE:") for q in stocks) == (CSE_ACTIONS_URL not in fails)
    get = fake_get(ngx_rows, brvm_html, nse_html)  # un statut HTTP ≠ 200 : les pages sont omises de la même façon
    indices, stocks = fetch_africa(fake_fetch, lambda url, **kw: Reponse(status=503) if "casablanca" in url
                                   else get(url, **kw), DAY)
    assert not any(q.symbol.startswith("CSE:") for q in indices + stocks)
    assert "NGX:DANGCEM" in {q.symbol for q in stocks}


def test_fetch_africa_toutes_les_sources_web_en_panne(ngx_rows, brvm_html, nse_html):
    get = fake_get(ngx_rows, brvm_html, nse_html, fails={NGX_URL, BRVM_URL, NSE_URL, CSE_ACTIONS_URL, CSE_INDICES_URL})
    indices, stocks = fetch_africa(fake_fetch, get, DAY)
    assert {q.symbol for q in indices} == {s for s, *_ in YAHOO_INDICES}
    assert {q.symbol for q in stocks} == {s for s, *_ in YAHOO_STOCKS}


def test_fetch_africa_yahoo_en_panne(ngx_rows, brvm_html, nse_html):
    def fetch(watchlist):
        raise RuntimeError("Yahoo ne répond pas")

    indices, stocks = fetch_africa(fetch, fake_get(ngx_rows, brvm_html, nse_html), DAY)
    assert {q.symbol for q in indices} == {"BRVM:BRVM-C", "BRVM:BRVM-30", "BRVM:BRVM-PRES", "NSE:ASI", "NSE:N20",
                                           "NSE:N25", "CSE:MASI", "CSE:MSI20", "CSE:ESGI", "CSE:MASIMS"}
    assert all(q.symbol.startswith(("NGX:", "BRVM:", "CSE:")) for q in stocks)


def test_fetch_africa_statut_http_ou_format_inattendu(ngx_rows, brvm_html, nse_html):
    get = fake_get(ngx_rows, brvm_html, nse_html)
    pages = {NGX_URL: Reponse(data={"erreur": "pas une liste"}), BRVM_URL: Reponse(status=503, text=brvm_html),
             NSE_URL: Reponse(text="<html>page de maintenance</html>"),
             CSE_ACTIONS_URL: Reponse(text="<html>page de maintenance</html>"), CSE_INDICES_URL: Reponse(text="")}
    indices, stocks = fetch_africa(fake_fetch, lambda url, **kw: pages[url], DAY)
    assert {q.symbol for q in indices} == {s for s, *_ in YAHOO_INDICES}
    assert not any(q.symbol.startswith(("NGX:", "BRVM:", "CSE:")) for q in stocks)
    # une page non JSON pour Lagos : omise aussi
    pages[NGX_URL] = Reponse(text="<html>pas du json</html>")
    assert not any(q.symbol.startswith("NGX:") for q in fetch_africa(fake_fetch, lambda url, **kw: pages[url], DAY)[1])
    assert get  # le get complet reste utilisable (garde l'usage de la fabrique)


def test_fetch_africa_user_agent_et_delai(ngx_rows, brvm_html, nse_html):
    appels = []
    fetch_africa(fake_fetch, fake_get(ngx_rows, brvm_html, nse_html, calls=appels), DAY)
    assert {url for url, _ in appels} == {NGX_URL, BRVM_URL, NSE_URL, CSE_ACTIONS_URL, CSE_INDICES_URL}
    for _, kwargs in appels:
        assert kwargs["timeout"] == 15
        assert kwargs["headers"]["User-Agent"] == "Mozilla/5.0 (FinVeille)"


def test_fetch_africa_trie_par_pays_puis_capitalisation(ngx_rows, brvm_html, nse_html):
    indices, stocks = fetch_africa(fake_fetch, fake_get(ngx_rows, brvm_html, nse_html), DAY)
    ranks = [COUNTRIES.index(q.group) for q in stocks]
    assert ranks == sorted(ranks)
    assert stocks[0].symbol == "PRX.JO"  # Prosus, 110 milliards : la plus haute de la première place
    for country in COUNTRIES:
        weights = [WEIGHTS.get(q.symbol, 0.5) for q in stocks if q.group == country]
        assert weights == sorted(weights, reverse=True), country
    assert [q.group for q in stocks if q.group == "Nigeria"][0] == "Nigeria"
    # les indices : Johannesburg, Le Caire, Casablanca, la BRVM, Nairobi
    assert [q.group for q in indices] == ["Afrique du Sud", "Afrique du Sud", "Égypte", "Maroc", "Maroc", "Maroc",
                                          "Maroc", "BRVM", "BRVM", "BRVM", "Kenya", "Kenya", "Kenya"]
    maroc = [q.symbol for q in stocks if q.group == "Maroc"]
    assert maroc[:8] == [f"CSE:{code}" for code in ("MNG", "ATW", "IAM", "MSA", "BCP", "BOA", "LHM", "TQM")]


def test_fetch_africa_valeurs_get_et_fetch_par_defaut(monkeypatch, ngx_rows, brvm_html, nse_html):
    monkeypatch.setattr(africa, "fetch_quotes", fake_fetch)
    monkeypatch.setattr(africa.requests, "get", fake_get(ngx_rows, brvm_html, nse_html))
    indices, stocks = fetch_africa(today=DAY)
    assert "NPN.JO" in {q.symbol for q in stocks} and "NSE:ASI" in {q.symbol for q in indices}


# --- Constantes ----------------------------------------------------------------------------------------

def test_countries_et_groupes_des_listes():
    assert COUNTRIES[:6] == ("Afrique du Sud", "Égypte", "Maroc", "Nigeria", "Côte d'Ivoire", "Sénégal")
    assert COUNTRIES[-1] == "Kenya"
    assert {group for *_, group, _ in YAHOO_INDICES + YAHOO_STOCKS} == {"Afrique du Sud", "Égypte"}
    assert len(YAHOO_INDICES) == 3 and len(YAHOO_STOCKS) == 19 and len(NGX_STOCKS) == 11


def test_members_et_poids():
    known = members()
    assert known["NPN.JO"] == ("Naspers", "Afrique du Sud")
    assert known["COMI.CA"] == ("CIB", "Égypte")
    assert known["NGX:DANGCEM"] == ("Dangote Cement", "Nigeria")
    assert known["BRVM:SNTS"] == ("Sonatel", "Sénégal")
    assert known["BRVM:ONTBF"] == ("Onatel", "Burkina Faso")
    assert known["CSE:ATW"] == ("Attijariwafa Bank", "Maroc")
    assert known["CSE:IAM"] == ("Maroc Telecom", "Maroc")
    assert {f"CSE:{code}" for code in CSE_STOCKS} <= set(known) and len(CSE_STOCKS) >= 15
    assert [WEIGHTS[f"CSE:{code}"] for code in ("MNG", "ATW", "IAM", "MSA", "BCP", "BOA", "LHM", "TQM")] == [
        15, 14.5, 7.8, 5.8, 5, 4.2, 3.7, 3.7]
    assert set(WEIGHTS) <= set(known)  # chaque poids est celui d'une action connue
    assert all(country in COUNTRIES for _, country in known.values())
