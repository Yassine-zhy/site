"""Les objets 3D de FinVeille (guides 30, 33 et 67) : un par page, posé dans son en-tête.

Depuis l'étape 67, presque tous sont photographiés d'avance dans Blender (tools/blender/photo.py) : l'affiche est dans la
page dès l'ouverture, et static/fv3d/photos.js la fait pivoter avec la souris. Aucune carte graphique n'est nécessaire.
Seules les villes de l'accueil et des fiches d'entreprise restent calculées en direct (vitrines.js, avec Three.js) : leurs
immeubles suivent les cours du jour. Les fichiers de static/ sont servis par Streamlit (server.enableStaticServing).
"""

from __future__ import annotations

import hashlib
import json
from html import escape
from pathlib import Path

import streamlit as st
from streamlit.errors import StreamlitAPIException

STATIC = Path(__file__).parent / "static" / "fv3d"
# La version du moteur : elle change avec ses fichiers (le code, et les images et pièces de Blender du dossier img) et
# oblige le navigateur à recharger la nouvelle version
VERSION = hashlib.sha256(b"".join(path.read_bytes() for path in sorted([*STATIC.rglob("*.js"), *STATIC.glob("img/*"), *STATIC.parent.glob("objects/*/*")]))
                         ).hexdigest()[:12]

# Le composant ne contient que ce petit chargeur : le moteur arrive par une adresse à part, mise en cache.
LOADER = """
export default async function (component) {
  const { data } = component;
  // L'adresse du site : celle du programme de Streamlit, sans « static/js/… » (fonctionne aussi dans un sous-dossier,
  // comme sur Streamlit Community Cloud)
  const script = document.querySelector('script[src*="static/js/index"]');
  const base = script ? script.src.split("static/js/")[0] : location.origin + "/";
  try {
    const engine = await import(`${base}app/static/fv3d/engine.js?v=${data.v}`);
    return engine.show(data);
  } catch (error) {
    console.warn("FinVeille : décor 3D indisponible", error);
  }
}
"""


def _register():
    return st.components.v2.component("fv3d", js=LOADER, isolate_styles=False)


_component = _register()

# La maquette de chaque page (guide 33) : son modèle (static/fv3d/), ses réglages, sa description pour les lecteurs
# d'écran et, si elle encode des données, une légende qui dit comment la lire. Chaque maquette sert à quelque chose :
# son action (« act », exécutée par vitrines.js au clic) et le texte qui l'annonce au survol.
def _next(label: str, hint: str) -> dict:
    """Un clic sur l'objet mène au contenu qui suit l'en-tête (le formulaire, le tableau…)."""
    return {"type": "next", "label": label, "hint": hint}


