"""Les objets photographiés dans Blender (étape 67) : chaque page a les siens, complets et légers."""

import json

import scene3d


def folders():
    kinds = {kind for kind, *_ in scene3d.OBJECTS.values()} - {"coins", "city", "skyline"}
    return [scene3d.OBJECTS_DIR / kind for kind in sorted(kinds)]


def test_chaque_objet_de_page_a_ses_photos():
    for folder in folders():
        spots = json.loads((folder / "spots.json").read_text())
        assert (folder / "poster.webp").stat().st_size < 160_000, folder.name
        assert spots["ready"] is False or len(list(folder.glob("[0-9][0-9].webp"))) == spots["frames"], folder.name


def test_l_affiche_est_dans_la_page_et_decrite():
    html = scene3d.page_object("glossary")
    assert "app/static/objects/books/poster.webp?v=" in html
    assert 'role="group"' in html and 'aria-label="' in html and 'alt=""' in html


def test_les_pieces_portent_leur_cours():
    data = {"coins": [{"sym": "BTC", "name": "Bitcoin", "price": "74 000 €", "c": -1.25}, {"sym": "ZZZ", "name": "Zed", "price": "1 €", "c": None}]}
    html = scene3d.vitrine("coins", data, "Des pièces")
    assert "objects/coin-btc/" in html and "objects/coin-any/" in html   # une pièce sans photo prend la pièce neutre
    assert "−1,25 %" in html and "fv-delta down" in html
