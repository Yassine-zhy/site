"""Le poste de marché de la page « Terminal » (views/terminal.py) : son style, les données du cosmos des marchés et le
HTML de chaque panneau. Des fonctions pures (aucun appel à Streamlit ni au réseau) : les tests les appellent
directement.
"""

import math
from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

import scene3d
import theme
from core.config import CATEGORIES
from core.filters import normalize
from core.market import top_moves
from theme import esc, safe_url
from ui import search_companies

MAX_PLANETS = 14  # par système : le cosmos en garde 10 sur téléphone (cosmos.js)
STABLES = {"USDT", "USDC", "DAI"}  # des cryptomonnaies dont le cours ne bouge pas : pas de planète
INDEX_GROUPS = ("Europe", "Amériques", "Asie")
NEWS_ROWS = 12
EMPTY = '<p class="tm-empty">— données indisponibles</p>'

# Les horloges de la barre de commande : (code, fuseau, ouverture, clôture). La séance est approximative : les jours
# ouvrés seulement, sans les jours fériés ni les pauses (la même règle que theme.EXCHANGES). Seule Paris affiche son
# état.
CLOCKS = (
    ("PAR", "Europe/Paris", time(9, 0), time(17, 30)),
    ("NYC", "America/New_York", time(9, 30), time(16, 0)),
    ("JNB", "Africa/Johannesburg", time(9, 0), time(17, 0)),
)

COSMOS_ACT = {"type": "link", "keyed": True, "hint": "Cliquer : ouvrir la fiche", "hintAll": "Cliquer sur une planète"}
# Les deux petites maquettes : un clic fait briller la ligne du tableau de leur panneau (action « reveal »)
GLOBE_ACT = {
    "type": "reveal",
    "in": ".tm-idx tbody tr",
    "keyed": True,
    "hint": "Cliquer : sa ligne du tableau",
    "hintAll": "Cliquer : les indices",
}
COINS_ACT = {
    "type": "reveal",
    "in": ".tm-cry tbody tr",
    "keyed": True,
    "hint": "Cliquer : sa ligne du tableau",
    "hintAll": "Cliquer : le classement",
}