OBJECTS = {
    "markets": ("globe", {"act": {"type": "reveal", "in": ".fv-tile", "keyed": True, "hint": "Cliquer : sa tuile de cours",
                                  "hintAll": "Cliquer : les indices"}},
                "Un globe : un point par grande place boursière.",
                "Un point par place : vert si l'indice monte, rouge s'il baisse. Clique-le pour voir son cours."),
    "company": ("skyline", {"act": {"type": "open", "keyed": True, "hint": "Cliquer : sa fiche", "hintAll": "Cliquer : la suite"}},
                "L'immeuble de l'entreprise dans sa ville, entouré des autres valeurs de son secteur.",
                "Plus la tour est haute, plus l'entreprise pèse. Son sommet suit la séance."),
    "about": ("logo", {"act": _next("FinVeille", "Cliquer : le projet")}, "Le logo de FinVeille, en relief.", ""),
    "crypto": ("coins", {"act": {"type": "reveal", "in": ".fv-table tbody tr", "keyed": True,
                                 "hint": "Cliquer : sa ligne du classement", "hintAll": "Cliquer : le classement"}},
               "Les pièces des premières cryptomonnaies.",
               "Variation sur 24 h. Clique une pièce pour voir sa ligne."),
    "assistant": ("orb", {"act": {"type": "ask", "keyed": True, "label": "L'assistant", "hint": "Cliquer : poser cette question",
                                  "hintAll": "Cliquer : écrire ta question"}},
                  "Deux bulles de dialogue, une bleue et une verte : la question et la réponse.",
                  ""),
    "quiz": ("quiz", {"act": _next("Le quiz", "Cliquer : aller aux questions")},
             "Quatre cartes, A, B, C et D : la bonne réponse se lève.", ""),
    "brief": ("paper", {"act": _next("Le brief du jour", "Cliquer : le lire")},
              "Le journal du matin et une tasse de café.", ""),
    "stats": ("bars", {"act": _next("Le fil en chiffres", "Cliquer : les chiffres du fil")},
              "Un graphique en colonnes, la dernière en vert.", ""),
    "compare": ("duel", {"act": _next("La comparaison", "Cliquer : la comparaison")}, "Une balance : un graphique bleu sur un plateau, un violet sur l'autre.", ""),
    "portfolio": ("ring", {"act": _next("Ton portefeuille", "Cliquer : tes positions")},
                  "Un anneau découpé en parts : la répartition d'un portefeuille.", ""),
    "simulators": ("stairs", {"act": _next("Les intérêts composés", "Cliquer : le simulateur")},
                   "Des piles de jetons qui grandissent : en bleu l'argent versé, en vert les intérêts qui s'y ajoutent.", ""),
    "economy": ("ridges", {"act": _next("L'économie", "Cliquer : les indicateurs")},
                "Une banque centrale à colonnes, un signe % sur son fronton.", ""),
    "alerts": ("bell", {"act": _next("Une alerte", "Cliquer : créer une alerte")},
               "Une cloche bleue avec une pastille rouge : une alerte qui sonne.", ""),
    "following": ("lens", {"act": _next("Tes suivis", "Cliquer : tes entreprises")},
                  "Une loupe devant un graphique : les entreprises que tu suis.", ""),
    "favorites": ("bookmark", {"act": _next("Tes favoris", "Cliquer : tes articles")},
                  "Deux carnets et leur ruban vert : à lire plus tard.", ""),
    "glossary": ("books", {"act": {"type": "search", "input": "PER, inflation", "keyed": True, "then": '[data-testid="stTextInput"]',
                                   "hint": "Cliquer : chercher ce sujet", "hintAll": "Cliquer : le glossaire"}},
                 "Quatre livres, PER, Dividende, Inflation et ETF : le vocabulaire de la finance.",
                 "Clique un livre : le glossaire cherche son sujet."),
    "settings": ("gear", {"act": _next("Les réglages", "Cliquer : tes préférences")}, "Trois engrenages qui s'emboîtent : les réglages.", ""),
    "account": ("member", {"act": _next("Ton compte", "Cliquer : ton profil")},
                "Une carte de membre FinVeille sur son support : ton compte.", ""),
    "terminal": ("console", {"act": _next("Le terminal", "Cliquer : les places")},
                 "Un écran et son clavier : le terminal.", ""),
    "setup": ("setup", {"act": _next("La configuration", "Cliquer : les services")},
              "Un panneau d'interrupteurs, un par service : la configuration du site.", ""),
}
# Les photos des objets (tools/render_objects.py) : légères, sans carte graphique, pour le téléphone et les pages vides
RENDERS = Path(__file__).parent / "static" / "renders"
# Les mêmes objets en photo, sous tous leurs angles (étape 67, tools/blender/photo.py)
OBJECTS_DIR = Path(__file__).parent / "static" / "objects"


def coin_kind(symbol: str) -> str:
    """La pièce d'une cryptomonnaie, ou la pièce FinVeille quand elle n'a pas la sienne."""
    name = f"coin-{symbol.lower()}"
    return name if (OBJECTS_DIR / name / "poster.webp").exists() else "coin-any"


def picture(name: str | None, data: dict | None = None) -> str | None:
    """L'adresse de la photo de l'objet de la page `name` (OBJECTS), ou None (la ville d'une fiche n'en a pas).
    `data` : celles de l'objet, pour montrer la pièce de la cryptomonnaie de la page, et non toujours le bitcoin."""
    kind = OBJECTS[name][0] if name in OBJECTS else None
    if kind == "coins":
        pieces = (data or {}).get("coins") or [{"sym": "btc"}]
        kind = coin_kind(str(pieces[0]["sym"]))
    path = RENDERS / f"{kind}.webp"
    return f"app/static/renders/{kind}.webp?v={int(path.stat().st_size)}" if kind and path.exists() else None


# La maquette du CAC 40 (le récit de l'accueil) : une tour cliquée cherche ses dépêches dans le fil
CITY_ACT = {"type": "search", "input": "Rechercher", "keyed": True, "then": "#fv-fil", "hint": "Cliquer : ses dépêches",
            "hintAll": "Cliquer : aller au fil"}

