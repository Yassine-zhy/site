"""Étape 68 : les couleurs du site, partout les mêmes, et les blocs recomposés."""

import re
import tomllib
from pathlib import Path

import theme

RACINE = Path(__file__).resolve().parent.parent


def jeton(nom: str) -> tuple[str, str]:
    """Les deux couleurs d'un jeton de la charte : (clair, sombre)."""
    css = (RACINE / "theme.py").read_text()
    clair, sombre = re.findall(rf"--{nom}:\s*light-dark\((#[0-9a-f]+),\s*(#[0-9a-f]+)\)", css, re.I)[-1]  # la dernière gagne
    return clair.lower(), sombre.lower()


def luminance(couleur: str) -> float:
    parts = [int(couleur[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = [v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4 for v in parts]
    return .2126 * r + .7152 * g + .0722 * b


def contraste(a: str, b: str) -> float:
    haut, bas = sorted((luminance(a), luminance(b)), reverse=True)
    return (haut + .05) / (bas + .05)


def test_streamlit_et_les_pages_google_ont_le_fond_du_site():
    reglages = tomllib.loads((RACINE / ".streamlit/config.toml").read_text())["theme"]
    pages = (RACINE / "core/pages.py").read_text()
    for theme_nom, couleur in zip(("light", "dark"), jeton("fv-bg")):
        assert reglages[theme_nom]["backgroundColor"].lower() == couleur
        assert f"--bg:{couleur}" in pages


def test_textes_et_variations_se_lisent_sur_la_page_et_sur_un_panneau():
    for nom in ("fv-text", "fv-muted", "fv-up", "fv-down", "fv-brand"):
        for fond in ("fv-bg", "fv-surface"):
            for texte, dessous in zip(jeton(nom), jeton(fond)):
                assert contraste(texte, dessous) >= 4.5, (nom, fond, texte, dessous)


def test_les_barres_des_variations_ont_la_meme_echelle():
    bande = theme.moves_html([("1 mois", 5.0), ("1 an", -20.0), ("5 ans", None), ("1 jour", 0.0)])
    assert re.findall(r"--w:(\d+)%", bande) == ["25", "100", "3"]  # un mouvement minuscule garde une barre visible
    assert "--n:4" in bande and "—" in bande


def test_une_bande_sans_aucun_cours_ne_casse_pas():
    assert theme.moves_html([("1 mois", None)]).count("—") == 1