# Le style de la page : la feuille est scopée sur le conteneur « fvterm » (la page est toujours noire, quel que soit
# le thème)
STYLE = """<style>
.st-key-fvterm { --tm-bg: #050505; --tm-panel: #0b0b0c; --tm-line: #232323; --tm-sep: #1a1a1a; --tm-text: #e8e8e8;
  --tm-muted: #9aa0a8; --tm-amber: #ffa028; --tm-up: #3ddc84; --tm-down: #ff4d4d;
  --tm-mono: ui-monospace, "SF Mono", Menlo, Consolas, monospace;
  background: var(--tm-bg); color: var(--tm-text); padding: 12px; border: 1px solid var(--tm-line); border-radius: 2px;
  gap: 10px; color-scheme: dark; }
.st-key-fvterm * { box-shadow: none !important; }
/* la page est large : le poste de marché a besoin de place (les autres pages gardent leur colonne de 1240 px) */
.stApp:has(.st-key-fvterm) [data-testid="stMainBlockContainer"] { max-width: 1760px; }
/* la grille : trois colonnes à partir de 1100 px, sinon tout s'empile (le cosmos d'abord) */
.st-key-tm_grid { display: grid !important; grid-template-columns: minmax(0, 1fr); gap: 10px;
  grid-template-areas: "center" "left" "right"; align-items: stretch; }
.st-key-tm_grid > :has(> .st-key-tm_left) { grid-area: left; }
.st-key-tm_grid > :has(> .st-key-tm_center) { grid-area: center; display: flex; flex-direction: column; }
.st-key-tm_grid > :has(> .st-key-tm_right) { grid-area: right; }
@media (min-width: 1100px) {
  .st-key-tm_grid { grid-template-columns: minmax(240px, 1fr) minmax(0, 2.8fr) minmax(240px, 1fr);
  grid-template-areas: "left center right"; }
}
/* le cosmos prend toute la hauteur que lui laissent les colonnes voisines (560 px au moins) */
.st-key-tm_center { flex: 1; display: flex !important; flex-direction: column; }
.st-key-tm_center > :has(> .st-key-tm_p_orb) { flex: 1; display: flex; flex-direction: column; }
.st-key-tm_p_orb { flex: 1; display: flex !important; flex-direction: column; }
.st-key-tm_p_orb > [data-testid="stElementContainer"]:has(.tm-cosmos) { position: relative; flex: 1 1 560px;
  min-height: 560px; }
.st-key-tm_p_orb [data-testid="stHtml"]:has(.tm-cosmos) { position: absolute; inset: 0; }
.st-key-fvterm .tm-cosmos, .st-key-fvterm .tm-cosmos .fv-obj { height: 100%; }
@media (max-width: 1099px) {  /* tablette et téléphone : le cosmos en premier, sur 340 px */
  .st-key-tm_p_orb > [data-testid="stElementContainer"]:has(.tm-cosmos) { flex: none; height: 340px; min-height:
  340px; }
}
.st-key-tm_left, .st-key-tm_center, .st-key-tm_right { gap: 10px !important; min-width: 0; }
/* un panneau : fond #0b0b0c, filet de 1 px, coins presque carrés */
[class*="st-key-tm_p_"] { gap: 0 !important; background: var(--tm-panel); border: 1px solid var(--tm-line);
  border-radius: 2px;
  padding: 0 !important; min-width: 0; overflow: hidden; }
[class*="st-key-tm_p_"] [data-testid="stElementContainer"] { width: 100% !important; }
.tm-head { display: flex; align-items: baseline; gap: 10px; padding: 7px 10px; border-bottom: 1px solid
  var(--tm-line); }
.tm-code { flex: none; min-width: 2.6em; padding: 1px 5px; text-align: center; font: 700 11px/1.5 var(--tm-mono);
  letter-spacing: .08em; color: #050505; background: var(--tm-amber); border-radius: 2px; }
.stApp .st-key-fvterm h2.tm-title { margin: 0 !important; padding: 0 !important; font: 700 13px/1.4 var(--tm-mono)
  !important;
  letter-spacing: .12em !important; text-transform: uppercase; color: var(--tm-amber) !important; }
.tm-head small { margin-left: auto; font: 400 11px/1.4 var(--tm-mono); color: var(--tm-muted); white-space: nowrap; }
.tm-empty { margin: 0; padding: 14px 10px; font: 400 12px/1.4 var(--tm-mono); color: var(--tm-muted); }
/* les tableaux : denses, chiffres alignés */
.tm-table { width: 100%; border-collapse: collapse; table-layout: auto; font: 400 12.5px/1.35 var(--tm-mono); }
.tm-table th { padding: 4px 8px; text-align: left; font: 600 10.5px/1.3 var(--tm-mono); letter-spacing: .08em;
  text-transform: uppercase; color: var(--tm-muted); background: transparent; border-bottom: 1px solid var(--tm-line); }
.tm-table td { padding: 3px 8px; border-bottom: 1px solid var(--tm-sep); background: transparent; vertical-align:
  baseline; }
.tm-table tbody tr:last-child td { border-bottom: 0; }
.tm-table tbody tr:hover td { background: #141414; }
.tm-table .tm-n { text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }
.tm-table th.tm-n { text-align: right; }
.tm-table td.tm-name { width: 100%; max-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  font-family: var(--fv-sans, system-ui, sans-serif); }
.tm-table td small { color: var(--tm-muted); font-size: 11px; }
.tm-table tr.tm-group th { padding-top: 7px; color: var(--tm-amber); border-bottom: 1px solid var(--tm-sep); }
.st-key-fvterm a { color: var(--tm-text) !important; text-decoration: none !important; }
.st-key-fvterm a:hover, .st-key-fvterm a:focus-visible { color: var(--tm-amber) !important; }
.st-key-fvterm a:focus-visible { outline: 1px solid var(--tm-amber); outline-offset: 1px; }
.tm-up { color: var(--tm-up); }
.tm-down { color: var(--tm-down); }
.tm-flat { color: var(--tm-muted); }
.tm-sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
/* la barre de commande */
.st-key-tm_cmd { align-items: center !important; gap: 10px !important; padding: 6px 10px; background: var(--tm-panel);
  border: 1px solid var(--tm-line); border-radius: 2px; }
.tm-prompt { font: 700 15px/1 var(--tm-mono); letter-spacing: .06em; color: var(--tm-amber); white-space: nowrap; }
.st-key-tm_cmd [data-testid="stTextInput"] { flex: 1 1 260px; min-width: 200px; }
.st-key-tm_cmd [data-baseweb="input"], .st-key-tm_cmd [data-baseweb="base-input"] { background: #000 !important;
  border: 1px solid var(--tm-line) !important; border-radius: 2px !important; }
.st-key-tm_cmd input { padding: 6px 8px !important; font: 400 13px/1.4 var(--tm-mono) !important; color:
  var(--tm-text) !important;
  background: #000 !important; caret-color: var(--tm-amber); -webkit-text-fill-color: var(--tm-text); }
.st-key-tm_cmd input::placeholder { color: #7d838c !important; -webkit-text-fill-color: #7d838c; opacity: 1; }
.st-key-tm_cmd [data-baseweb="input"]:focus-within { border-color: var(--tm-amber) !important; }
.tm-clocks { display: flex; flex-wrap: wrap; gap: 4px 16px; margin: 0; padding: 0; list-style: none; font: 400
  12px/1.4 var(--tm-mono); }
.tm-clocks li { display: inline-flex; align-items: baseline; gap: 6px; margin: 0; padding: 0; color: var(--tm-muted); }
.tm-clocks li::before { content: ""; align-self: center; width: 6px; height: 6px; background: #4a4d52; border-radius:
  1px; }
.tm-clocks li.is-open::before { background: var(--tm-up); }
.tm-clocks b { font-weight: 700; color: var(--tm-text); }
.tm-clocks time { font-variant-numeric: tabular-nums; color: var(--tm-text); }
.tm-clocks .fv-state { font-size: 11px; letter-spacing: .06em; text-transform: uppercase; color: var(--tm-muted); }
.tm-clocks .fv-state::before { content: "séance "; }
.tm-clocks li.is-open .fv-state { color: var(--tm-up); }
.tm-hits { display: flex; flex-wrap: wrap; gap: 4px 8px; margin: 0; padding: 6px 10px; background: var(--tm-panel);
  border: 1px solid var(--tm-line); border-radius: 2px; font: 400 12px/1.4 var(--tm-mono); }
.tm-hits a { padding: 2px 8px; border: 1px solid var(--tm-line); border-radius: 2px; }
.tm-hits small { color: var(--tm-muted); }
.tm-hits .tm-none { color: var(--tm-muted); }
/* le bandeau défilant */
.tm-tape { display: flex; overflow: hidden; background: var(--tm-panel); border: 1px solid var(--tm-line);
  border-radius: 2px; }
.tm-tape-label { flex: none; padding: 5px 10px; font: 700 11px/1.6 var(--tm-mono); letter-spacing: .1em; color: #050505;
  background: var(--tm-amber); }
.tm-tape-window { flex: 1; min-width: 0; overflow: hidden; }
.tm-tape-track { display: inline-flex; white-space: nowrap; padding: 5px 0; animation: tm-tape 120s linear infinite; }
.tm-tape:hover .tm-tape-track, .tm-tape:focus-within .tm-tape-track { animation-play-state: paused; }
.tm-tick { display: inline-flex; gap: 8px; padding: 0 16px; font: 400 12px/1.4 var(--tm-mono); border-right: 1px
  solid var(--tm-sep); }
.tm-tick b { font-weight: 700; color: var(--tm-text); }
@keyframes tm-tape { from { transform: translateX(0); } to { transform: translateX(-50%); } }
@media (prefers-reduced-motion: reduce) { .tm-tape-track { animation: none; } .tm-tape-window { overflow-x: auto; } }
/* le cosmos et les deux petites maquettes */
.st-key-fvterm .fv-obj-wrap { margin: 0; }
.st-key-fvterm .fv-obj { aspect-ratio: auto; height: 540px; background: transparent; }
.st-key-fvterm .tm-mini .fv-obj { height: 180px; }
.tm-mini .fv-obj-label { display: none; }
.st-key-fvterm .fv-obj-canvas { -webkit-mask-image: none; mask-image: none; }
.st-key-fvterm .fv-obj-tip, .st-key-fvterm .fv-obj-label { border-radius: 2px !important; backdrop-filter: none; }
.st-key-fvterm .fv-obj-tip { background: #000 !important; border: 1px solid var(--tm-amber) !important; font: 600
  12px/1.4 var(--tm-mono);
  color: var(--tm-text); }
.st-key-fvterm .fv-obj-tip small { color: var(--tm-amber); font: 400 11px/1.4 var(--tm-mono); }
.st-key-fvterm .fv-obj-label { padding: 0 !important; border: 0 !important; background: transparent !important;
  font: 700 12px/1.3 var(--tm-mono); letter-spacing: .14em; color: var(--tm-amber); text-shadow: 0 0 3px #000, 0 0
  6px #000; }
.st-key-fvterm .fv-obj-label[data-tone="planet"] { font-weight: 400; font-size: 11px; letter-spacing: .02em; color:
  var(--tm-text);
  text-shadow: 0 0 2px #000, 0 0 4px #000, 0 0 8px #000; }
.st-key-fvterm .fv-obj-wrap figcaption { display: none; }
.tm-legend { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 18px; padding: 7px 10px; border-top: 1px
  solid var(--tm-line);
  font: 400 11.5px/1.5 var(--tm-mono); color: var(--tm-muted); }
.tm-legend i { display: inline-block; width: 9px; height: 9px; margin: 0 4px 0 0; vertical-align: -1px;
  border-radius: 1px;
  background: var(--c); }
.tm-legend span { white-space: nowrap; }
@media (max-width: 699px) { .tm-mini { display: none !important; } }
/* les dépêches */
.tm-news td.tm-time { width: 1%; white-space: nowrap; color: var(--tm-muted); font-variant-numeric: tabular-nums; }
.tm-news td.tm-src, .tm-news td.tm-cat { width: 1%; white-space: nowrap; color: var(--tm-muted); }
.tm-news td.tm-title { font-family: var(--fv-sans, system-ui, sans-serif); font-size: 13px; }
.tm-news .tm-sub { display: none; }
@media (max-width: 699px) {
  .st-key-fvterm { padding: 8px; }
  .tm-news td.tm-src, .tm-news td.tm-cat, .tm-news th.tm-src, .tm-news th.tm-cat { display: none; }
  .tm-news .tm-sub { display: block; margin-top: 1px; font: 400 11px/1.3 var(--tm-mono); color: var(--tm-muted); }
  .tm-cry .tm-extra { display: none; }
}
</style>"""