# Ordre de grandeur du poids de chaque valeur dans le CAC 40 (en %) : il donne la hauteur des tours de la maquette.
# Elle montre des ordres de grandeur, pas des décimales : une approximation suffit.
WEIGHTS = {
    "MC.PA": 10.5, "SU.PA": 7.0, "AIR.PA": 6.5, "TTE.PA": 6.0, "SAN.PA": 5.6, "SAF.PA": 5.6, "AI.PA": 5.4,
    "OR.PA": 5.2, "RMS.PA": 4.6, "BNP.PA": 4.6, "CS.PA": 4.4, "EL.PA": 4.2, "DG.PA": 3.4, "BN.PA": 2.4,
    "SGO.PA": 2.4, "GLE.PA": 2.1, "ENGI.PA": 1.7, "ORA.PA": 1.6, "HO.PA": 1.6, "ACA.PA": 1.5, "LR.PA": 1.4,
    "DSY.PA": 1.3, "RI.PA": 1.2, "STLAP.PA": 1.2, "PUB.PA": 1.2, "CAP.PA": 1.1, "ML.PA": 1.1, "VIE.PA": 1.0,
    "KER.PA": 0.9, "STMPA.PA": 0.9, "MT.AS": 0.8, "RNO.PA": 0.6, "EN.PA": 0.6, "AC.PA": 0.6, "BVI.PA": 0.6,
    "CA.PA": 0.5, "ERF.PA": 0.5, "URW.PA": 0.5, "EDEN.PA": 0.3, "TEP.PA": 0.2,
}
# Idem pour le S&P/TSX 60 et le Dow Jones (avec cinq géants de la tech) : la capitalisation approximative, en milliards
# de dollars américains. Les unités n'ont pas besoin d'être les mêmes d'une table à l'autre : la hauteur d'une tour suit
# la racine carrée de son poids relatif dans sa propre table.
TSX_WEIGHTS = {
    "RY.TO": 180, "TD.TO": 125, "BMO.TO": 80, "BNS.TO": 68, "CM.TO": 65, "NA.TO": 40, "MFC.TO": 55, "SLF.TO": 35,
    "IFC.TO": 37, "GWO.TO": 37, "POW.TO": 25, "FFH.TO": 40, "BN.TO": 100, "BAM.TO": 90, "X.TO": 8, "ENB.TO": 100,
    "CNQ.TO": 65, "SU.TO": 50, "TRP.TO": 50, "CVE.TO": 30, "IMO.TO": 40, "TOU.TO": 15, "CCO.TO": 30, "AEM.TO": 70,
    "ABX.TO": 40, "WPM.TO": 45, "FNV.TO": 35, "K.TO": 25, "AGI.TO": 15, "TECK-B.TO": 20, "FM.TO": 15, "NTR.TO": 28,
    "CCL-B.TO": 10, "CNR.TO": 63, "CP.TO": 70, "WCN.TO": 48, "WSP.TO": 25, "CAE.TO": 8, "TFII.TO": 7, "SHOP.TO": 190,
    "CSU.TO": 70, "GIB-A.TO": 22, "OTEX.TO": 8, "CLS.TO": 30, "TRI.TO": 80, "ATD.TO": 50, "L.TO": 50, "DOL.TO": 40,
    "QSR.TO": 30, "MRU.TO": 13, "WN.TO": 22, "SAP.TO": 8, "CTC-A.TO": 7, "MG.TO": 12, "BCE.TO": 22, "T.TO": 23,
    "RCI-B.TO": 15, "FTS.TO": 25, "EMA.TO": 12, "H.TO": 22,
}
USA_WEIGHTS = {
    "AAPL": 3500, "MSFT": 3800, "NVDA": 4400, "GOOGL": 2800, "META": 1900, "AVGO": 1500, "CSCO": 270, "IBM": 250,
    "CRM": 240, "AMZN": 2400, "TSLA": 1300, "WMT": 820, "HD": 380, "MCD": 220, "NKE": 100, "KO": 300, "PG": 370,
    "NFLX": 520, "DIS": 210, "VZ": 180, "JPM": 830, "GS": 220, "V": 680, "AXP": 220, "TRV": 60, "UNH": 300, "JNJ": 420,
    "MRK": 210, "AMGN": 160, "CAT": 200, "BA": 170, "HON": 140, "MMM": 85, "SHW": 90, "CVX": 300,
}
WORLD_WEIGHTS = {
    "NVDA": 4400, "MSFT": 3800, "AAPL": 3500, "GOOGL": 2800, "AMZN": 2400, "META": 1900, "AVGO": 1500, "TSM": 1200,
    "2222.SR": 1500, "BRK-B": 1050, "TSLA": 1300, "JPM": 800, "LLY": 750, "WMT": 820, "V": 650, "ORCL": 650,
    "XOM": 480, "0700.HK": 650, "005930.KS": 450, "ASML.AS": 300, "SAP.DE": 300, "MC.PA": 300, "RMS.PA": 260,
    "NOVO-B.CO": 220, "NESN.SW": 250, "7203.T": 260, "RY.TO": 190, "SHOP.TO": 200,
}
# Par place : la table des poids et le poids d'une valeur qui n'y figure pas (une petite valeur)
def _africa_weights() -> dict:
    from core import africa

    return africa.WEIGHTS


