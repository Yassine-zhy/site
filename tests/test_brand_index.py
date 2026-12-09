"""La page de départ de Streamlit aux couleurs de FinVeille (deploy/brand_index.py)."""

from pathlib import Path

import pytest
import streamlit

from deploy import brand_index

STREAMLIT_INDEX = (Path(streamlit.__file__).resolve().parent / "static" / "index.html").read_text(encoding="utf-8")


def test_la_vraie_page_de_streamlit_est_reecrite():
    page = brand_index.brand(STREAMLIT_INDEX, site="https://finveille.com")
    assert "<title>FinVeille</title>" in page and "<title>Streamlit</title>" not in page
    assert '<html lang="fr">' in page
    assert 'property="og:image" content="https://finveille.com/app/static/og.png"' in page
    assert 'name="description" content="L&#x27;actualité de plus de 40 sources' in page
    assert brand_index.brand(page) == page  # une deuxième fois : sans effet


def test_une_page_sans_titre_arrete_la_construction():
    with pytest.raises(SystemExit):
        brand_index.brand("<html><head></head></html>")


def test_les_images_existent():
    root = Path(brand_index.__file__).resolve().parent.parent
    assert (root / "static" / "og.png").stat().st_size > 10_000
    assert (root / "static" / "favicon.png").stat().st_size > 1_000


def test_le_contenu_pour_les_moteurs_est_dans_la_page():
    """Étape 51 : un moteur qui ne lance pas l'application lit quand même le site et son auteur."""
    import json

    page = brand_index.brand("<html><head><title>Streamlit</title></head><body><noscript>You need</noscript>"
                             "<div id=\"root\"></div></body></html>")
    assert 'id="fv-seo"' in page and "Qui fait FinVeille" in page and brand_index.AUTHOR in page
    assert "You need" not in page and 'rel="canonical"' in page
    data = json.loads(brand_index.structured_data().replace("<\\/", "</"))
    nodes = {node["@type"]: node for node in data["@graph"]}
    person, me = nodes["Person"], {"@id": nodes["Person"]["@id"]}
    assert person["name"] == brand_index.AUTHOR and "Créateur" in person["jobTitle"]
    # le créateur, sous toutes les formes que lisent les moteurs
    assert all(nodes["WebSite"][role] == me for role in ("author", "creator", "publisher", "copyrightHolder"))
    assert nodes["Organization"]["founder"] == me
    assert brand_index.AUTHOR in brand_index.DESCRIPTION


def test_robots_et_plan_du_site():
    assert "Sitemap: https://finveille.com/sitemap.xml" in brand_index.robots()
    assert "Disallow: /setup" in brand_index.robots()
    plan = brand_index.sitemap()
    assert plan.count("<loc>") == len(brand_index.PAGES) and "/about</loc>" in plan


def test_le_fichier_de_validation_google_est_garde():
    """Search Console : sans ce fichier à la racine, la propriété du site est perdue."""
    assert brand_index.GOOGLE_VERIFICATION == "googlef8609b20654f5055.html"
    assert "GOOGLE_VERIFICATION).write_text" in Path(brand_index.__file__).read_text(encoding="utf-8")
