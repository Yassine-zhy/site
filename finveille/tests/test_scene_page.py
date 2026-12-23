"""L'étape 63 : la 3D fait partie de la page (scènes pleine carte, ville d'une fiche, photos des objets)."""

import json
import re

import scene3d
import theme
from core import company


def test_len_tete_entier_est_la_scene():
    html = theme.hero_html("Tes alertes", "Une phrase.", obj=scene3d.page_object("alerts"), mini=scene3d.picture("alerts"))
    assert "data-fv-stage" in html and 'class="fv-hero-mini"' in html
    assert "data-fv-stage" not in theme.hero_html("Mentions légales", "Une phrase.")  # sans objet, un en-tête simple


def test_chaque_objet_a_sa_photo():
    for name in scene3d.OBJECTS:
        picture = scene3d.picture(name)
        assert (picture is None) == (name == "company"), name  # la ville d'une fiche dépend de l'entreprise
        if picture:
            path = scene3d.RENDERS / picture.split("/")[-1].split("?")[0]
            assert path.stat().st_size < 80_000, name


def test_les_raccourcis_menent_a_des_pages():
    html = theme.shortcuts_html()
    assert html.count("fv-go-pic") == len(theme.SHORTCUTS)
    assert theme.shortcuts_html(("quiz",)).count("<a ") == 1


def test_la_ville_dune_fiche():
    peers = company.sector_peers("MC.PA")
    data = scene3d.company_data("MC.PA", "LVMH", 1.234, peers)
    assert data["towers"] == [{"n": "LVMH", "w": scene3d.WEIGHTS["MC.PA"], "c": 1.23}] and data["pose"] == "n:LVMH"
    assert 0 < len(data["crowd"]) <= 6 and all(t["c"] is None for t in data["crowd"])  # pas de fausse couleur
    assert set(data["links"]) == {t["n"] for t in data["crowd"]}
    assert all("fiche?s=" in url for url in data["links"].values())
    alone = scene3d.company_data("INCONNU", "Une inconnue", None)
    assert alone["crowd"] == [] and alone["towers"][0]["c"] is None
    html = scene3d.page_object("company", data)
    payload = re.search(r'data-obj-data="([^"]*)"', html).group(1)
    assert json.loads(__import__("html").unescape(payload))["act"]["type"] == "open"
