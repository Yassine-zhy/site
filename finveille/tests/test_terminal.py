"""La page « Terminal » : le poste de marché et sa carte des marchés (données factices, aucun réseau)."""

import html
import json
import math
import random
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

import terminal_panels as panels
import ui
from conftest import make_article
from core import crypto, market
from test_app import HISTORY, app  # noqa: F401  (la fixture qui monte le site complet avec des données factices)

STATIC = Path(__file__).parent.parent / "static" / "fv3d"
CODES = ["Moniteur", "Carte des marchés", "Secteurs", "Mouvements", "Graphique", "Dépêches", "Indices monde", "Devises", "Afrique",
         "Crypto"]


def africa_stocks():
    return [
        market.Quote(symbol, name, country, "%", 100.0 + n, 100.0 + n * (1 - 0.01 * (n - 2)), HISTORY)
        for n, (symbol, name, country) in enumerate(
            [
                ("NPN.JO", "Naspers", "Afrique du Sud"),
                ("NGX:MTNN", "MTN Nigeria", "Nigeria"),
                ("BRVM:SNTS", "Sonatel", "Sénégal"),
                ("CSE:IAM", "Maroc Telecom", "Maroc"),
            ]
        )
    ]


def page_html(app_test) -> str:
    return " ".join(element.value for element in app_test.get("html"))


def map_json(text: str) -> dict:
    found = re.search(r'<div class="fv-mm" data-mm="([^"]*)"', text)
    assert found, "la carte des marchés n'est pas dans la page"
    return json.loads(html.unescape(found.group(1)))


def long_history(days=1300, last=100.0):
    """Un historique quotidien à la manière de yfinance : une colonne Close, un index daté."""
    index = pd.bdate_range(end="2026-12-10", periods=days, tz="America/New_York")
    return pd.DataFrame({"Close": [last * (0.6 + 0.4 * n / days) for n in range(days)]}, index=index)


def open_terminal(app_test, monkeypatch, **loaders):
    monkeypatch.setattr(ui, "load_africa", lambda: ([], africa_stocks()))
    monkeypatch.setattr(ui, "load_history", lambda symbol, period: long_history())
    for name, value in loaders.items():
        monkeypatch.setattr(ui, name, value)
    app_test.run()
    app_test.switch_page("views/terminal.py").run()


def test_la_page_terminal_s_affiche_avec_ses_panneaux_et_la_carte(app, monkeypatch):
    open_terminal(app, monkeypatch)
    assert not app.exception
    text = page_html(app)
    for code in CODES:
        assert f'<h2 class="tm-title">{code}</h2>' in text
    assert "FINV›" not in text and "fv-hero-title" in text  # étape 64 : l'en-tête du site, plus la charte d'avant
    assert 'data-obj="console"' in text
    assert 'class="tm-places"' in text and text.count('class="tm-place') >= 8 and 'class="tm-mon"' in text
    data = map_json(text)
    tabs = {tab["id"]: tab for tab in data["tabs"]}
    assert app.get("vega_lite_chart")  # le grand graphique (S&P 500 absent des cours factices : le premier du moniteur)
    assert [tab["id"] for tab in data["tabs"]] == ["monde", "usa", "europe", "canada", "afrique", "crypto"]
    assert [tab["name"] for tab in data["tabs"]] == ["Monde", "États-Unis", "Europe", "Canada", "Afrique", "Crypto"]
    for tab in tabs.values():
        assert tab["bound"] == (6.0 if tab["id"] == "crypto" else 3.0) and 1 <= len(tab["items"]) <= panels.MAP_MAX
        for item in tab["items"]:
            assert {"n", "a", "f", "s", "g", "x", "w", "c", "p", "k"} <= set(item) and item["w"] > 0
            assert item["n"] and item["a"] and item["x"]  # aucune tuile sans libellé
            assert item["a"] and not item["a"].isdigit() and len(item["a"]) <= 10  # jamais de code purement numérique
            assert item["k"].startswith("fiche-crypto?c=" if tab["id"] == "crypto" else "fiche?s=")
    assert {item["g"] for item in tabs["afrique"]["items"]} >= {"Maroc", "Nigeria"}


def test_la_carte_est_dans_un_fragment_qui_se_rafraichit(app, monkeypatch):
    """Elle n'a plus de contexte WebGL à protéger : comme les autres panneaux, elle se rafraîchit chaque minute."""
    source = (Path(__file__).parent.parent / "views" / "terminal.py").read_text(encoding="utf-8")
    assert source.count("@st.fragment(run_every=60)") >= 11
    fragments = dict(re.findall(r"@st.fragment\(run_every=60\)\ndef (\w+)\(\) -> None:\n(.*?)\n\n\n", source, re.S))
    assert "market_map_html" in fragments["map_panel"] and "marketmap.js" in source + panels.MAP_LOADER


def test_la_page_terminal_sans_aucune_source(app, monkeypatch):
    open_terminal(
        app,
        monkeypatch,
        load_world=lambda: [],
        load_cac40=lambda: [],
        load_place=lambda key: (None, []),
        load_quotes=lambda: [],
        load_euro_rates=lambda: {},
        load_crypto=lambda: ([], {}),
        load_articles=lambda keys: ([], ["Aucune source"], datetime.now(timezone.utc)),
    )
    monkeypatch.setattr(ui, "load_africa", lambda: ([], []))
    app.run()
    assert not app.exception
    text = page_html(app)
    assert 'class="fv-mm"' not in text and text.count("— données indisponibles") >= 5
    for code in CODES:
        assert f">{code}<" in text