CITY_WEIGHTS = {"monde": (WORLD_WEIGHTS, 100), "afrique": (_africa_weights(), 0.5), "france": (WEIGHTS, 0.5), "canada": (TSX_WEIGHTS, 8), "usa": (USA_WEIGHTS, 60)}
CITY_TOWERS = 40  # la maquette n'a que 8 × 5 cases (models.js::city)
PLACES = ("^FCHI", "^GDAXI", "^FTSE", "^GSPC", "^N225", "^HSI", "000001.SS")  # les places du globe (models.js)


def show(scene: str, key: str = "fv3d", **data) -> None:
    """Installe le décor `scene` derrière la page (depuis l'étape 33, seulement « terrain », une ambiance).

    `key` : une autre clé pour remplacer le décor plus loin dans la même page (Streamlit refuse deux fois la même)."""
    global _component
    try:
        _component(key=key, data={"scene": scene, "v": VERSION, **data})
    except StreamlitAPIException:  # un nouvel environnement Streamlit (les tests) : on l'enregistre à nouveau
        _component = _register()
        _component(key=key, data={"scene": scene, "v": VERSION, **data})


def city_data(quotes, place: str = "france") -> dict:
    """La maquette d'une place (le récit de l'accueil) : une tour par valeur, sa hauteur suit son poids dans l'indice,
    son toit la séance si on la connaît. Elle n'a que 40 cases : on garde les plus lourdes, mais toujours les 3 plus
    fortes hausses et les 3 plus fortes baisses de la séance, que la caméra du récit vise (parmi les tours)."""
    from core import market

    place = place if place in market.PLACES else "france"
    weights, default = CITY_WEIGHTS[place]
    change = {quote.symbol: round(quote.change, 2) for quote in quotes}
    towers = [{"n": name, "w": weights.get(symbol, default), "c": change.get(symbol)}
              for symbol, name, _ in market.PLACES[place][3]]
    if len(towers) > CITY_TOWERS:
        moved = sorted((tower for tower in towers if tower["c"] is not None), key=lambda tower: tower["c"])
        must = {id(tower) for tower in moved[:3] + moved[-3:]}
        heaviest = sorted((tower for tower in towers if id(tower) not in must), key=lambda tower: -tower["w"])
        kept = {id(tower) for tower in heaviest[:CITY_TOWERS - len(must)]} | must
        towers = [tower for tower in towers if id(tower) in kept]
    return {"towers": towers, "act": CITY_ACT}


def _figure(body: str, caption: str, classes: str) -> str:
    note = f"<figcaption>{escape(caption)}</figcaption>" if caption else ""
    return f'<figure class="fv-obj-wrap {escape(classes)}">{body}{note}</figure>'


def photo(name: str, kind: str, data: dict | None = None, label: str = "") -> str:
    """Un objet photographié dans Blender (étape 67, tools/blender/photo.py) : son affiche est dans la page dès le départ,
    static/fv3d/photos.js le fait pivoter ensuite. `name` : le dossier de ses photos ; `kind` : son nom pour la mise en page."""
    payload = escape(json.dumps(data or {}, ensure_ascii=False, separators=(",", ":")))
    base = f"app/static/objects/{escape(name)}"
    size = (OBJECTS_DIR / name / "poster.webp").stat().st_size
    return (f'<div class="fv-obj fv-photo" data-obj="{escape(kind)}" data-photo="{base}" data-obj-data="{payload}" role="group" '
            f'aria-label="{escape(label)}"><img class="fv-photo-img" src="{base}/poster.webp?v={size}" alt="" draggable="false"></div>')


