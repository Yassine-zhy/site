"""Le poste de marché de la page « Terminal » (views/terminal.py) : son style, les données de la carte des marchés et
le HTML de chaque panneau. Des fonctions pures (aucun appel à Streamlit ni au réseau) : les tests les appellent
directement.
"""

import hashlib
import json
import math
import re
from dataclasses import replace
from datetime import datetime, time, timezone
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

import scene3d
import theme
from core.config import CATEGORIES
from core.filters import normalize
from core.market import top_moves
from theme import esc, safe_url
from ui import search_companies

STABLES = {"USDT", "USDC", "DAI"}  # des cryptomonnaies dont le cours ne bouge pas : hors du classement des pièces
INDEX_GROUPS = ("Amériques", "Europe", "Asie")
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

# La carte des marchés (static/fv3d/marketmap.js) : le fichier, sa version (le navigateur recharge quand il change) et
# le petit chargeur du composant. Le moteur 3D n'y est pour rien : la carte est du DOM.
MAP_JS = Path(__file__).parent / "static" / "fv3d" / "marketmap.js"
MAP_VERSION = hashlib.sha256(MAP_JS.read_bytes()).hexdigest()[:12]
MAP_LOADER = """
export default async function (component) {
  const { data } = component;
  // L'adresse du site : la même que dans le chargeur de scene3d.py (aussi dans un sous-dossier)
  const script = document.querySelector('script[src*="static/js/index"]');
  const base = script ? script.src.split("static/js/")[0] : location.origin + "/";
  try {
    await import(`${base}app/static/fv3d/marketmap.js?v=${data.v}`);
  } catch (error) {
    console.warn("FinVeille : carte des marchés indisponible", error);
  }
}
"""
# Les onglets de la carte, le monde d'abord : (clé, titre, borne de couleur en %). Le CAC 40 n'a plus le sien : c'est le
# groupe « France » de l'onglet Europe.
MAP_TABS = (
    ("monde", "MONDE", 3.0), ("usa", "ÉTATS-UNIS", 3.0), ("europe", "EUROPE", 3.0), ("canada", "CANADA", 3.0),
    ("afrique", "AFRIQUE", 3.0), ("crypto", "CRYPTO", 6.0),
)
MAP_MAX = 300  # valeurs par onglet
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
/* la grille : trois colonnes à partir de 1100 px, sinon tout s'empile (la carte d'abord) */
.st-key-tm_grid { display: grid !important; grid-template-columns: minmax(0, 1fr); gap: 10px;
  grid-template-areas: "center" "left" "right"; align-items: stretch; }