# --- Petites briques ------------------------------------------------------------------------------------------------


def head_html(code: str, title: str, note: str = "") -> str:
    """L'en-tête d'un panneau : son code court, son titre (un vrai titre h2), une précision à droite."""
    small = f"<small>{esc(note)}</small>" if note else ""
    return (
        f'<div class="tm-head"><span class="tm-code" aria-hidden="true">{code}</span>'
        f'<h2 class="tm-title">{esc(title)}</h2>{small}</div>'
    )


def delta(value: float | None, unit: str = "%") -> str:
    """Une variation : signe, flèche et couleur (la couleur ne porte jamais seule l'information)."""
    if value is None or not math.isfinite(value):
        return '<span class="tm-flat">—</span>'
    kind = "up" if value > 0.005 else "down" if value < -0.005 else "flat"
    arrow = {"up": "▲", "down": "▼", "flat": "■"}[kind]
    return f'<span class="tm-{kind}">{arrow} {theme.signed(value, unit)}</span>'


def table_html(
    head: list[str], rows: list[list[str]], caption: str, classes: str = "", numeric: tuple[int, ...] = (1, 2)
) -> str:
    """Un tableau dense : une légende pour les lecteurs d'écran, les colonnes numériques à droite."""

    def cell(tag: str, index: int, text: str) -> str:
        return f'<{tag} class="tm-n">{text}</{tag}>' if index in numeric else f"<{tag}>{text}</{tag}>"

    header = "".join(cell("th", i, label).replace("<th", '<th scope="col"', 1) for i, label in enumerate(head))
    body = "".join(
        "<tr>"
        + "".join(f'<td class="tm-name">{text}</td>' if i == 0 else cell("td", i, text) for i, text in enumerate(row))
        + "</tr>"
        for row in rows
    )
    return (
        f'<table class="tm-table {classes}"><caption class="tm-sr">{esc(caption)}</caption>'
        f'<thead><tr>{header}</tr></thead><tbody>{body}</tbody></table>'
    )


