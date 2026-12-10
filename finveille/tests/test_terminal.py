"""La page « Terminal » : le poste de marché et son cosmos 3D (données factices, aucun réseau)."""

import html
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest

import terminal_panels as panels
import ui
from conftest import make_article
from core import crypto, market
from test_app import HISTORY, app  # noqa: F401  (la fixture qui monte le site complet avec des données factices)

STATIC = Path(__file__).parent.parent / "static" / "fv3d"
CODES = ["IDX", "FX", "AFR", "CRY", "NWS", "ORB"]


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


def cosmos_json(text: str) -> dict:
    found = re.search(r'data-obj="cosmos" data-obj-data="([^"]*)"', text)
    assert found, "le cosmos n'est pas dans la page"
    return json.loads(html.unescape(found.group(1)))


def open_terminal(app_test, monkeypatch, **loaders):
    monkeypatch.setattr(ui, "load_africa", lambda: ([], africa_stocks()))
    for name, value in loaders.items():
        monkeypatch.setattr(ui, name, value)
    app_test.run()
    app_test.switch_page("views/terminal.py").run()


def test_la_page_terminal_s_affiche_avec_ses_panneaux_et_le_cosmos(app, monkeypatch):
    open_terminal(app, monkeypatch)
    assert not app.exception
    text = page_html(app)
    for code in CODES:
        assert f'class="tm-code" aria-hidden="true">{code}<' in text
    assert "FINV›" in text and 'data-obj="globe"' in text and 'data-obj="coins"' in text
    data = cosmos_json(text)
    assert 1 <= len(data["systems"]) <= 4
    assert data["act"]["type"] == "link" and data["act"]["keyed"] is True
    for system in data["systems"]:
        assert 1 <= len(system["members"]) <= panels.MAX_PLANETS
        for member in system["members"]:
            assert set(member) == {"n", "s", "w", "c", "k"} and member["w"] > 0
            assert member["k"].startswith("fiche-crypto?c=" if system["id"] == "crypto" else "fiche?s=")
    assert {"cac40", "afrique", "crypto"} <= {system["id"] for system in data["systems"]}


def test_le_cosmos_est_hors_des_fragments_qui_se_rafraichissent(app, monkeypatch):
    """Le contexte WebGL du cosmos ne doit pas être recréé chaque minute : il n'est dans aucun fragment."""
    source = (Path(__file__).parent.parent / "views" / "terminal.py").read_text(encoding="utf-8")
    assert source.count("@st.fragment(run_every=60)") >= 5
    fragments = re.findall(r"@st.fragment\(run_every=60\)\ndef \w+\(\) -> None:\n(.*?)\n\n\n", source, re.S)
    assert fragments and not any("cosmos" in body for body in fragments)


def test_la_page_terminal_sans_aucune_source(app, monkeypatch):
    open_terminal(
        app,
        monkeypatch,
        load_world=lambda: [],
        load_cac40=lambda: [],
        load_quotes=lambda: [],
        load_euro_rates=lambda: {},
        load_crypto=lambda: ([], {}),
        load_articles=lambda keys: ([], ["Aucune source"], datetime.now(timezone.utc)),
    )
    monkeypatch.setattr(ui, "load_africa", lambda: ([], []))
    app.run()
    assert not app.exception
    text = page_html(app)
    assert 'data-obj="cosmos"' not in text and text.count("— données indisponibles") >= 5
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


def test_cosmos_data_garde_les_plus_gros_et_ecarte_les_pieces_stables():
    coins = crypto.parse_markets(
        json.loads((Path(__file__).parent / "fixtures" / "coingecko_markets.json").read_text())
    )
    data = panels.cosmos_data([], [], africa_stocks(), coins)
    assert [system["id"] for system in data["systems"]] == ["afrique", "crypto"]  # un système sans données n'existe pas
    names = [member["n"] for member in data["systems"][1]["members"]]
    assert "Tether" not in names and names[0] == max(coins, key=lambda c: c.market_cap).name
    weights = [member["w"] for member in data["systems"][0]["members"]]
    assert weights == sorted(weights, reverse=True)


def test_cosmos_data_limite_les_planetes_a_quatorze():
    world = [
        market.Quote(symbol, symbol, "Monde", "%", 10.0, 9.0, HISTORY)
        for symbol in [
            "NVDA",
            "MSFT",
            "AAPL",
            "GOOGL",
            "AMZN",
            "META",
            "AVGO",
            "TSM",
            "2222.SR",
            "BRK-B",
            "TSLA",
            "JPM",
            "LLY",
            "WMT",
            "V",
            "ORCL",
        ]
    ]
    members = panels.cosmos_data(world, [], [], [])["systems"][0]["members"]
    assert len(members) == 14 and members[0]["s"] == "NVDA"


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


# --- Le moteur 3D --------------------------------------------------------------------------------------------------


def test_le_moteur_connait_le_cosmos_et_l_action_link():
    assert re.search(r"MODELS = \{[^}]*\bcosmos\b", (STATIC / "models.js").read_text(encoding="utf-8"))
    assert 'import { cosmos } from "./cosmos.js"' in (STATIC / "models.js").read_text(encoding="utf-8")
    engine = (STATIC / "vitrines.js").read_text(encoding="utf-8")
    assert 'act.type === "link" && key' in engine and "location.assign(new URL(key, base))" in engine
    assert 'script[src*="static/js/index"]' in engine


def test_le_cosmos_respecte_son_cahier_des_charges():
    source = (STATIC / "cosmos.js").read_text(encoding="utf-8")
    for expected in [
        "noOutline: true",
        "prefers-reduced-motion",
        "1800",
        "500",
        "0xffb347",
        "0x6f95ff",
        "0xe8c15a",
        "0xb48cff",
        "0x3ddc84",
        "0xff4d4d",
        "0x8a8f98",
        "opacity: 0.18",
        "isPhone()",
    ]:
        assert expected in source