def test_la_recherche_de_la_barre_de_commande(app, monkeypatch):
    open_terminal(
        app, monkeypatch, search_companies=lambda query: [{"symbol": "SAN.PA", "name": "Sanofi", "exchange": "Paris"}]
    )
    app.text_input(key="tm_query").set_value("sanofi").run()
    assert not app.exception
    text = page_html(app)
    assert 'href="fiche?s=SAN.PA"' in text and 'aria-label="Résultats de la recherche"' in text
    app.text_input(key="tm_query").set_value("bitcoin").run()  # une valeur déjà chargée : trouvée sans réseau
    assert "fiche-crypto?c=bitcoin" in page_html(app)


# --- Les fonctions du module ---------------------------------------------------------------------------------------


def coins_fixture():
    return crypto.parse_markets(json.loads((Path(__file__).parent / "fixtures" / "coingecko_markets.json").read_text()))


def test_market_map_data_groupe_pondere_et_ne_calcule_aucune_couleur():
    coins = coins_fixture()
    cac = [
        market.Quote("MC.PA", "LVMH", "Luxe", "%", 500.0, 490.0, HISTORY),
        market.Quote("BNP.PA", "BNP Paribas", "Finance", "%", 60.0, 61.0, HISTORY),
    ]
    world = [market.Quote("NVDA", "Nvidia", "États-Unis", "%", 140.0, 135.0, HISTORY)]
    data = panels.market_map_data(world, cac, africa_stocks(), coins)
    assert [tab["id"] for tab in data["tabs"]] == ["monde", "europe", "afrique", "crypto"]
    tabs = {tab["id"]: tab for tab in data["tabs"]}
    lvmh = next(item for item in tabs["europe"]["items"] if item["s"] == "MC.PA")
    assert lvmh == {
        "n": "LVMH", "a": "LVMH", "f": "LVMH", "s": "MC.PA", "g": "France", "x": "Paris", "w": 300.0 ** 0.6,
        "c": round((500 / 490 - 1) * 100, 2), "p": "500,00\u00a0€", "k": "fiche?s=MC.PA",
    }  # le CAC 40 est le groupe « France » de l'Europe ; LVMH garde son poids du monde, compressé (puissance 0,6)
    assert [item["g"] for item in tabs["afrique"]["items"]] == ["Afrique du Sud", "Nigeria", "Maroc", "Sénégal"]
    assert tabs["monde"]["items"][0]["w"] == 4400 ** 0.6 and tabs["monde"]["items"][0]["p"] == "140,00\u00a0$"
    crypto_items = tabs["crypto"]["items"]
    assert all(item["g"] == "" and item["w"] > 0 and item["p"].endswith("\u00a0€") for item in crypto_items)
    assert crypto_items[0]["n"] == max(coins, key=lambda c: c.market_cap).name
    assert [item["w"] for item in crypto_items] == sorted((item["w"] for item in crypto_items), reverse=True)
    assert all(item["k"].startswith("fiche-crypto?c=") for item in crypto_items)
    assert all(isinstance(item["c"], float) for tab in data["tabs"] for item in tab["items"])


def quote(symbol, name, group, last=110.0, previous=100.0):
    return market.Quote(symbol, name, group, "%", last, previous, HISTORY)


def test_les_onglets_etats_unis_et_canada_viennent_de_leur_place():
    usa = [quote("AAPL", "Apple", "Technologie"), quote("JPM", "JPMorgan", "Finance")]
    canada = [quote("RY.TO", "Banque Royale", "Finance"), quote("SHOP.TO", "Shopify", "Technologie")]
    data = panels.market_map_data([], [], [], [], usa, canada)
    tabs = {tab["id"]: tab for tab in data["tabs"]}
    assert list(tabs) == ["monde", "usa", "canada"]
    assert [(i["s"], i["g"], i["w"]) for i in tabs["usa"]["items"]] == [("AAPL", "Technologie", 3500.0 ** 0.6),
                                                                        ("JPM", "Finance", 830.0 ** 0.6)]
    assert [i["s"] for i in tabs["canada"]["items"]] == ["SHOP.TO", "RY.TO"]  # les plus lourdes d'abord
    assert tabs["canada"]["items"][1]["p"].endswith("\u00a0CAD")