def link(quote) -> str:
    return f'<a href="{theme.fiche_url(quote.symbol)}" target="_self">{esc(quote.name)}</a>'


def quote_row(quote) -> list[str]:
    return [link(quote), theme.price(quote.last), delta(quote.change, quote.unit)]


# --- Le cosmos : les données de la scène ----------------------------------------------------------------------------


def rounded(value) -> float | None:
    return round(float(value), 2) if value is not None and math.isfinite(float(value)) else None


def quote_members(quotes, place: str, limit: int = MAX_PLANETS) -> list[dict]:
    """Les plus grosses entreprises d'une liste de cours : {n, s, w, c, k}. Le poids vient de scene3d (les mêmes
    ordres de grandeur que les maquettes de l'accueil), la fiche de `theme.fiche_url`."""
    weights, default = scene3d.CITY_WEIGHTS[place]
    members = [
        {
            "n": q.name,
            "s": q.symbol,
            "w": weights.get(q.symbol, default),
            "c": rounded(q.change),
            "k": theme.fiche_url(q.symbol),
        }
        for q in quotes
        if q.unit == "%"
    ]
    return sorted(members, key=lambda member: -member["w"])[:limit]


def coin_members(coins, limit: int = MAX_PLANETS) -> list[dict]:
    """Les cryptomonnaies les plus capitalisées (hors pièces stables) : le poids est la capitalisation."""
    members = [
        {"n": c.name, "s": c.symbol.upper(), "w": c.market_cap, "c": rounded(c.change_24h), "k": theme.coin_url(c.id)}
        for c in coins
        if c.id and c.market_cap and c.market_cap > 0 and c.symbol.upper() not in STABLES
    ]
    return sorted(members, key=lambda member: -member["w"])[:limit]