.st-key-tm_grid > :has(> .st-key-tm_left) { grid-area: left; }
.st-key-tm_grid > :has(> .st-key-tm_center) { grid-area: center; display: flex; flex-direction: column; }
.st-key-tm_grid > :has(> .st-key-tm_right) { grid-area: right; }
@media (min-width: 1100px) {
  .st-key-tm_grid { grid-template-columns: minmax(240px, 1fr) minmax(0, 2.8fr) minmax(240px, 1fr);
  grid-template-areas: "left center right"; }
}
/* la carte prend toute la hauteur que lui laissent les colonnes voisines (560 px au moins sur ordinateur) */
.st-key-tm_center { flex: 1; display: flex !important; flex-direction: column; }
.st-key-tm_center > :has(> .st-key-tm_p_map) { flex: 1; display: flex; flex-direction: column; }
.st-key-tm_p_map { flex: 1; display: flex !important; flex-direction: column; }
/* (le fragment ajoute un bloc autour de la carte : c'est l'enfant direct du panneau qui prend la hauteur) */
.st-key-tm_p_map > :has(.fv-mm) { position: relative; flex: 1 1 560px; min-height: 560px; }
.st-key-tm_p_map [data-testid="stElementContainer"]:has(.fv-mm) { position: static; }
.st-key-tm_p_map [data-testid="stHtml"]:has(.fv-mm) { position: absolute; inset: 0; }
@media (max-width: 1099px) {  /* tablette : la carte en premier, sur 520 px */
  .st-key-tm_p_map > :has(.fv-mm) { flex: none; height: 520px; min-height: 520px; }
}
@media (max-width: 699px) {  /* téléphone : 420 px */
  .st-key-tm_p_map > :has(.fv-mm) { height: 420px; min-height: 420px; }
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
/* les deux petites maquettes (le globe et les pièces) */
.st-key-fvterm .fv-obj-wrap { margin: 0; }
.st-key-fvterm .fv-obj { aspect-ratio: auto; height: 180px; background: transparent; }
.tm-mini .fv-obj-label { display: none; }
.st-key-fvterm .fv-obj-canvas { -webkit-mask-image: none; mask-image: none; }
.st-key-fvterm .fv-obj-tip, .st-key-fvterm .fv-obj-label { border-radius: 2px !important; backdrop-filter: none; }
.st-key-fvterm .fv-obj-tip { background: #000 !important; border: 1px solid var(--tm-amber) !important; font: 600
  12px/1.4 var(--tm-mono);
  color: var(--tm-text); }
.st-key-fvterm .fv-obj-tip small { color: var(--tm-amber); font: 400 11px/1.4 var(--tm-mono); }
.st-key-fvterm .fv-obj-wrap figcaption { display: none; }
/* la carte des marchés (static/fv3d/marketmap.js dessine les onglets, les tuiles et la légende dans .fv-mm) */
.fv-mm { position: relative; display: flex; flex-direction: column; height: 100%; background: #050505;
  font-family: Inter, system-ui, sans-serif; }
.fv-mm .mm-wait { margin: 0; padding: 14px 10px; font: 400 12px/1.4 var(--tm-mono); color: var(--tm-muted); }
.mm-tabs { display: flex; flex: none; align-items: stretch; gap: 2px; padding: 0 6px; border-bottom: 1px solid
  var(--tm-line); }
.fv-mm button.mm-tab { appearance: none; margin: 0 0 -1px; padding: 7px 10px 6px; font: 600 12px/1.3 var(--tm-mono);
  letter-spacing: .08em; text-transform: uppercase; color: var(--tm-muted); background: transparent; border: 0;
  border-bottom: 2px solid transparent; border-radius: 0; cursor: pointer; }
.fv-mm button.mm-tab:hover { color: var(--tm-text); }
.fv-mm button.mm-tab[aria-pressed="true"] { color: var(--tm-amber); border-bottom-color: var(--tm-amber); }
.fv-mm button.mm-tab:focus-visible { outline: 1px solid var(--tm-amber); outline-offset: -1px; }
.mm-count { margin-left: auto; align-self: center; padding-right: 4px; font: 400 11px/1.3 var(--tm-mono);
  color: var(--tm-muted); white-space: nowrap; }
.mm-stage { position: relative; flex: 1; min-height: 0; overflow: hidden; background: #050505; }
.mm-g { position: absolute; height: 14px; overflow: hidden; white-space: nowrap; padding-left: 1px;
  font: 600 11px/14px Inter, system-ui, sans-serif; letter-spacing: .04em; color: #9aa0a6; pointer-events: none; }
.mm-t { position: absolute; box-sizing: border-box; overflow: hidden; background: #2b2f36; cursor: default;
  transition: background-color 400ms linear; font-family: Inter, system-ui, sans-serif;
  font-variant-numeric: tabular-nums; font-feature-settings: "tnum"; }
.mm-t[role="link"] { cursor: pointer; }
.mm-t:hover, .mm-t:focus-visible { outline: 1px solid var(--tm-amber); outline-offset: -1px; z-index: 2; }
.mm-t:focus { outline: none; }
.mm-t:focus-visible { outline: 1px solid var(--tm-amber); }
.mm-x { display: flex; flex-direction: column; align-items: center; justify-content: center; box-sizing: border-box;
  width: 100%; height: 100%; text-align: center; pointer-events: none; }
.mm-x span { display: block; max-width: none; white-space: nowrap; }
.mm-p { opacity: .85; }
.mm-legend { display: flex; flex: none; flex-wrap: wrap; align-items: center; gap: 4px 14px; padding: 6px 10px;
  border-top: 1px solid var(--tm-line); font: 400 11px/1.3 var(--tm-mono); color: var(--tm-muted); }
.mm-key { display: inline-flex; gap: 1px; }
.mm-key i { box-sizing: border-box; min-width: 46px; padding: 3px 4px; font: 600 10.5px/1.2 var(--tm-mono);
  font-style: normal; text-align: center; white-space: nowrap; }
.mm-key-note { margin-left: auto; white-space: nowrap; }
.mm-tip { position: absolute; z-index: 5; display: none; max-width: 260px; padding: 6px 9px; pointer-events: none;
  background: #000; border: 1px solid var(--tm-amber); border-radius: 2px; font: 400 12px/1.45 var(--tm-mono);
  color: var(--tm-text); }
.mm-tip b { display: block; font: 700 13px/1.4 Inter, system-ui, sans-serif; }
.mm-tip span { display: block; }
.mm-tip .mm-tip-sub { color: var(--tm-muted); font-size: 11px; }
.mm-tip .mm-tip-price { font-variant-numeric: tabular-nums; }
.mm-tip .mm-tip-open { margin-top: 3px; color: var(--tm-amber); font-size: 11px; }
.mm-tip .mm-up { color: var(--tm-up); font-weight: 700; }
.mm-tip .mm-down { color: var(--tm-down); font-weight: 700; }
.mm-tip .mm-flat { color: var(--tm-muted); font-weight: 700; }
@media (prefers-reduced-motion: reduce) { .mm-t { transition: none; } }
@media (max-width: 699px) {
  /* six onglets sur 390 px : serrés, sur une seule ligne (la liste défile s'il le faut), sans le décompte */
  .mm-tabs { gap: 0; padding: 0 2px; overflow-x: auto; scrollbar-width: none; }
  .fv-mm button.mm-tab { flex: none; margin: 0; padding: 11px 6px 10px; min-height: 40px; font-size: 10.5px;
    letter-spacing: .02em; white-space: nowrap; }
  .mm-count { display: none; }
  .mm-key i { min-width: 0; flex: 1; padding: 3px 1px; font-size: 10px; }
  .mm-key { flex: 1 1 100%; }
  .mm-key-note { display: none; }
}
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


# --- La carte des marchés : les données de la page ------------------------------------------------------------------

# La devise des cours d'une place, d'après le suffixe Yahoo du symbole (ou le préfixe d'une bourse africaine)
CURRENCY_SUFFIXES = {
    ".PA": "€", ".AS": "€", ".DE": "€", ".SW": "CHF", ".CO": "DKK", ".T": "JPY", ".TO": "CAD", ".HK": "HKD",
    ".KS": "KRW", ".SR": "SAR", ".JO": "ZAc", ".CA": "EGP",
}
CURRENCY_PREFIXES = {"NGX:": "NGN", "BRVM:": "FCFA", "CSE:": "MAD", "NSE:": "KES"}
NBSP = "\u00a0"


def rounded(value) -> float | None:
    """Une variation arrondie à 0,01, ou None si elle est inconnue ou n'est pas un nombre fini."""
    return round(float(value), 2) if value is not None and math.isfinite(float(value)) else None


def currency(symbol: str) -> str:
    """La devise d'un cours : « € » pour Paris, « CAD » pour Toronto…, le dollar américain sans suffixe."""
    for prefix, code in CURRENCY_PREFIXES.items():
        if symbol.startswith(prefix):
            return code
    return next((code for suffix, code in CURRENCY_SUFFIXES.items() if symbol.endswith(suffix)), "$")


def quote_time(source) -> str | None:
    """L'heure (« 15:42 », à Paris) du cours d'un objet qui a un attribut `asof` (un datetime), sinon None."""
    moment = getattr(source, "asof", None)
    if not isinstance(moment, datetime):
        return None
    return (moment.astimezone(theme.DISPLAY_TZ) if moment.tzinfo else moment).strftime("%H:%M")


# Le libellé court d'une tuile moyenne ou petite : le nom entier s'il tient en 9 caractères, sinon cette table, sinon le
# symbole (sans la place : « .PA », « .HK »…) quand ce n'est pas que des chiffres, sinon les premiers mots du nom.
SHORT_NAMES = {
    "Saudi Aramco": "Aramco", "Berkshire Hathaway": "Berkshire", "EssilorLuxottica": "Essilor",
    "Schneider Electric": "Schneider", "TotalEnergies": "Total", "Société Générale": "SocGen",
    "Crédit Agricole": "Crédit A.", "Dassault Systèmes": "Dassault", "STMicroelectronics": "STMicro",
    "Unibail-Rodamco-Westfield": "Unibail", "Saint-Gobain": "Gobain", "Pernod Ricard": "Pernod",
    "Bureau Veritas": "Veritas", "Teleperformance": "Teleperf.", "Air Liquide": "Air Liq.", "BNP Paribas": "BNP",
    "ArcelorMittal": "Arcelor", "Novo Nordisk": "Novo", "Johnson & Johnson": "J&J", "Procter & Gamble": "P&G",
    "Goldman Sachs": "Goldman", "American Express": "AmEx", "Sherwin-Williams": "Sherwin", "Stellantis": "STLA",
    "Pétrolière Impériale": "Impériale", "Wheaton Precious Metals": "Wheaton", "Brookfield": "Brookf.",
    "Brookfield Asset Management": "BAM", "Financière Sun Life": "Sun Life", "Power Corporation": "Power",
    "Great-West Lifeco": "Lifeco", "Waste Connections": "Waste Co.", "Thomson Reuters": "Thomson",
    "Canadian Tire": "Can. Tire", "Banque Scotia": "Scotia", "Banque Nationale": "Nationale", "Banque Royale": "RBC",
    "Franco-Nevada": "Franco-N.", "Alamos Gold": "Alamos", "First Quantum": "First Q.", "Agnico Eagle": "Agnico",
    "Couche-Tard": "Couche-T.", "George Weston": "Weston", "Groupe TMX": "TMX", "Tourmaline": "Tourmal.",
}
STOP_WORDS = {"de", "du", "des", "la", "le", "of", "the", "and", "&", "et"}


def short_label(name: str, symbol: str) -> str:
    """Le libellé court (9 caractères au plus) d'une valeur, pour une tuile trop petite pour son nom : le nom s'il
    tient, sinon la table SHORT_NAMES, sinon le symbole sans suffixe de place (« MC.PA » donne « MC ») sauf s'il n'est
    fait que de chiffres (« 7203 »), sinon les premiers mots du nom, tronqués à 8 caractères."""
    name = " ".join(name.split())
    if name in SHORT_NAMES:
        return SHORT_NAMES[name]
    if len(name) <= 9:
        return name
    code = re.sub(r"\.[A-Z]{1,3}$", "", symbol.split(":")[-1])
    if code and not code.isdigit() and len(code) <= 8:
        return code
    words = name.split()
    label = ""
    for word in words:
        if len(f"{label} {word}".strip()) > 8:
            break
        label = f"{label} {word}".strip()
    while label.split(" ")[-1].lower() in STOP_WORDS and " " in label:
        label = label.rsplit(" ", 1)[0]
    if not label:  # un premier mot de plus de 8 caractères : coupé au trait d'union, sinon à 8 caractères
        first = words[0].split("-")[0]
        label = first if len(first) >= 3 else words[0]
        label = label[:8].rstrip("-'’. ")
    return label


def map_item(
    name: str, full: str, symbol: str, group: str, weight: float, change: float, price: str, url: str, source
) -> dict:
    """Une valeur de la carte : {n nom court, a libellé court (tuiles moyennes et petites), f nom complet, s symbole,
    g groupe, w poids, c variation (brute : le navigateur calcule la couleur), p cours avec sa devise, k fiche, t heure
    du cours, l 1 si en temps réel}."""
    item = {
        "n": name, "a": short_label(name, symbol), "f": full, "s": symbol, "g": group, "w": float(weight),
        "c": rounded(change), "p": price, "k": url,
    }
    if heure := quote_time(source):
        item["t"] = heure
    if getattr(source, "live", None) is True:
        item["l"] = 1
    return item


def map_quote_items(quotes, place: str, scale: tuple[dict, float] | None = None) -> list[dict]:
    """Les valeurs d'une liste de cours (en %) qui ont une variation : le groupe est le `group` du cours (le secteur
    d'une place, le pays d'une valeur du monde ou de l'Afrique), le poids vient de scene3d (les mêmes ordres de
    grandeur que les maquettes de l'accueil). `scale` : (poids par symbole, poids par défaut), à la place de ceux de la
    place."""
    weights, default = scale or scene3d.CITY_WEIGHTS[place]
    items = [
        map_item(
            q.name, q.name, q.symbol, q.group or "", weights.get(q.symbol, default), q.change,
            f"{theme.price(q.last)}{NBSP}{currency(q.symbol)}", theme.fiche_url(q.symbol), q,
        )
        for q in quotes
        if q.unit == "%" and rounded(q.change) is not None and math.isfinite(q.last)
    ]
    return sorted(items, key=lambda item: -item["w"])[:MAP_MAX]


def map_coin_items(coins) -> list[dict]:
    """Les cryptomonnaies qui ont une capitalisation et une variation sur 24 h, à plat : le poids est la capitalisation
    (en euros, comme le cours)."""
    items = [
        map_item(
            c.name, c.name, c.symbol.upper(), "", c.market_cap, c.change_24h, f"{theme.price(c.price)}{NBSP}€",
            theme.coin_url(c.id), c,
        )
        for c in coins
        if c.id and c.market_cap and c.market_cap > 0 and rounded(c.change_24h) is not None
    ]
    return sorted(items, key=lambda item: -item["w"])[:MAP_MAX]


# L'Europe : les géants européens du monde (core.market.WORLD) et le CAC 40, groupés par pays (le CAC 40 devient le
# groupe « France »). Deux échelles à réunir : les poids du monde sont des capitalisations en milliards de dollars, ceux
# du CAC 40 des pourcentages de l'indice (LVMH, 10,5) : un point de l'indice vaut environ 20 milliards de dollars.
EUROPE_COUNTRIES = frozenset({
    "France", "Pays-Bas", "Allemagne", "Danemark", "Suisse", "Royaume-Uni", "Italie", "Espagne", "Belgique", "Irlande",
    "Suède", "Norvège", "Finlande",
})
CAC_BILLIONS = 20.0


def europe_scale() -> tuple[dict, float]:
    """Les poids de l'onglet Europe, en milliards de dollars : ceux du monde pour les géants, ceux du CAC 40 (convertis)
    pour les autres ; une valeur inconnue pèse comme une petite valeur du CAC 40."""
    weights = {symbol: weight * CAC_BILLIONS for symbol, weight in scene3d.WEIGHTS.items()}
    return weights | scene3d.WORLD_WEIGHTS, 0.5 * CAC_BILLIONS


def europe_quotes(world, cac40) -> list:
    """Les cours de l'onglet Europe : les valeurs européennes du monde, puis celles du CAC 40 qui n'y sont pas, toutes
    groupées par pays."""
    found = {q.symbol: q for q in world if q.group in EUROPE_COUNTRIES}
    for quote in cac40:
        found.setdefault(quote.symbol, replace(quote, group="France"))
    return list(found.values())


def market_map_data(world, cac40, africa_stocks, coins, usa=(), canada=()) -> dict:
    """Les données de la carte : un onglet par marché qui a des valeurs (Monde, États-Unis, Europe, Canada, Afrique,
    Crypto). Chaque onglet a sa borne de couleur (la variation, en %, qui donne le rouge ou le vert le plus vif)."""
    items = {
        "monde": map_quote_items(world, "monde"),
        "usa": map_quote_items(usa, "usa"),
        "europe": map_quote_items(europe_quotes(world, cac40), "france", europe_scale()),
        "canada": map_quote_items(canada, "canada"),
        "afrique": map_quote_items(africa_stocks, "afrique"),
        "crypto": map_coin_items(coins),
    }
    tabs = [{"id": key, "name": name, "bound": bound, "items": items[key]} for key, name, bound in MAP_TABS]
    return {"tabs": [tab for tab in tabs if tab["items"]]}


def market_map_html(data: dict) -> str:
    """La carte (ou « données indisponibles » sans aucun marché) : un conteneur et ses données en JSON, que marketmap.js
    transforme en onglets, tuiles et légende. Sans JavaScript, le conteneur reste vide."""
    if not data["tabs"]:
        return EMPTY
    names = ", ".join(tab["name"].title() for tab in data["tabs"])
    label = (
        f"Carte des marchés ({names}) : chaque valeur est un rectangle, d'autant plus grand que son entreprise est "
        "grosse, vert si elle monte, rouge si elle baisse. Entrée sur une tuile ouvre la fiche de la valeur."
    )
    payload = escape(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    return (
        f'<div class="fv-mm" data-mm="{payload}" role="region" aria-label="{escape(label)}">'
        '<p class="mm-wait">Chargement de la carte…</p></div>'
    )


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


def directory(world, cac40, africa_stocks, coins, usa=(), canada=()) -> list[tuple[str, str, str, str]]:
    """Les valeurs déjà chargées pour le cosmos : (nom, symbole, adresse de la fiche, place). La recherche les trouve
    sans réseau."""
    found = [
        (q.name, q.symbol, theme.fiche_url(q.symbol), place)
        for place, quotes in (
            ("Monde", world), ("États-Unis", usa), ("Canada", canada), ("CAC 40", cac40), ("Afrique", africa_stocks)
        )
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