def test_l_onglet_europe_reunit_le_monde_et_le_cac_40_par_pays_a_la_meme_echelle():
    world = [quote("ASML.AS", "ASML", "Pays-Bas"), quote("MC.PA", "LVMH", "France"),
             quote("NVDA", "Nvidia", "États-Unis"), quote("NESN.SW", "Nestlé", "Suisse")]
    cac = [quote("MC.PA", "LVMH", "Luxe"), quote("SU.PA", "Schneider Electric", "Industrie"),
           quote("RMS.PA", "Hermès", "Luxe")]
    europe = next(tab for tab in panels.market_map_data(world, cac, [], [])["tabs"] if tab["id"] == "europe")
    items = {item["s"]: item for item in europe["items"]}
    assert set(items) == {"ASML.AS", "MC.PA", "NESN.SW", "SU.PA", "RMS.PA"}  # NVDA n'est pas européenne ; LVMH une fois
    assert {symbol: item["g"] for symbol, item in items.items()} == {
        "ASML.AS": "Pays-Bas", "MC.PA": "France", "NESN.SW": "Suisse", "SU.PA": "France", "RMS.PA": "France"}
    # LVMH (300) ne doit écraser ni ASML (300) ni Schneider (7 % du CAC 40, soit 140 milliards de dollars) ; poids compressés
    assert items["MC.PA"]["w"] == 300.0 ** 0.6 and items["ASML.AS"]["w"] == 300.0 ** 0.6
    assert items["SU.PA"]["w"] == (7.0 * panels.CAC_BILLIONS) ** 0.6 and items["RMS.PA"]["w"] == 260.0 ** 0.6
    assert items["SU.PA"]["a"] == "Schneider" and items["NESN.SW"]["p"].endswith("\u00a0CHF")


@pytest.mark.parametrize("name, symbol, expected", [
    ("Samsung", "005930.KS", "Samsung"), ("Toyota", "7203.T", "Toyota"), ("Tencent", "0700.HK", "Tencent"),
    ("LVMH", "MC.PA", "LVMH"), ("Hermès", "RMS.PA", "Hermès"), ("Saudi Aramco", "2222.SR", "Aramco"),
    ("Berkshire Hathaway", "BRK-B", "Berkshire"), ("EssilorLuxottica", "EL.PA", "Essilor"),
    ("Schneider Electric", "SU.PA", "Schneider"), ("TotalEnergies", "TTE.PA", "Total"),
    ("Salesforce", "CRM", "CRM"), ("Hong Kong Exchanges", "0388.HK", "Hong"),
    ("Hon Hai Precision Industry", "2317.TW", "Hon Hai"), ("Bank of China Limited", "3988.HK", "Bank"),
    ("Constantinople-Holdings", "1234.HK", "Constant"), ("MTN Nigeria", "NGX:MTNN", "MTNN"),
])
def test_le_libelle_court_d_une_tuile_n_est_jamais_un_code_numerique(name, symbol, expected):
    label = panels.short_label(name, symbol)
    assert label == expected and not label.isdigit() and len(label) <= 9


def test_market_map_data_ignore_les_valeurs_sans_variation_et_les_sources_vides():
    flat = market.Quote("AIR.PA", "Airbus", "Industrie", "%", 100.0, 0.0, HISTORY)  # sans clôture précédente : 0 %
    broken = market.Quote("SU.PA", "Schneider", "Industrie", "%", float("nan"), 100.0, HISTORY)
    rate = market.Quote("^TNX", "Taux 10 ans", "Taux", "pb", 4.2, 4.1, HISTORY)  # en points de base : pas une action
    data = panels.market_map_data([], [flat, broken, rate], [], [])
    assert [tab["id"] for tab in data["tabs"]] == ["monde", "europe"]  # le CAC 40 nourrit le monde et l'Europe
    assert [item["s"] for item in data["tabs"][1]["items"]] == ["AIR.PA"]
    no_move = crypto.Coin(1, "Zéro", "ZZZ", "", 1.0, 5e9, 1.0, None, None, None, None, [], id="zero")
    assert panels.market_map_data([], [], [], [no_move]) == {"tabs": []}
    assert panels.market_map_data([], [], [], []) == {"tabs": []}
    assert panels.market_map_html({"tabs": []}) == panels.EMPTY


def test_market_map_data_porte_l_heure_et_le_temps_reel_quand_le_cours_les_a():
    plain = market.Quote("MC.PA", "LVMH", "Luxe", "%", 500.0, 490.0, HISTORY)
    stamped = market.Quote("OR.PA", "L'Oréal", "Luxe", "%", 400.0, 395.0, HISTORY)
    stamped.asof, stamped.live = datetime(2026, 12, 7, 14, 42, tzinfo=timezone.utc), True  # 15 h 42 à Paris
    items = {item["s"]: item for item in panels.market_map_data([], [plain, stamped], [], [])["tabs"][0]["items"]}
    assert "t" not in items["MC.PA"] and "l" not in items["MC.PA"]
    assert items["OR.PA"]["t"] == "15:42" and items["OR.PA"]["l"] == 1


def test_la_devise_d_un_cours_suit_sa_place():
    expected = {"MC.PA": "€", "NVDA": "$", "RY.TO": "CAD", "7203.T": "JPY", "NGX:MTNN": "NGN", "BRVM:SNTS": "FCFA"}
    assert {symbol: panels.currency(symbol) for symbol in expected} == expected


def test_le_html_de_la_carte_porte_ses_donnees_en_json_valide():
    data = panels.market_map_data([], [market.Quote("MC.PA", "L'Oréal \"X\"", "Luxe", "%", 5.0, 4.0, HISTORY)], [], [])
    markup = panels.market_map_html(data)
    assert markup.startswith('<div class="fv-mm" data-mm="') and 'role="region"' in markup
    assert map_json(markup) == data