def cosmos_data(world, cac40, africa_stocks, coins) -> dict:
    """Les données du modèle `cosmos` : un système par marché qui a des données (quatre au plus)."""
    systems = [
        {"id": "monde", "name": "Monde", "members": quote_members(world, "monde")},
        {"id": "cac40", "name": "CAC 40", "members": quote_members(cac40, "france")},
        {"id": "afrique", "name": "Afrique", "members": quote_members(africa_stocks, "afrique")},
        {"id": "crypto", "name": "Crypto", "members": coin_members(coins)},
    ]
    return {"systems": [system for system in systems if system["members"]], "act": COSMOS_ACT}


def cosmos_html(data: dict) -> str:
    """La scène 3D (ou « données indisponibles » sans aucun marché), avec sa description pour les lecteurs d'écran."""
    if not data["systems"]:
        return EMPTY
    names = ", ".join(system["name"] for system in data["systems"])
    label = (
        f"Le cosmos des marchés, en 3D : {len(data['systems'])} étoiles ({names}), chacune entourée de ses plus "
        "grosses entreprises en orbite. La taille d'une planète suit le poids de l'entreprise, sa couleur la séance du jour. "
        "Cliquer sur une planète ouvre la fiche de l'entreprise."
    )
    return scene3d.vitrine("cosmos", data, label=label, classes="tm-cosmos")


def globe_html(markers: list[dict]) -> str:
    """Le petit globe du panneau IDX : une épingle par grande place ; un clic fait briller la ligne de son indice."""
    label = "Un globe de bureau : une épingle par grande place boursière, verte si son indice monte, rouge s'il baisse."
    return scene3d.vitrine("globe", {"act": GLOBE_ACT, "markers": markers}, label=label, classes="tm-mini")


def coins_html(coins) -> str:
    """Les trois pièces du panneau CRY : les trois premières cryptomonnaies, leur filet vert ou rouge selon les 24 h."""
    top = [
        {"sym": c.symbol.upper(), "name": c.name, "price": f"{theme.price(c.price)} €", "c": rounded(c.change_24h)}
        for c in coins
        if c.symbol.upper() not in STABLES
    ][:3]
    label = (
        "Trois pièces gravées : les trois premières cryptomonnaies, entourées de vert si elles montent sur 24 h, "
        "de rouge si elles baissent."
    )
    return scene3d.vitrine("coins", {"act": COINS_ACT, "coins": top}, label=label, classes="tm-mini")


