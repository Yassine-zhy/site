"""La page « Terminal » : le poste de marché et sa carte des marchés (données factices, aucun réseau)."""

import html
import json
import random
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

import terminal_panels as panels
import ui
from conftest import make_article
from core import crypto, market
from test_app import HISTORY, app  # noqa: F401  (la fixture qui monte le site complet avec des données factices)

STATIC = Path(__file__).parent.parent / "static" / "fv3d"
CODES = ["IDX", "FX", "AFR", "CRY", "NWS", "MAP"]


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


def open_terminal(app_test, monkeypatch, **loaders):
    monkeypatch.setattr(ui, "load_africa", lambda: ([], africa_stocks()))
    for name, value in loaders.items():
        monkeypatch.setattr(ui, name, value)
    app_test.run()
    app_test.switch_page("views/terminal.py").run()


def test_la_page_terminal_s_affiche_avec_ses_panneaux_et_la_carte(app, monkeypatch):
    open_terminal(app, monkeypatch)
    assert not app.exception
    text = page_html(app)
    for code in CODES:
        assert f'class="tm-code" aria-hidden="true">{code}<' in text
    assert "FINV›" in text and 'data-obj="globe"' in text and 'data-obj="coins"' in text
    assert 'data-obj="cosmos"' not in text and "Carte des marchés" in text
    data = map_json(text)
    tabs = {tab["id"]: tab for tab in data["tabs"]}
    assert [tab["id"] for tab in data["tabs"]] == ["monde", "usa", "europe", "canada", "afrique", "crypto"]
    assert [tab["name"] for tab in data["tabs"]] == ["MONDE", "ÉTATS-UNIS", "EUROPE", "CANADA", "AFRIQUE", "CRYPTO"]
    for tab in tabs.values():
        assert tab["bound"] == (6.0 if tab["id"] == "crypto" else 3.0) and 1 <= len(tab["items"]) <= panels.MAP_MAX
        for item in tab["items"]:
            assert {"n", "a", "f", "s", "g", "w", "c", "p", "k"} <= set(item) and item["w"] > 0
            assert item["a"] and not item["a"].isdigit() and len(item["a"]) <= 10  # jamais de code purement numérique
            assert item["k"].startswith("fiche-crypto?c=" if tab["id"] == "crypto" else "fiche?s=")
    assert {item["g"] for item in tabs["afrique"]["items"]} >= {"Maroc", "Nigeria"}


def test_la_carte_est_dans_un_fragment_qui_se_rafraichit(app, monkeypatch):
    """Elle n'a plus de contexte WebGL à protéger : comme les autres panneaux, elle se rafraîchit chaque minute."""
    source = (Path(__file__).parent.parent / "views" / "terminal.py").read_text(encoding="utf-8")
    assert source.count("@st.fragment(run_every=60)") >= 6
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
        "n": "LVMH", "a": "LVMH", "f": "LVMH", "s": "MC.PA", "g": "France", "w": 300.0,
        "c": round((500 / 490 - 1) * 100, 2), "p": "500,00\u00a0€", "k": "fiche?s=MC.PA",
    }  # le CAC 40 est le groupe « France » de l'Europe ; LVMH garde son poids du monde (milliards de dollars)
    assert [item["g"] for item in tabs["afrique"]["items"]] == ["Afrique du Sud", "Nigeria", "Maroc", "Sénégal"]
    assert tabs["monde"]["items"][0]["w"] == 4400 and tabs["monde"]["items"][0]["p"] == "140,00\u00a0$"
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
    assert list(tabs) == ["usa", "canada"]
    assert [(i["s"], i["g"], i["w"]) for i in tabs["usa"]["items"]] == [("AAPL", "Technologie", 3500.0),
                                                                        ("JPM", "Finance", 830.0)]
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
    # LVMH (300) ne doit écraser ni ASML (300) ni Schneider (7 % du CAC 40, soit 140 milliards de dollars)
    assert items["MC.PA"]["w"] == 300.0 and items["ASML.AS"]["w"] == 300.0
    assert items["SU.PA"]["w"] == 7.0 * panels.CAC_BILLIONS and items["RMS.PA"]["w"] == 260.0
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
    assert [item["s"] for item in data["tabs"][0]["items"]] == ["AIR.PA"] and data["tabs"][0]["id"] == "europe"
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


def test_les_horloges_et_la_seance_de_paris():
    monday_noon = datetime(2026, 12, 7, 11, 0, tzinfo=timezone.utc)  # 12 h à Paris, 6 h à New York, 13 h à Johannesburg
    text = panels.clocks_html(monday_noon)
    assert "<b>PAR</b> <time>12:00</time> <span class=\"fv-state\">ouverte</span>" in text
    assert "<time>06:00</time>" in text and "<time>13:00</time>" in text and text.count('class="fv-state"') == 1
    saturday = panels.clocks_html(datetime(2026, 12, 12, 11, 0, tzinfo=timezone.utc))
    assert "fermée" in saturday and "ouverte" not in saturday
    assert 'data-fv-tz="Europe/Paris" data-fv-open="540" data-fv-close="1050"' in text  # 9 h à 17 h 30


def test_les_depeches_et_les_cours_se_lisent_sans_planter():
    articles = [make_article(f"Titre {n}", source="CNBC", hours_ago=n) for n in range(1, 20)]
    news = panels.news_html(articles)
    assert news.count("<tr>") == panels.NEWS_ROWS + 1 and "Titre 1<" in news and "Titre 13<" not in news
    assert 'rel="noopener noreferrer"' in news
    assert panels.news_html([]) == panels.EMPTY and panels.indices_html([]) == panels.EMPTY
    assert panels.fx_html([], {}) == panels.EMPTY and panels.crypto_html([]) == panels.EMPTY
    assert panels.africa_html([]) == panels.EMPTY and panels.tape_html([]) == ""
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
    ]:
        assert expected in source
    css = panels.STYLE
    for expected in ["#ffa028", "transition: background-color 400ms", "#9aa0a6", "height: 420px", "min-height: 560px"]:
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