def test_les_depeches_et_les_cours_se_lisent_sans_planter():
    articles = [make_article(f"Titre {n}", source="CNBC", hours_ago=n) for n in range(1, 30)]
    news = panels.news_html(articles)
    assert news.count("<tr>") == panels.NEWS_ROWS + 1 and "Titre 1<" in news and f"Titre {panels.NEWS_ROWS + 1}<" not in news
    assert 'rel="noopener noreferrer"' in news
    assert panels.news_html([]) == panels.EMPTY and panels.indices_html([]) == panels.EMPTY
    assert panels.fx_html([], {}) == panels.EMPTY and panels.crypto_html([]) == panels.EMPTY
    assert panels.africa_html([]) == panels.EMPTY and panels.monitor_html([]) == panels.EMPTY
    assert panels.sectors_html([]) == panels.EMPTY and panels.movers_html([]) == panels.EMPTY
    assert "▲" in panels.delta(1.2) and "▼" in panels.delta(-1.2) and "—" in panels.delta(None)


# --- Le moteur de la carte (JavaScript) ------------------------------------------------------------------------------


def test_le_cosmos_n_existe_plus_dans_le_moteur_3d():
    models = (STATIC / "models.js").read_text(encoding="utf-8")
    engine = (STATIC / "vitrines.js").read_text(encoding="utf-8")
    assert not (STATIC / "cosmos.js").exists() and "cosmos" not in models and 'act.type === "link"' not in engine
    assert re.search(r"MODELS = \{[^}]*\bglobe\b[^}]*\bcoins\b", models)


def test_la_carte_respecte_son_cahier_des_charges():
    source = (STATIC / "marketmap.js").read_text(encoding="utf-8")
    for expected in [
        "squarified treemap",
        "ResizeObserver",
        "MutationObserver",
        "sessionStorage",
        "location.assign(new URL(tile.k, appBase()))",
        'script[src*="static/js/index"]',
        '"#c62828"',
        '"#8e2424"',
        '"#2b2f36"',
        '"#1d6b40"',
        '"#187f44"',
        "oklab",
        "tabIndex = 0",
        "aria-label",
        "rgba(255,255,255,.92)",
        "temps réel",
        "différé",
        "globalThis.fvSquarify",
        "measureText",
        "ResizeObserver",
        "tickClocks",
    ]:
        assert expected in source
    css = panels.STYLE
    for expected in ["var(--fv-surface)", "transition: background-color 400ms", "var(--fv-brand)", "height: 440px", "min-height: 712px"]:
        assert expected in css or expected.lower() in css.lower()
    assert "<script" not in css and panels.MAP_VERSION and "marketmap.js?v=" in panels.MAP_LOADER


