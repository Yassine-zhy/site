"""Étape 66 : les grandes pièces des pages (core/shapes.py, showpieces.py)."""

import math
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import showpieces
from core import shapes

PARIS = ZoneInfo("Europe/Paris")
CAPS = [880, 172, 158, 56, 40, 34, 29, 26, 20, 15, 9, 8, 7.5, 7, 6, 5.4, 5, 4.6, 4.2, 4]


def coin(rank, cap, change=1.0):
    return SimpleNamespace(rank=rank, name=f"Pièce {rank}", symbol=f"p{rank}", image="", price=2.0, market_cap=cap,
                           change_24h=change, id=f"piece-{rank}")


def test_les_bulles_ne_se_touchent_pas_et_restent_dans_le_cadre():
    sizes = shapes.radii(CAPS)
    assert sizes[0] == 1 and sizes[1] == math.sqrt(172 / 880) and min(sizes) == shapes.SMALLEST  # surface = valeur
    for ratio in (2.3, 0.8):
        spots, width, height = shapes.pack(sizes, ratio)
        for i, (x, y, r) in enumerate(spots):
            assert -1e-6 <= x - r and x + r <= width + 1e-6 and -1e-6 <= y - r and y + r <= height + 1e-6
            assert all(math.hypot(x - a, y - b) >= r + c for a, b, c in spots[:i])
    assert shapes.pack(sizes, 2.3)[1] / shapes.pack(sizes, 2.3)[2] > shapes.pack(sizes, 0.8)[1] / shapes.pack(sizes, 0.8)[2]
    assert shapes.pack([]) == ([], 1.0, 1.0)


def test_chaque_bulle_est_un_lien_nomme():
    html = showpieces.bubbles_html([coin(i + 1, cap, None if i == 3 else -2.5) for i, cap in enumerate(CAPS)])
    assert html.count('href="fiche-crypto?c=piece-1"') == 2  # la version large et la version téléphone
    assert 'aria-label="Pièce 1 : 2,0000 €, −2,5' in html and "is-down" in html
    assert showpieces.bubbles_html([]) == "" and showpieces.bubbles_html([coin(1, 0)] * 5) == ""


def test_la_carte_de_chaleur_range_les_heures():
    now = datetime(2026, 12, 23, 12, 34, tzinfo=timezone.utc)
    hour = now.replace(minute=0)
    volume = [{"heure": hour, "categorie": "macro", "depeches": 7},
              {"heure": hour - timedelta(hours=23), "categorie": "crypto", "depeches": 2},
              {"heure": hour - timedelta(hours=24), "categorie": "crypto", "depeches": 99}]  # trop vieux
    hours, grid, top = shapes.heat(volume, ["macro", "crypto"], now)
    assert len(hours) == 24 and grid["macro"][-1] == 7 and grid["crypto"][0] == 2 and top == 7
    html = showpieces.heat_html(volume, {"macro": "Macro", "crypto": "Crypto"}, now, PARIS)
    assert "7 dépêches vers 13 h" in html and 'aria-label="Macro : 7 dépêches en 24 heures"' in html
    assert showpieces.heat_html([], {"macro": "Macro"}, now, PARIS) == ""


def test_le_classement_et_l_echelle():
    assert shapes.ranking({"A": 90.0, "B": 125.0, "C": float("nan")}) == [("B", 25.0), ("A", -10.0)]
    assert shapes.scale([3.7, 3.1], 2) == (0.0, 5.0) and shapes.scale([-0.6], 2) == (-1.0, 4.0)
    html = showpieces.inflation_html([{"zone": "France", "value": 1.2, "date": "nov. 2026", "color": "#000"},
                                      {"zone": "Zone euro", "value": 2.0, "date": "nov. 2026", "color": "#000"}])
    assert "0,8 point en dessous" in html and "pile sur l'objectif" in html


def test_la_premiere_page_sans_photo_ni_depeche():
    item = {"tag": "", "title": "Un titre : le bon", "url": "https://exemple.fr/a", "source": "S", "when": "il y a 1 h",
            "echoes": 2, "image": None, "dek": "<b>chapeau</b>"}
    html = showpieces.front_html([item], [("Or", "1", "", "jeu. 24 déc.")], "Phrase.")
    assert "sp-photo" not in html and "Un titre\u00a0: le bon" in html and "&lt;b&gt;" in html and "2 autres sources" in html
    assert "Phrase." in showpieces.front_html([], [], "Phrase.")