LEGEND = (
    '<div class="tm-legend"><span>taille = poids de l\'entreprise</span><span>couleur = séance du jour</span>'
    '<span><i style="--c:#ff4d4d"></i>−3 % ou moins <i style="--c:#8a8f98"></i>0 '
    '<i style="--c:#3ddc84"></i>+3 % ou plus</span>'
    '<span><i style="--c:#ffb347"></i>Monde <i style="--c:#6f95ff"></i>CAC 40 <i style="--c:#e8c15a"></i>Afrique '
    '<i style="--c:#b48cff"></i>Crypto</span></div>'
)


# --- Barre de commande, bandeau -------------------------------------------------------------------------------------


def clocks_html(now: datetime) -> str:
    """L'heure de Paris, de New York et de Johannesburg, et l'état de la séance de Paris. L'heure est ensuite tenue à
    jour dans le navigateur (static/fv3d/motion.js, attributs data-fv-…)."""
    items = []
    for code, zone, opens, closes in CLOCKS:
        local = now.astimezone(ZoneInfo(zone))
        is_open = local.weekday() < 5 and opens <= local.time() < closes
        state = f' <span class="fv-state">{"ouverte" if is_open else "fermée"}</span>' if code == "PAR" else ""
        items.append(
            f'<li class="{"is-open" if is_open else ""}" data-fv-tz="{zone}" '
            f'data-fv-open="{opens.hour * 60 + opens.minute}" '
            f'data-fv-close="{closes.hour * 60 + closes.minute}"><b>{code}</b> <time>{local:%H:%M}</time>{state}</li>'
        )
    return f'<ul class="tm-clocks" aria-label="Heures des places">{"".join(items)}</ul>'


def tape_html(quotes) -> str:
    """Le bandeau défilant des indices : le contenu est doublé (une boucle sans coupure), la copie est cachée de
    l'accessibilité."""
    indices = [q for q in quotes if q.group in INDEX_GROUPS]
    if not indices:
        return ""

    def items(copy: bool = False) -> str:
        extra = ' tabindex="-1" aria-hidden="true"' if copy else ""
        return "".join(
            f'<a class="tm-tick" href="{theme.fiche_url(q.symbol)}" target="_self"{extra}><b>{esc(q.name)}</b>'
            f'{theme.price(q.last)} {delta(q.change, q.unit)}</a>'
            for q in indices
        )

    return (
        f'<div class="tm-tape" role="marquee" aria-label="Indices boursiers"><span class="tm-tape-label">INDICES</span>'
        f'<div class="tm-tape-window"><div class="tm-tape-track">{items()}{items(True)}</div></div></div>'
    )


def directory(world, cac40, africa_stocks, coins) -> list[tuple[str, str, str, str]]:
    """Les valeurs déjà chargées pour le cosmos : (nom, symbole, adresse de la fiche, place). La recherche les trouve
    sans réseau."""
    found = [
        (q.name, q.symbol, theme.fiche_url(q.symbol), place)
        for place, quotes in (("Monde", world), ("CAC 40", cac40), ("Afrique", africa_stocks))
        for q in quotes
    ]
    found += [(c.name, c.symbol.upper(), theme.coin_url(c.id), "Crypto") for c in coins if c.id]
    return found


def hits_html(query: str, known: list[tuple[str, str, str, str]]) -> str:
    """Les résultats de la barre de commande : les valeurs déjà connues, puis la recherche de Yahoo Finance (ui)."""
    needle = normalize(query.strip())
    seen, links = set(), []

    def add(name: str, symbol: str, url: str, where: str) -> None:
        if url not in seen and len(links) < 12:
            seen.add(url)
            links.append(
                f'<a href="{url}" target="_self"><b>{esc(symbol)}</b> {esc(name)} <small>{esc(where)}</small></a>'
            )

    for name, symbol, url, where in known:
        if needle in normalize(name) or needle in normalize(symbol):
            add(name, symbol, url, where)
    for result in search_companies(query.strip()) or []:
        add(result["name"], result["symbol"], theme.fiche_url(result["symbol"]), result.get("exchange", ""))
    body = "".join(links) or '<span class="tm-none">— aucun résultat, ou la recherche est indisponible</span>'
    return f'<nav class="tm-hits" aria-label="Résultats de la recherche">{body}</nav>'