def run_node(program: str, payload: dict | None = None):
    """Exécute `program` dans node avec marketmap.js chargé (comme dans le navigateur, hors de la page) ; `payload`
    arrive en JSON sur l'entrée standard, le résultat sort en JSON."""
    if not shutil.which("node"):
        pytest.skip("node n'est pas installé")
    prelude = (
        "const vm = require('vm'), fs = require('fs');\n"
        f"vm.runInThisContext(fs.readFileSync({str(STATIC / 'marketmap.js')!r}, 'utf8'));\n"
        "const map = globalThis.fvMarketMap, input = JSON.parse(fs.readFileSync(0, 'utf8') || 'null');\n"
    )
    done = subprocess.run(
        ["node", "-e", prelude + program], input=json.dumps(payload), capture_output=True, text=True, timeout=60
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


SQUARIFY_CHECK = """
const out = [];
for (const { weights, x, y, w, h } of input) {
  const rects = globalThis.fvSquarify(weights, x, y, w, h);
  const area = rects.reduce((sum, r) => sum + r.w * r.h, 0);
  const e = 1e-9;
  const outside = rects.filter((r) => r.x < x - e || r.y < y - e || r.x + r.w > x + w + e || r.y + r.h > y + h + e);
  let overlap = 0;
  for (let i = 0; i < rects.length; i++) for (let j = i + 1; j < rects.length; j++) {
    const a = rects[i], b = rects[j];
    overlap = Math.max(overlap, Math.max(0, Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x))
      * Math.max(0, Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y)));
  }
  const ratios = rects.map((r) => Math.max(r.w / r.h, r.h / r.w)).sort((p, q) => p - q);
  const total = weights.reduce((p, q) => p + q, 0);
  const proportional = rects.every((r, i) => Math.abs(r.w * r.h - (weights[i] * w * h) / total) < 1e-6);
  const median = ratios[ratios.length >> 1];
  out.push({ n: rects.length, gap: Math.abs(area - w * h), outside: outside.length, overlap, median, proportional });
}
console.log(JSON.stringify(out));
"""


def test_l_algorithme_squarified_remplit_le_rectangle_sans_chevaucher():
    rng = random.Random(56)
    cases = [
        {"weights": [rng.uniform(0.5, 4400) for _ in range(50)], "x": x, "y": y, "w": w, "h": h}
        for x, y, w, h in [(0, 0, 1000, 600), (12, 7, 360, 360), (0, 0, 1700, 560), (3, 5, 200, 900)]
    ] + [{"weights": [rng.expovariate(1 / 100) + 0.01 for _ in range(50)], "x": 0, "y": 0, "w": 1000, "h": 600}]
    cases.append({"weights": [5], "x": 0, "y": 0, "w": 100, "h": 50})  # une seule valeur : tout le rectangle
    for result in run_node(SQUARIFY_CHECK, cases):
        assert result["gap"] < 1e-6 and result["outside"] == 0 and result["overlap"] < 1e-6 and result["proportional"]
        assert result["median"] < 3
    assert run_node(SQUARIFY_CHECK, [{"weights": [], "x": 0, "y": 0, "w": 10, "h": 10}])[0]["n"] == 0


def test_l_echelle_de_couleurs_et_le_contraste_du_texte():
    colors = run_node(
        """console.log(JSON.stringify({
          ends: [-3, -1.5, 0, 1.5, 3].map((c) => map.tileColor(c, 3)),
          clamped: [map.tileColor(-9, 3), map.tileColor(9, 3)], crypto: map.tileColor(6, 6),
          steps: Array.from({ length: 61 }, (_, k) => map.textOn(map.tileColor(-3 + k * 0.1, 3)).ratio),
          texts: [map.percent(1.234), map.percent(-0.5), map.percent(0), map.ticker({ s: "NGX:MTNN" }),
            map.ticker({ s: "MC.PA" })],
          labels: [map.label({ n: "Samsung Electronics", a: "Samsung", s: "005930.KS" }),
            map.label({ n: "Toyota", s: "7203.T" }), map.label({ n: "LVMH", a: "LVMH", s: "MC.PA" }),
            map.label({ agg: true, n: "+3 autres", a: "+3", s: "+3" })],
        }));"""
    )
    assert colors["ends"] == [[198, 40, 40], [142, 36, 36], [43, 47, 54], [29, 107, 64], [24, 127, 68]]
    assert colors["clamped"] == [[198, 40, 40], [24, 127, 68]] and colors["crypto"] == [24, 127, 68]
    # le texte est toujours blanc (à 92 %) : l'échelle entière lui garde au moins 4,5:1 de contraste (WCAG AA)
    assert min(colors["steps"]) >= 4.5
    assert colors["texts"] == ["+1,23\u00a0%", "\u22120,50\u00a0%", "0,00\u00a0%", "MTNN", "MC"]
    assert colors["labels"] == ["Samsung", "Toyota", "LVMH", "+3"]  # jamais « 005930 » ni « 7203 »


# --- Poids compressés, regroupement, libellés ----------------------------------------------------------------------


def full_markets():
    """Des cours pour toutes les listes du terminal (les mêmes valeurs que le site), avec des variations variées."""
    rng = random.Random(11)

    def make(symbol, name, group):
        previous = rng.uniform(20, 900)
        return market.Quote(symbol, name, group, "%", previous * (1 + rng.gauss(0.1, 1.5) / 100), previous, HISTORY)

    from core import africa

    return {
        "world": [make(*row) for row in market.WORLD],
        "usa": [make(*row) for row in market.USA],
        "canada": [make(*row) for row in market.TSX60],
        "cac40": [make(*row) for row in market.CAC40],
        "africa": [make(s, n, g) for s, n, g, _ in africa.YAHOO_STOCKS]
        + [make(f"NGX:{k}", v, "Nigeria") for k, v in africa.NGX_STOCKS.items()]
        + [make(f"BRVM:{k}", v[0], v[1]) for k, v in africa.BRVM_STOCKS.items()],
    }


def tabs_of(markets) -> dict:
    data = panels.market_map_data(
        markets["world"], markets["cac40"], markets["africa"], [], markets["usa"], markets["canada"]
    )
    return {tab["id"]: tab for tab in data["tabs"]}


def test_les_poids_sont_la_capitalisation_a_la_puissance_0_6():
    assert panels.display_weight(4400) == pytest.approx(4400 ** 0.6) and panels.display_weight(0) == 0
    tab = tabs_of(full_markets())["usa"]
    weights = {item["s"]: item["w"] for item in tab["items"]}
    assert weights["NVDA"] == pytest.approx(4400 ** 0.6) and weights["MMM"] == pytest.approx(85 ** 0.6)
    raw = 4400 / 85  # 52 fois les 3M en capitalisation, mais à peine plus de 10 fois leur surface
    assert weights["NVDA"] / weights["MMM"] == pytest.approx(raw ** 0.6) and weights["NVDA"] / weights["MMM"] < 11


def test_l_onglet_etats_unis_a_toutes_les_valeurs_groupees_par_secteur():
    markets = full_markets()
    tab = tabs_of(markets)["usa"]
    assert len(tab["items"]) == len(market.USA)  # toutes les valeurs de USA
    sectors = {symbol: sector for symbol, _, sector in market.USA}
    assert all(item["g"] == sectors[item["s"]] for item in tab["items"])
    assert {item["g"] for item in tab["items"]} == set(sectors.values()) and "Autres" not in sectors.values()


def test_l_onglet_monde_est_groupe_par_region_et_equilibre():
    tab = tabs_of(full_markets())["monde"]
    regions = {item["g"] for item in tab["items"]}
    assert {"États-Unis", "Europe", "Asie", "Canada", "Afrique", "Moyen-Orient"} <= regions
    assert "Autres" not in regions and len({item["s"] for item in tab["items"]}) == len(tab["items"])  # chacune une fois
    total = sum(item["w"] for item in tab["items"])
    share = sum(item["w"] for item in tab["items"] if item["g"] == "États-Unis") / total
    assert 0.3 < share <= 0.46  # les géants américains ne dépassent pas ~45 % de la surface
    assert sum(1 for item in tab["items"] if item["g"] == "États-Unis") < len(market.USA)  # un échantillon
    assert next(item for item in tab["items"] if item["s"] == "2222.SR")["g"] == "Moyen-Orient"
    assert next(item for item in tab["items"] if item["s"] == "7203.T")["g"] == "Asie"


def test_europe_est_groupee_par_pays_sans_autres():
    tab = tabs_of(full_markets())["europe"]
    groups = {item["g"] for item in tab["items"]}
    assert {"France", "Pays-Bas", "Allemagne", "Suisse", "Danemark"} <= groups and "Autres" not in groups
    assert all(item["g"] in panels.EUROPE_COUNTRIES for item in tab["items"])


def test_aucune_tuile_sans_libelle_cote_donnees():
    for tab in tabs_of(full_markets()).values():
        for item in tab["items"]:
            assert item["n"].strip() and item["a"].strip() and item["f"].strip() and item["x"].strip()
            assert not item["a"].isdigit() and 0 < len(item["a"]) <= 10


@pytest.mark.parametrize("symbol, place", [
    ("MC.PA", "Paris"), ("NVDA", "New York"), ("RY.TO", "Toronto"), ("7203.T", "Tokyo"), ("NPN.JO", "Johannesburg"),
    ("NGX:MTNN", "Lagos"), ("BRVM:SNTS", "BRVM"), ("CSE:IAM", "Casablanca"), ("SAP.DE", "Francfort"),
    ("BRK-B", "New York"),
])
def test_la_place_de_cotation_suit_le_symbole(symbol, place):
    assert panels.exchange(symbol) == place


# --- Sparkline, moniteur ---------------------------------------------------------------------------------------------


def test_la_sparkline_est_un_svg_valide_colore_selon_la_tendance():
    up = panels.sparkline_svg([10, 11, 10.5, 12, 13], previous=10.8, uid="up")
    root = ET.fromstring(up)  # du XML bien formé
    assert root.tag == "{http://www.w3.org/2000/svg}svg" and root.get("viewBox") == "0 0 200 40"
    names = [element.tag.split("}")[1] for element in root.iter()]
    assert {"linearGradient", "path"} <= set(names) and names.count("path") == 2
    assert "line" in names and "stroke-dasharray" in up  # la clôture de la veille, en pointillés
    assert panels.UP in up and panels.DOWN not in up
    down = panels.sparkline_svg([13, 12, 12.5, 11, 10], previous=12.8, uid="down")
    ET.fromstring(down)
    assert panels.DOWN in down and panels.UP not in down
    assert panels.FLAT in panels.sparkline_svg([5, 6, 5], uid="flat")
    no_prev = panels.sparkline_svg([1, 2, 3])
    assert "stroke-dasharray" not in no_prev and ET.fromstring(no_prev) is not None


def test_la_sparkline_sans_donnees_ne_plante_pas():
    for values in ([], [1.0], [math.nan, 2.0], [None, None]):
        assert panels.sparkline_svg(values) == ""
    assert panels.sparkline_svg([3, 3, 3], previous=3) and panels.sparkline_img("", "rien") == ""
    flat = panels.sparkline_svg([3, 3, 3, 3], previous=3, uid="plat")
    ET.fromstring(flat)
    img = panels.sparkline_img(panels.sparkline_svg([1, 2]), 'Un "mois"')
    assert img.startswith('<img class="tm-spk" src="data:image/svg+xml;base64,') and "&quot;" in img


def watch_quotes(skip=()):
    series = pd.Series([100.0 + n for n in range(30)], index=pd.bdate_range(end="2026-12-10", periods=30))
    quotes = []
    for symbol, name, group, unit in market.WATCHLIST:
        if symbol not in skip:
            quotes.append(market.Quote(symbol, name, group, unit, 130.0, 128.0, series))
    return quotes


def test_le_moniteur_a_dix_huit_cases_et_omet_ce_qui_manque():
    text = panels.monitor_html(watch_quotes())
    assert len(re.findall(r'class="tm-cell(?: is-main)?"', text)) == 18 and text.count("<img") == 18 and text.count(" is-main") == 6
    codes = re.findall(r'<b class="tm-cell-code">(\w+)</b>', text)
    assert codes[:4] == ["SPX", "IXIC", "DJI", "TSX"] and codes[-2:] == ["BTC", "ETH"]
    assert "Taux US 10 ans" in text and "pb" in text  # le taux : sa variation en points de base
    fewer = panels.monitor_html(watch_quotes(skip={"^HSI", "ETH-USD", "BTC-USD"}))
    assert len(re.findall(r'class="tm-cell(?: is-main)?"', fewer)) == 15 and "ETH" not in fewer and fewer.count(" is-main") == 6
    fallback = [q for q in watch_quotes(skip={"^GSPTSX"})] + [
        market.Quote("XIU.TO", "S&P/TSX 60 (fonds XIU)", "Amériques", "%", 40.0, 39.0, HISTORY)]
    assert "TSX</b>" in panels.monitor_html(fallback)  # le secours de Toronto prend sa place
    assert [code for code, _ in panels.monitor_items(watch_quotes())][:3] == ["SPX", "IXIC", "DJI"]


# --- La barre des places -------------------------------------------------------------------------------------------------



def test_les_places_sont_ouvertes_ou_fermees_selon_leur_horaire():
    new_york = next(place for place in panels.PLACES_BAR if place[0] == "New York")
    _, zone, opens, closes, _ = new_york
    utc = timezone.utc
    assert panels.is_open(datetime(2026, 12, 15, 20, 0, tzinfo=utc), zone, opens, closes)  # mardi 15 h à New York
    assert not panels.is_open(datetime(2026, 12, 12, 20, 0, tzinfo=utc), zone, opens, closes)  # samedi
    assert not panels.is_open(datetime(2026, 12, 15, 14, 0, tzinfo=utc), zone, opens, closes)  # 9 h : pas encore
    assert panels.is_open(datetime(2026, 12, 15, 14, 30, tzinfo=utc), zone, opens, closes)  # 9 h 30 : ouverture
    assert not panels.is_open(datetime(2026, 12, 15, 21, 0, tzinfo=utc), zone, opens, closes)  # 16 h : clôture
    _, zone, opens, closes, _ = next(place for place in panels.PLACES_BAR if place[0] == "Tokyo")
    assert panels.is_open(datetime(2026, 12, 15, 1, 0, tzinfo=utc), zone, opens, closes)  # 10 h à Tokyo
    assert not panels.is_open(datetime(2026, 12, 13, 1, 0, tzinfo=utc), zone, opens, closes)  # dimanche


def test_la_barre_des_places_a_huit_horloges_et_les_indices():
    tuesday = datetime(2026, 12, 15, 20, 0, tzinfo=timezone.utc)  # 15 h à New York, 21 h à Paris, 22 h à Johannesburg
    quotes = [
        market.Quote("^GSPC", "S&P 500", "Amériques", "%", 5100.0, 5000.0, HISTORY),
        market.Quote("^FCHI", "CAC 40", "Europe", "%", 7900.0, 8000.0, HISTORY),
        market.Quote("XIU.TO", "S&P/TSX 60 (fonds XIU)", "Amériques", "%", 40.0, 40.0, HISTORY),  # le secours de Toronto
    ]
    text = panels.places_html(tuesday, quotes)
    assert len(re.findall(r'class="tm-place(?: is-open)?" data-tz', text)) == 8  # huit cases
    for city in ("New York", "Toronto", "Londres", "Paris", "Francfort", "Tokyo", "Hong Kong", "Johannesburg"):
        assert f'<b class="tm-place-city">{city}</b>' in text
    new_york = re.search(r'<div class="tm-place( is-open)?" data-tz="America/New_York".*?</time>', text, re.S)
    assert new_york.group(1) and "Ouvert" in new_york.group(0) and "<time class=\"tm-place-time\">15:00</time>" in new_york.group(0)
    paris = re.search(r'<div class="tm-place( is-open)?" data-tz="Europe/Paris".*?</time>', text, re.S)
    assert not paris.group(1) and "Fermé" in paris.group(0) and "21:00" in paris.group(0)
    assert "+2,00" in text and "−1,25" in text and "S&amp;P/TSX 60" in text  # l'indice et sa variation
    assert "JSE" not in text  # pas d'indice de Johannesburg : rien
    jse = market.Quote("^J203.JO", "JSE All Share", "Afrique du Sud", "%", 80500.0, 80000.0, HISTORY)
    assert "JSE All Share" in panels.places_html(tuesday, quotes, [jse])
    saturday = panels.places_html(datetime(2026, 12, 12, 11, 0, tzinfo=timezone.utc), quotes)
    assert "Ouvert" not in saturday and saturday.count("Fermé") == 8


# --- Secteurs, mouvements ----------------------------------------------------------------------------------------------


def moved(symbol, name, group, change, unit="%"):
    return market.Quote(symbol, name, group, unit, 100 + change, 100.0, HISTORY)


def test_les_secteurs_sont_la_moyenne_du_jour_triee():
    quotes = [
        moved("A", "A", "Technologie", 3.0), moved("B", "B", "Technologie", 1.0), moved("C", "C", "Finance", -1.0),
        moved("D", "D", "Santé", 0.5), moved("E", "E", "Finance", -3.0), moved("F", "F", "", 9.0),
    ]
    rows = panels.sector_changes(quotes)
    assert [(name, round(change, 2), count) for name, change, count in rows] == [
        ("Technologie", 2.0, 2), ("Santé", 0.5, 1), ("Finance", -2.0, 2)]  # moyenne, tri ; la valeur sans secteur écartée
    text = panels.sectors_html(quotes)
    assert text.index("Technologie") < text.index("Santé") < text.index("Finance")
    assert text.count("<li>") == 3 and 'class="tm-up"' in text and 'class="tm-down"' in text
    assert "+2,00" in text and "−2,00" in text
    widths = [float(w) for w in re.findall(r'style="width:([\d.]+)%"', text)]
    assert widths == [50.0, 12.5, 50.0]  # barres proportionnelles, la plus forte occupe la moitié de la piste


def test_les_mouvements_sont_six_hausses_et_six_baisses_triees():
    quotes = [moved(f"S{n}", f"Valeur {n}", "X", change) for n, change in enumerate(
        [5, 4, 3, 2, 1, 0.5, 0.1, 0, -0.2, -1, -2, -3, -4, -5, -6, 7, -7.5])]
    gains, losses = panels.movers(quotes)
    assert [round(c, 1) for c, _ in gains] == [7.0, 5.0, 4.0, 3.0, 2.0, 1.0]
    assert [round(c, 1) for c, _ in losses] == [-7.5, -6.0, -5.0, -4.0, -3.0, -2.0]
    assert all(q.change > 0 for _, q in gains) and all(q.change < 0 for _, q in losses)  # la valeur stable : aucune
    text = panels.movers_html(quotes)
    assert text.count('href="fiche?s=') == 12 and "Plus fortes hausses" in text and "Plus fortes baisses" in text
    assert text.index("Valeur 15") < text.index("Valeur 0") and "New York" in text
    few = panels.movers([moved("A", "A", "X", 1.0)])
    assert len(few[0]) == 1 and few[1] == []


def test_toutes_les_actions_sont_reunies_sans_doublon():
    nvda = moved("NVDA", "Nvidia", "États-Unis", 2.0)
    again = moved("NVDA", "Nvidia (USA)", "Technologie", 2.5)
    rate = moved("^TNX", "Taux", "Taux", 3.0, unit="pb")
    found = panels.every_stock([nvda], [again], [], [moved("MC.PA", "LVMH", "Luxe", 1.0)], [rate])
    assert [q.symbol for q in found] == ["NVDA", "MC.PA"] and found[0].name == "Nvidia"


# --- Le grand graphique -----------------------------------------------------------------------------------------------


def test_le_graphique_decoupe_les_periodes_et_calcule_la_moyenne_mobile():
    history = long_history(1300)
    assert [label for label, _ in panels.CHART_PERIODS] == ["1M", "6M", "1A", "5A"]
    sizes = {label: len(panels.chart_frame(history, label)) for label, _ in panels.CHART_PERIODS}
    assert 18 <= sizes["1M"] <= 24 and 120 <= sizes["6M"] <= 135 and 245 <= sizes["1A"] <= 265 and sizes["5A"] == 1300
    month = panels.chart_frame(history, "1M")
    assert month["ma"].notna().all() and list(month.columns) == ["date", "close", "ma"]  # la moyenne existe dès le début
    full = history["Close"].rolling(50).mean()
    assert month["ma"].iloc[-1] == pytest.approx(full.iloc[-1]) and month["date"].dt.tz is None
    assert panels.chart_frame(None, "1A") is None and panels.chart_frame(pd.DataFrame(), "1A") is None
    assert panels.chart_frame(long_history(1), "1A") is None
    short = panels.chart_frame(long_history(30), "5A")
    assert short["ma"].isna().all()  # moins de 50 séances : pas de moyenne mobile


def test_le_graphique_est_un_graphique_altair_avec_le_dernier_cours():
    frame = panels.chart_frame(long_history(400, last=5000.0), "6M")
    spec = panels.price_chart(frame, "S&P 500").to_dict()
    assert spec["background"] == "transparent" and len(spec["layer"]) >= 5
    marks = [layer["mark"]["type"] if isinstance(layer["mark"], dict) else layer["mark"] for layer in spec["layer"]]
    assert {"area", "line", "text", "rule", "point"} <= set(marks)
    assert any(layer["mark"].get("color") == panels.theme.SERIES_COLORS[0] for layer in spec["layer"] if isinstance(layer["mark"], dict))
    assert any(layer["encoding"].get("y", {}).get("axis", {}).get("orient") == "right" for layer in spec["layer"]
               if "encoding" in layer)
    flat = frame.assign(ma=math.nan)
    assert len(panels.price_chart(flat, "x").to_dict()["layer"]) == len(spec["layer"]) - 1  # sans la moyenne
    stats = panels.graph_stats_html("S&P 500", market.Quote("^GSPC", "S&P 500", "A", "%", 5100.0, 5000.0, HISTORY), frame, "6M")
    assert "S&amp;P 500" in stats and "+2,00" in stats and "Moyenne 50 j" in stats and "tm-last" in stats
    assert panels.graph_stats_html("x", None, None, "1M") == ""


# --- La carte (JavaScript) : les petites tuiles --------------------------------------------------------------------------


def test_les_petites_tuiles_sont_reunies_dans_une_tuile_plus_n():
    items = [{"n": f"V{k}", "a": f"V{k}", "s": f"V{k}", "g": "G", "w": w, "c": (k % 5) - 2.0}
             for k, w in enumerate([400, 300, 200, 100] + [1] * 12)]
    result = run_node(
        """
        const fits = (item, r) => r.w >= 30 && r.h >= 16;
        const cells = map.layTiles(input, { x: 0, y: 0, w: 240, h: 160 }, fits);
        const agg = cells.filter((c) => c.item.agg);
        console.log(JSON.stringify({
          shown: cells.filter((c) => c.ok && !c.item.agg).length,
          lumped: agg.reduce((n, c) => n + c.item.members.length, 0), aggs: agg.length,
          label: agg.map((c) => c.item.a), okAll: cells.every((c) => c.ok),
          small: cells.filter((c) => c.ok && !c.item.agg && (c.w - 2 < 30 || c.h - 2 < 16)).length,
        }));""",
        items,
    )
    assert result["shown"] + result["lumped"] == 16 and result["aggs"] == 1 and result["lumped"] >= 2
    assert result["label"] == [f"+{result['lumped']}"] and result["okAll"] and result["small"] == 0