def coins_photo(data: dict, label: str, caption: str, classes: str) -> str:
    """Les pièces de la page Crypto (ou la seule pièce d'une fiche) : chacune sa photo, son cours et sa variation dessous."""
    items = []
    for coin in data.get("coins", [])[:3]:
        name = coin_kind(coin["sym"])
        change = coin.get("c")
        tone = "" if not change else "up" if change > 0 else "down"
        text = "" if change is None else f"{'+' if change > 0 else '−' if change < 0 else ''}{abs(change):.2f} %".replace(".", ",")
        act = {**data["act"], "key": coin["name"]} if data.get("act") else None
        items.append(f'<div class="fv-coin3d">{photo(name, "coin", {"act": act} if act else {}, coin["name"])}'
                     f'<p><b>{escape(coin["name"])}</b><span>{escape(coin["price"])}</span>'
                     f'<em class="fv-delta {tone}">{text}</em></p></div>')
    return _figure(f'<div class="fv-coins3d" data-count="{len(items)}" role="group" aria-label="{escape(label)}">{"".join(items)}</div>',
                   caption, classes)


def vitrine(kind: str, data: dict | None = None, label: str = "", caption: str = "", fallback: str | None = None,
            classes: str = "") -> str:
    """L'emplacement d'une maquette dans la page : le moteur (vitrines.js) y dessine l'objet `kind` avec ses données.

    `label` décrit l'objet aux lecteurs d'écran ; `caption`, visible, dit comment lire ses couleurs ; `fallback` : une
    image pour les navigateurs sans WebGL (l'illustration de l'étape 29)."""
    data = data or {}
    if kind == "coins":
        return coins_photo(data, label, caption, classes)
    if (OBJECTS_DIR / kind / "poster.webp").exists():
        if kind == "books":
            data = {**data, "terms": ["PER", "Dividende", "Inflation", "ETF"]}
        return _figure(photo(kind, kind, data, label), caption, classes)
    payload = escape(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    image = f'<img class="fv-obj-fallback" src="{escape(fallback)}" alt="">' if fallback else ""
    note = f"<figcaption>{escape(caption)}</figcaption>" if caption else ""
    return (f'<figure class="fv-obj-wrap {escape(classes)}"><div class="fv-obj" data-obj="{escape(kind)}" data-obj-data="{payload}" '
            f'role="img" aria-label="{escape(label)}">{image}</div>{note}</figure>')


def page_object(name: str | None, data: dict | None = None, fallback: str | None = None) -> str:
    """La maquette de la page `name` (OBJECTS), avec ses données : les places du globe pour Marchés."""
    if name not in OBJECTS:
        return ""
    kind, settings, label, caption = OBJECTS[name]
    payload = {**settings, **(data or {})}
    if name == "markets" and "markers" not in payload:
        payload["markers"] = markers()
    return vitrine(kind, payload, label, payload.pop("caption", caption), fallback)


def company_data(symbol: str, name: str, change: float | None, peers=()) -> dict:
    """La ville d'une fiche : la tour de l'entreprise au centre, les valeurs de son secteur autour (`peers` : [(symbole,
    nom), …]), grises, car leur séance n'est pas donnée ici. Un clic sur une voisine ouvre sa fiche."""
    from core import market
    from theme import fiche_url

    weights, default = CITY_WEIGHTS.get(market.place_of(symbol) or "monde", CITY_WEIGHTS["monde"])
    style = sum(map(ord, symbol)) % 6   # chaque entreprise garde toujours la même architecture
    near = sorted(peers, key=lambda peer: -weights.get(peer[0], default))[:6]
    return {"towers": [{"n": name, "w": weights.get(symbol, default), "c": None if change is None else round(change, 2)}],
            "crowd": [{"n": label, "w": weights.get(other, default), "c": None} for other, label in near],
            "pose": f"n:{name}", "style": style, "links": {label: fiche_url(other) for other, label in near}}


def markers() -> list[dict]:
    """Les places du globe : leur indice et sa séance."""
    from ui import load_quotes

    return [{"symbol": q.symbol, "name": q.name, "c": round(q.change, 2)} for q in load_quotes() if q.symbol in PLACES]


def page(name: str | None) -> None:
    """L'ambiance derrière la page. Depuis l'étape 42, plus de nuage de points animé derrière le texte : la page reste
    nette, les données sont dans la maquette de l'en-tête. L'appel reste : il charge le moteur des maquettes."""
    show("none")