# --- Les panneaux chiffrés (rafraîchis chaque minute) ---------------------------------------------------------------


def indices_html(quotes) -> str:
    rows = [quote_row(q) for q in quotes if q.group in INDEX_GROUPS]
    return table_html(["Indice", "Dernier", "Séance"], rows, "Indices boursiers mondiaux", "tm-idx") if rows else EMPTY


def fx_html(quotes, rates: dict[str, float]) -> str:
    rows = [quote_row(q) for q in quotes if q.group == "Devises"]
    shown = {q.name for q in quotes if q.group == "Devises"}
    for code in ("CHF", "CNY"):  # les devises que seul le taux de l'euro couvre : le cours, sans variation
        if code in rates and f"EUR/{code}" not in shown:
            rows.append([f"EUR/{code}", theme.fr_number(rates[code], 4), delta(None)])
    return table_html(["Paire", "Cours", "Séance"], rows, "Cours des devises", "tm-fx") if rows else EMPTY


def africa_html(stocks) -> str:
    gains, losses = top_moves(stocks, 1, 5)
    if not gains and not losses:
        return EMPTY
    rows = []
    for title, moves in (("Plus fortes hausses", gains), ("Plus fortes baisses", losses)):
        if moves:
            rows.append(f'<tr class="tm-group"><th colspan="3">{title}</th></tr>')
            rows += [
                f'<tr><td class="tm-name"><a href="{theme.fiche_url(q.symbol)}" target="_self">{esc(q.name)}</a> '
                f'<small>{esc(q.group)}</small></td><td class="tm-n">{theme.price(q.last)}</td>'
                f'<td class="tm-n">{delta(change)}</td></tr>'
                for change, q in moves
            ]
    return (
        f'<table class="tm-table tm-afr"><caption class="tm-sr">Plus fortes hausses et baisses des bourses africaines'
        f'</caption><tbody>{"".join(rows)}</tbody></table>'
    )


def crypto_html(coins) -> str:
    top = [c for c in coins if c.symbol.upper() not in STABLES][:8]
    if not top:
        return EMPTY
    rows = [
        [
            f'<a href="{theme.coin_url(c.id)}" target="_self"><b>{esc(c.symbol.upper())}</b></a> '
            f'<small class="tm-extra">{esc(c.name)}</small>',
            f"{theme.price(c.price)} €",
            delta(c.change_24h),
        ]
        for c in top
    ]
    return table_html(["Crypto", "Cours", "24 h"], rows, "Les huit premières cryptomonnaies, en euros", "tm-cry")


def news_html(articles) -> str:
    latest = sorted(articles, key=lambda a: a.published, reverse=True)[:NEWS_ROWS]
    if not latest:
        return EMPTY
    rows = "".join(
        f'<tr><td class="tm-time"><time datetime="{a.published.isoformat()}" title="{esc(theme.clock(a.published))}">'
        f'{a.published.astimezone(theme.DISPLAY_TZ):%H:%M}</time></td><td class="tm-src">{esc(a.source)}</td>'
        f'<td class="tm-title"><a href="{safe_url(a.url)}" target="_blank" rel="noopener noreferrer">{esc(a.title)}</a>'
        f'<span class="tm-sub">{esc(a.source)} · {esc(CATEGORIES.get(a.category, a.category))}</span></td>'
        f'<td class="tm-cat">{esc(CATEGORIES.get(a.category, a.category))}</td></tr>'
        for a in latest
    )
    return (
        '<table class="tm-table tm-news"><caption class="tm-sr">Les dernières dépêches</caption><thead><tr>'
        '<th>Heure</th><th class="tm-src">Source</th><th>Titre</th><th class="tm-cat">Rubrique</th></tr></thead>'
        f"<tbody>{rows}</tbody></table>"
    )
