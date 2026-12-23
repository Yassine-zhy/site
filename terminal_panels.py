"""Le poste de marché de la page « Terminal » (views/terminal.py) : son style, les données de la carte des marchés et
le HTML de chaque panneau (barre des places, moniteur de 18 mini-graphiques, secteurs, mouvements, grand graphique,
tableaux). Des fonctions pures (aucun appel à Streamlit ni au réseau) : les tests les appellent directement.
"""

import base64
import hashlib
import json
import math
import re
from collections import defaultdict
from dataclasses import replace
from datetime import datetime, time, timedelta
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

import altair as alt
import pandas as pd

import scene3d
import theme
from core.config import CATEGORIES
from core.filters import normalize
from core import africa as africa_core
from core.calendars import HOLIDAY, session
from core.market import top_moves, up_to_quote
from theme import esc, safe_url
from ui import search_companies

STABLES = {"USDT", "USDC", "DAI"}  # des cryptomonnaies dont le cours ne bouge pas : hors du classement des pièces
INDEX_GROUPS = ("Amériques", "Europe", "Asie")
NEWS_ROWS = 20
EMPTY = '<p class="tm-empty">— données indisponibles</p>'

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
    ("monde", "Monde", 3.0), ("usa", "États-Unis", 3.0), ("europe", "Europe", 3.0), ("canada", "Canada", 3.0),
    ("afrique", "Afrique", 3.0), ("crypto", "Crypto", 6.0),
)
MAP_MAX = 300  # valeurs par onglet
MAP_EXPONENT = 0.6  # la surface d'une tuile suit la capitalisation puissance 0,6 : les géants n'écrasent plus tout


# Le style de la page : la feuille est scopée sur le conteneur « fvterm » (la page est toujours noire, quel que soit
# le thème)
STYLE = """<style>
.st-key-fvterm { --tm-panel: var(--fv-surface); --tm-line: var(--fv-line); --tm-sep: var(--fv-line);
  --tm-text: var(--fv-text); --tm-muted: var(--fv-muted); --tm-accent: var(--fv-brand); --tm-up: var(--fv-up);
  --tm-down: var(--fv-down); --tm-hover: var(--fv-hover); --tm-field: var(--fv-sunken); --tm-font: "Inter", var(--fv-sans);
  --tm-r: 18px; color: var(--tm-text); font-variant-numeric: tabular-nums; gap: 16px; min-width: 0; }
/* la page est large : le poste de marché a besoin de place (les autres pages gardent leur colonne de 1240 px) */
.stApp:has(.st-key-fvterm) [data-testid="stMainBlockContainer"] { max-width: 1440px; }
/* les rangées : un seul bloc sur téléphone et tablette ; à partir de 1100 px, la carte et ses deux panneaux, le
   graphique et les dépêches, puis les quatre tableaux */
.st-key-tm_r_map, .st-key-tm_r_chart, .st-key-tm_r_tab { display: grid !important; gap: 16px;
  grid-template-columns: minmax(0, 1fr); align-items: stretch; }
.st-key-tm_r_map > *, .st-key-tm_r_chart > *, .st-key-tm_r_tab > *, .st-key-tm_side > * { min-width: 0;
  display: flex !important; flex-direction: column; }
.st-key-tm_r_map > * > [class*="st-key-tm_p_"], .st-key-tm_r_chart > * > [class*="st-key-tm_p_"],
.st-key-tm_r_tab > * > [class*="st-key-tm_p_"], .st-key-tm_side > * > [class*="st-key-tm_p_"] { flex: 1; }
.st-key-tm_side { gap: 16px !important; min-width: 0; flex: 1; }
.st-key-tm_side > * { flex: 1; }
@media (min-width: 641px) and (max-width: 1099px) { .st-key-tm_r_tab { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (min-width: 1100px) {
  .st-key-tm_r_map, .st-key-tm_r_chart { grid-template-columns: minmax(0, 2fr) minmax(300px, 1fr); }
  .st-key-tm_r_tab { grid-template-columns: repeat(4, minmax(0, 1fr)); }
}
/* un panneau : fond var(--fv-surface), filet de 1 px, coins presque carrés */
[class*="st-key-tm_p_"] { gap: 0 !important; background: var(--tm-panel); border: 1px solid var(--tm-line);
  border-radius: 2px; padding: 0 !important; min-width: 0; overflow: hidden; }
[class*="st-key-tm_p_"] [data-testid="stElementContainer"] { width: 100% !important; }
.tm-head { display: flex; align-items: baseline; gap: 16px; padding: 7px 10px; border-bottom: 1px solid
  var(--tm-line); }
.stApp .st-key-fvterm h2.tm-title { margin: 0 !important; padding: 0 !important; font: 700 13px/1.4 var(--tm-font)
  !important;   color: var(--tm-accent) !important; }
.tm-head small { margin-left: auto; font: 400 11px/1.4 var(--tm-font); color: var(--tm-muted); white-space: nowrap;
  overflow: hidden; text-overflow: ellipsis; min-width: 0; }
.tm-empty { margin: 0; padding: 14px 10px; font: 400 12px/1.4 var(--tm-font); color: var(--tm-muted); }
/* les tableaux : denses, chiffres alignés */
.tm-table { width: 100%; border-collapse: collapse; table-layout: auto; font: 400 12.5px/1.35 var(--tm-font); }
.tm-table th { padding: 4px 8px; text-align: left; font: 600 10.5px/1.3 var(--tm-font); 
   color: var(--tm-muted); background: transparent; border-bottom: 1px solid var(--tm-line); }
.tm-table td { padding: 3px 8px; border-bottom: 1px solid var(--tm-sep); background: transparent; vertical-align:
  baseline; }
.tm-table tbody tr:last-child td { border-bottom: 0; }
.tm-table tbody tr:hover td { background: var(--tm-hover); }
.tm-table .tm-n { text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }
.tm-table th.tm-n { text-align: right; }
.tm-table td.tm-name { width: 100%; max-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  font-family: var(--fv-sans, system-ui, sans-serif); }
.tm-table td small { color: var(--tm-muted); font-size: 11px; }
.tm-table tr.tm-group th { padding-top: 7px; color: var(--tm-accent); border-bottom: 1px solid var(--tm-sep); }
.st-key-fvterm a { color: var(--tm-text) !important; text-decoration: none !important; }
.st-key-fvterm a:hover, .st-key-fvterm a:focus-visible { color: var(--tm-accent) !important; }
.st-key-fvterm a:focus-visible { outline: 1px solid var(--tm-accent); outline-offset: 1px; }
.tm-up { color: var(--tm-up); }
.tm-down { color: var(--tm-down); }
.tm-flat { color: var(--tm-muted); }
.st-key-fvterm a .tm-up { color: var(--tm-up); }
.st-key-fvterm a .tm-down { color: var(--tm-down); }
.st-key-fvterm a .tm-flat { color: var(--tm-muted); }
.tm-sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
/* la barre de commande */
.st-key-tm_cmd { align-items: center !important; gap: 16px !important; padding: 6px 10px; background: var(--tm-panel);
  border: 1px solid var(--tm-line); border-radius: 2px; }
.st-key-tm_cmd [data-testid="stTextInput"] { flex: 1 1 260px; min-width: 200px; }
.st-key-tm_cmd [data-baseweb="input"], .st-key-tm_cmd [data-baseweb="base-input"] { background: var(--tm-field) !important;
  border: 1px solid var(--tm-line) !important; border-radius: 2px !important; }
.st-key-tm_cmd input { padding: 6px 8px !important; font: 400 13px/1.4 var(--tm-font) !important; color:
  var(--tm-text) !important;
  background: var(--tm-field) !important; caret-color: var(--tm-accent); -webkit-text-fill-color: var(--tm-text); }
.st-key-tm_cmd input::placeholder { color: var(--fv-muted) !important; -webkit-text-fill-color: var(--fv-muted); opacity: 1; }
.st-key-tm_cmd [data-baseweb="input"]:focus-within { border-color: var(--tm-accent) !important; }
.tm-hits { display: flex; flex-wrap: wrap; gap: 4px 8px; margin: 0; padding: 6px 10px; background: var(--tm-panel);
  border: 1px solid var(--tm-line); border-radius: 2px; font: 400 12px/1.4 var(--tm-font); }
.tm-hits a { padding: 2px 8px; border: 1px solid var(--tm-line); border-radius: 2px; }
.tm-hits small { color: var(--tm-muted); }
.tm-hits .tm-none { color: var(--tm-muted); }
/* la barre des places : huit horloges, l'état de la séance et l'indice ; elle défile dans son cadre quand elle est trop
   étroite */
.tm-places { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(156px, 1fr); overflow-x: auto;
  background: var(--tm-panel); border: 1px solid var(--tm-line); border-radius: 2px; scrollbar-width: thin;
  scrollbar-color: var(--fv-line-strong) transparent; }
.tm-place { display: flex; flex-direction: column; gap: 1px; min-width: 0; padding: 7px 10px 6px;
  border-right: 1px solid var(--tm-sep); }
.tm-place:last-child { border-right: 0; }
.tm-place-top { display: flex; align-items: center; justify-content: space-between; gap: 6px; }
.tm-place-city { font: 700 12px/1.4 var(--tm-font);   color:
  var(--tm-text); white-space: nowrap; }
.tm-pill { padding: 0 5px; font: 700 9.5px/1.5 var(--tm-font);  border-radius: 2px;
  color: var(--tm-muted); border: 1px solid var(--fv-line-strong); white-space: nowrap; }
.tm-place.is-open .tm-pill { color: transparent; background: var(--tm-up); border-color: var(--tm-up); }
.tm-place-time { font: 600 18px/1.25 var(--tm-font); font-variant-numeric: tabular-nums; color: var(--tm-text); }
.tm-place:not(.is-open) .tm-place-time { color: var(--tm-text); }
.tm-place-idx { display: flex; justify-content: space-between; gap: 6px; min-height: 16px; font: 400 11.5px/1.4
  var(--tm-font); color: var(--tm-muted); white-space: nowrap; }
.tm-place-idx > span:first-child { overflow: hidden; text-overflow: ellipsis; }
/* le moniteur : dix-huit cases, un filet de 1 px entre elles */
.tm-mon { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 1px; background: var(--tm-sep); }
.tm-cell { display: flex; flex-direction: column; gap: 1px; min-width: 0; padding: 7px 10px 6px;
  background: var(--tm-panel); }
.tm-cell:hover { background: var(--tm-hover); }
.tm-cell-top { display: flex; align-items: baseline; gap: 7px; min-width: 0; }
.tm-cell-code { flex: none; font: 700 11px/1.4 var(--tm-font);  color: var(--tm-accent); }
.tm-cell-name { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font: 400 11px/1.4
  var(--fv-sans, system-ui, sans-serif); color: var(--tm-muted); }
.tm-cell-mid { display: flex; justify-content: space-between; align-items: baseline; gap: 6px; }
.tm-cell-price { font: 600 15px/1.3 var(--tm-font); font-variant-numeric: tabular-nums; color: var(--tm-text);
  white-space: nowrap; }
.tm-cell-chg { font: 600 11.5px/1.3 var(--tm-font); white-space: nowrap; }
.tm-spk { display: block; width: 100%; height: 34px; margin-top: 3px; overflow: visible; }
@media (min-width: 641px) and (max-width: 1099px) { .tm-mon { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
@media (max-width: 640px) {
  .tm-mon { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .tm-cell:not(.is-main) { display: none; }
}
/* les secteurs : des barres de part et d'autre de zéro, triées */
.tm-sec { margin: 0; padding: 6px 10px 8px; list-style: none; }
.tm-sec li { display: grid; grid-template-columns: minmax(92px, 36%) minmax(0, 1fr) auto; align-items: center; gap: 8px;
  padding: 3px 0; font: 400 12px/1.4 var(--tm-font); }
.tm-sec-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-family: var(--fv-sans, system-ui,
  sans-serif); }
.tm-sec-name small { color: var(--tm-muted); font-size: 11px; }
.tm-sec-bar { position: relative; height: 12px; background: var(--tm-field); }
.tm-sec-bar::before { content: ""; position: absolute; left: 50%; top: -2px; bottom: -2px; width: 1px;
  background: var(--fv-line-strong); }
.tm-sec-bar i { position: absolute; top: 2px; bottom: 2px; }
.tm-sec-bar i.tm-up { left: 50%; background: var(--tm-up); }
.tm-sec-bar i.tm-down { right: 50%; background: var(--tm-down); }
.tm-sec-val { min-width: 76px; text-align: right; font-weight: 600; font-variant-numeric: tabular-nums;
  white-space: nowrap; }
.tm-sec-note { margin: 0; padding: 0 10px 8px; font: 400 11px/1.4 var(--tm-font); color: var(--tm-muted); }
/* les mouvements */
.tm-mov td.tm-place-name { width: 1%; white-space: nowrap; color: var(--tm-muted); font-size: 11px; }
/* le grand graphique */
.st-key-tm_chart_ctl { align-items: center !important; gap: 16px !important; padding: 6px 10px;
  border-bottom: 1px solid var(--tm-line); }
.st-key-tm_chart_ctl [data-testid="stSelectbox"] { flex: 0 1 230px; min-width: 150px; }
.st-key-tm_chart_ctl [data-testid="stSelectbox"] [role="group"] { min-height: 30px; background: var(--tm-field) !important;
  border: 1px solid var(--tm-line) !important; border-radius: 2px !important; }
.st-key-tm_chart_ctl [data-testid="stSelectbox"] [role="group"]:focus-within { border-color: var(--tm-accent) !important; }
.st-key-tm_chart_ctl [data-testid="stSelectbox"] input { padding: 4px 8px !important; font: 600 12px/1.4 var(--tm-font) !important;
  color: var(--tm-text) !important; -webkit-text-fill-color: var(--tm-text); background: transparent !important;
  caret-color: var(--tm-accent); }
.st-key-tm_chart_ctl [data-testid="stSelectbox"] button { background: transparent !important; color: var(--tm-accent) !important; }
.st-key-tm_chart_ctl [role="radiogroup"] { gap: 2px; padding: 0 !important; background: transparent !important;
  border: 0 !important; }
.st-key-tm_chart_ctl button[data-variant="segmented_control"] { min-height: 28px; padding: 0 12px; border-radius: 2px !important;
  background: var(--tm-field) !important; border: 1px solid var(--tm-line) !important; }
.st-key-tm_chart_ctl button[data-variant="segmented_control"] p { font: 600 11.5px/1 var(--tm-font) !important;
  color: var(--tm-muted) !important; }
.st-key-tm_chart_ctl button[data-variant="segmented_control"][aria-checked="true"] { background: var(--tm-accent) !important;
  border-color: var(--tm-accent) !important; }
.st-key-tm_chart_ctl button[data-variant="segmented_control"][aria-checked="true"] p { color: transparent !important; }
.st-key-tm_chart_ctl button[data-variant="segmented_control"]:hover { border-color: var(--tm-accent) !important; }
/* la liste de l'instrument s'ouvre hors du cadre (à la racine de la page) : même noir */
body:has(.st-key-fvterm) [data-testid="stSelectboxVirtualDropdown"],
body:has(.st-key-fvterm) div:has(> [data-testid="stSelectboxVirtualDropdown"]) { background: var(--fv-surface) !important;
  border: 1px solid var(--tm-line); border-radius: 2px !important; }
body:has(.st-key-fvterm) [data-testid="stSelectboxVirtualDropdown"] [role="option"] { background: transparent !important;
  color: var(--fv-text) !important; font: 500 12px/1.4 ui-monospace, "SF Mono", Menlo, Consolas, monospace !important; }
body:has(.st-key-fvterm) [data-testid="stSelectboxVirtualDropdown"] [role="option"] * { color: inherit !important;
  font: inherit !important; }
body:has(.st-key-fvterm) [data-testid="stSelectboxVirtualDropdown"] [role="option"]:hover,
body:has(.st-key-fvterm) [data-testid="stSelectboxVirtualDropdown"] [role="option"][data-focused="true"],
body:has(.st-key-fvterm) [data-testid="stSelectboxVirtualDropdown"] [role="option"][aria-selected="true"] {
  background: var(--fv-hover) !important; color: var(--fv-brand) !important; }
.tm-gstat { display: flex; flex-wrap: wrap; align-items: baseline; gap: 2px 14px; padding: 8px 10px 0;
  font: 400 12px/1.4 var(--tm-font); color: var(--tm-muted); }
.tm-gstat b { font-weight: 700; color: var(--tm-text); font-family: var(--fv-sans, system-ui, sans-serif); font-size: 14px; }
.tm-gstat .tm-last { font: 700 18px/1.2 var(--tm-font); color: var(--tm-accent); }
.tm-gstat .tm-key { display: inline-flex; align-items: center; gap: 5px; margin-left: auto; font-size: 11px; }
.tm-gstat .tm-key i { display: inline-block; width: 14px; height: 2px; background: var(--fv-muted); }
.st-key-tm_p_chart [data-testid="stVegaLiteChart"], .st-key-tm_p_chart [data-testid="stArrowVegaLiteChart"] { padding: 0 6px 6px; }
.st-key-tm_p_chart .vega-embed { width: 100%; }
/* la carte des marchés (static/fv3d/marketmap.js dessine les onglets, les tuiles et la légende dans .fv-mm) */
.st-key-tm_p_map { display: flex !important; flex-direction: column; }
/* (le fragment ajoute un bloc autour de la carte : c'est l'enfant direct du panneau qui prend la hauteur) */
.st-key-tm_p_map > :has(.fv-mm) { position: relative; flex: 1 1 712px; min-height: 712px; }
.st-key-tm_p_map [data-testid="stElementContainer"]:has(.fv-mm) { position: static; }
.st-key-tm_p_map [data-testid="stHtml"]:has(.fv-mm) { position: absolute; inset: 0; }
@media (max-width: 1099px) {  /* tablette : 560 px */
  .st-key-tm_p_map > :has(.fv-mm) { flex: none; height: 560px; min-height: 560px; }
}
@media (max-width: 640px) {  /* téléphone : 440 px */
  .st-key-tm_p_map > :has(.fv-mm) { height: 440px; min-height: 440px; }
}
.fv-mm { position: relative; display: flex; flex-direction: column; height: 100%; background: transparent;
  font-family: Inter, system-ui, sans-serif; }
.fv-mm .mm-wait { margin: 0; padding: 14px 10px; font: 400 12px/1.4 var(--tm-font); color: var(--tm-muted); }
.mm-tabs { display: flex; flex: none; align-items: stretch; gap: 2px; padding: 0 6px; border-bottom: 1px solid
  var(--tm-line); }
.fv-mm button.mm-tab { appearance: none; margin: 0 0 -1px; padding: 7px 10px 6px; font: 600 12px/1.3 var(--tm-font);
    color: var(--tm-muted); background: transparent; border: 0;
  border-bottom: 2px solid transparent; border-radius: 0; cursor: pointer; }
.fv-mm button.mm-tab:hover { color: var(--tm-text); }
.fv-mm button.mm-tab[aria-pressed="true"] { color: var(--tm-accent); border-bottom-color: var(--tm-accent); }
.fv-mm button.mm-tab:focus-visible { outline: 1px solid var(--tm-accent); outline-offset: -1px; }
.mm-count { margin-left: auto; align-self: center; padding-right: 4px; font: 400 11px/1.3 var(--tm-font);
  color: var(--tm-muted); white-space: nowrap; }
.mm-stage { position: relative; flex: 1; min-height: 0; overflow: hidden; background: transparent; }
.mm-g { position: absolute; height: 14px; overflow: hidden; white-space: nowrap; padding-left: 1px;
  font: 600 11px/14px Inter, system-ui, sans-serif;  color: var(--fv-muted); pointer-events: none; }
.mm-t { position: absolute; box-sizing: border-box; overflow: hidden; background: #2b2f36; cursor: default;
  transition: background-color 400ms linear; font-family: Inter, system-ui, sans-serif; }
.mm-t[role="link"] { cursor: pointer; }
.mm-t:hover, .mm-t:focus-visible { outline: 1px solid var(--tm-accent); outline-offset: -1px; z-index: 2; }
.mm-t:focus { outline: none; }
.mm-t:focus-visible { outline: 1px solid var(--tm-accent); }
.mm-x { display: flex; flex-direction: column; align-items: center; justify-content: center; box-sizing: border-box;
  width: 100%; height: 100%; text-align: center; pointer-events: none; }
.mm-x span { display: block; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.mm-p { opacity: .85; }
.mm-legend { display: flex; flex: none; flex-wrap: wrap; align-items: center; gap: 4px 14px; padding: 6px 10px;
  border-top: 1px solid var(--tm-line); font: 400 11px/1.3 var(--tm-font); color: var(--tm-muted); }
.mm-key { display: inline-flex; gap: 1px; }
.mm-key i { box-sizing: border-box; min-width: 46px; padding: 3px 4px; font: 600 10.5px/1.2 var(--tm-font);
  font-style: normal; text-align: center; white-space: nowrap; }
.mm-key-note { margin-left: auto; white-space: nowrap; }
.mm-tip { position: absolute; z-index: 5; display: none; max-width: 280px; padding: 6px 9px; pointer-events: none;
  background: var(--tm-field); border: 1px solid var(--tm-accent); border-radius: 2px; font: 400 12px/1.45 var(--tm-font);
  color: var(--tm-text); }
.mm-tip b { display: block; font: 700 13px/1.4 Inter, system-ui, sans-serif; }
.mm-tip span { display: block; }
.mm-tip .mm-tip-sub { color: var(--tm-muted); font-size: 11px; }
.mm-tip .mm-tip-price { font-variant-numeric: tabular-nums; }
.mm-tip .mm-tip-open { margin-top: 3px; color: var(--tm-accent); font-size: 11px; }
.mm-tip .mm-tip-row { display: flex; justify-content: space-between; gap: 14px; font-size: 11.5px; }
.mm-tip .mm-up { color: var(--tm-up); font-weight: 700; }
.mm-tip .mm-down { color: var(--tm-down); font-weight: 700; }
.mm-tip .mm-flat { color: var(--tm-muted); font-weight: 700; }
@media (prefers-reduced-motion: reduce) { .mm-t { transition: none; } }
@media (max-width: 640px) {
  /* six onglets sur 390 px : serrés, sur une seule ligne (la liste défile s'il le faut), sans le décompte */
  .mm-tabs { gap: 0; padding: 0 2px; overflow-x: auto; scrollbar-width: none; }
  .fv-mm button.mm-tab { flex: none; margin: 0; padding: 11px 6px 10px; min-height: 40px; font-size: 10.5px;
     white-space: nowrap; }
  .mm-count { display: none; }
  .mm-key i { min-width: 0; flex: 1; padding: 3px 1px; font-size: 10px; }
  .mm-key { flex: 1 1 100%; }
  .mm-key-note { display: none; }
}
/* les dépêches : dans une colonne étroite, la source et la rubrique passent sous le titre */
.tm-news td.tm-time { width: 1%; white-space: nowrap; color: var(--tm-muted); font-variant-numeric: tabular-nums; }
.tm-news td.tm-title { font-family: var(--fv-sans, system-ui, sans-serif); font-size: 13px; line-height: 1.35; }
.tm-news td.tm-title a { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.tm-news .tm-src, .tm-news .tm-cat { display: none; }
.tm-news .tm-sub { display: block; margin-top: 1px; font: 400 11px/1.3 var(--tm-font); color: var(--tm-muted); }
@media (max-width: 640px) {
  .st-key-fvterm { padding: 8px; }
  .tm-cry .tm-extra { display: none; }
  .tm-sec li { grid-template-columns: minmax(84px, 38%) minmax(0, 1fr) auto; }
}

/* ==== Étape 64 : le Terminal reprend la charte du site ==== */
.stApp:has(.st-key-fvterm) .fv-hero { margin-bottom: .2rem; }
.st-key-fvterm [class*="st-key-tm_p_"] { border: 1px solid var(--tm-line); border-radius: var(--tm-r); }
.st-key-fvterm .tm-head { align-items: baseline; padding: 16px 18px 12px; border-bottom: 0; }
.stApp .st-key-fvterm h2.tm-title { font: 650 1.08rem/1.3 var(--tm-font) !important; color: var(--tm-text) !important;
  letter-spacing: -.015em !important; }
.tm-head small { font-size: .8rem; }
.tm-table { font: 450 .86rem/1.4 var(--tm-font); }
.tm-table th { padding: 5px 18px; font: 500 .76rem/1.4 var(--tm-font); }
.tm-table td { padding: 7px 18px; }
.tm-table th + th, .tm-table td + td { padding-left: 0; }
.tm-table tr.tm-group th { padding: 12px 18px 5px; font-weight: 600; color: var(--tm-muted); }
.tm-table tr.tm-group:first-child th { padding-top: 2px; }
.tm-table .tm-n { font-weight: 550; }
.tm-up, .tm-down, .tm-flat { font-weight: 600; }
.tm-empty { padding: 4px 18px 18px; font-size: .88rem; }
.st-key-fvterm a:focus-visible { outline: 2px solid var(--tm-accent); outline-offset: 2px; border-radius: 6px; }
/* la recherche */
.st-key-tm_cmd { padding: 0; background: transparent; border: 0; }
.st-key-tm_cmd [data-testid="stTextInput"] > div { border-radius: 14px !important; min-height: 50px; }
.st-key-tm_cmd [data-baseweb="input"], .st-key-tm_cmd [data-baseweb="base-input"] { border-radius: 14px !important; }
.st-key-tm_cmd input { padding: 12px 10px !important; font: 450 1rem/1.4 var(--tm-font) !important; background: transparent !important; }
.tm-hits { padding: 12px; border-radius: 14px; gap: 8px; }
.tm-hits a { padding: 8px 12px; border-radius: 10px; font-size: .86rem; }
.tm-hits a:hover { background: var(--tm-hover); }
/* les places : un point allumé quand la séance est ouverte */
.tm-places { border-radius: var(--tm-r); grid-auto-columns: minmax(152px, 1fr); }
.tm-place { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: center; gap: 3px 6px; padding: 14px 16px 13px; }
.tm-place-top { display: contents; }
.tm-place-city, .tm-place-idx { grid-column: 1 / -1; }
.tm-place-time { grid-row: 2; } .tm-pill { grid-row: 2; grid-column: 2; }
.tm-place-city { font: 600 .86rem/1.35 var(--tm-font); }
.tm-place-time { font: 650 1.45rem/1.25 var(--tm-font); letter-spacing: -.02em; }
.tm-place:not(.is-open) .tm-place-time { color: var(--tm-muted); }
.tm-pill { display: inline-flex; align-items: center; gap: 5px; padding: 0; border: 0; border-radius: 0; font: 500 .74rem/1.4 var(--tm-font); color: var(--tm-muted); }
.tm-pill::before { content: ""; width: 7px; height: 7px; border-radius: 50%; background: var(--fv-line-strong); }
.tm-place.is-open .tm-pill { color: var(--tm-up); background: transparent; border: 0; }
.tm-place.is-open .tm-pill::before { background: var(--tm-up); }
.tm-place-idx { gap: 4px; font: 450 .76rem/1.5 var(--tm-font); }
/* le moniteur */
.tm-mon { background: var(--tm-line); border-top: 1px solid var(--tm-line); }
.tm-cell { padding: 13px 16px 11px; gap: 2px; }
.tm-cell-code { display: none; }
.tm-cell-name { font: 500 .82rem/1.4 var(--tm-font); }
.tm-cell-price { font: 650 1.08rem/1.35 var(--tm-font); letter-spacing: -.015em; }
.tm-cell-chg { font: 600 .78rem/1.3 var(--tm-font); }
.tm-spk { height: 36px; margin-top: 7px; }
.st-key-fvterm a.tm-cell:hover { background: var(--tm-hover); color: var(--tm-text) !important; }
/* les secteurs et les mouvements : les mouvements prennent la hauteur qui reste */
.st-key-tm_side > *:first-child { flex: none; }
.tm-sec { padding: 0 18px 14px; }
.stApp ul.tm-sec { padding: 0 18px 14px; margin: 0; }
.stApp ul.tm-sec > li { margin: 0; padding: 5px 0; font: 450 .86rem/1.4 var(--tm-font); }
.tm-sec-bar { height: 8px; border-radius: 4px; }
.tm-sec-bar i { top: 0; bottom: 0; }
.tm-sec-bar i.tm-up { border-radius: 0 4px 4px 0; } .tm-sec-bar i.tm-down { border-radius: 4px 0 0 4px; }
.tm-mov td.tm-place-name { padding-right: 14px; font-size: .78rem; }
/* la carte */
.fv-mm { background: transparent; padding: 0 14px 6px; }
.mm-stage { background: transparent; border-radius: 10px; }
.mm-t { border-radius: 5px; }
.mm-t:hover, .mm-t:focus-visible { outline: 2px solid var(--tm-text); outline-offset: -2px; }
.mm-tabs { width: fit-content; max-width: 100%; gap: 2px; margin-bottom: 8px; padding: 3px; border: 1px solid var(--tm-line);
  border-radius: 12px; background: var(--tm-field); overflow-x: auto; scrollbar-width: none; }
.fv-mm button.mm-tab { margin: 0; padding: 6px 12px; border: 0; border-radius: 9px; font: 550 .84rem/1.3 var(--tm-font); white-space: nowrap; }
.fv-mm button.mm-tab[aria-pressed="true"] { color: var(--tm-text); background: var(--tm-panel); box-shadow: 0 1px 3px var(--fv-shadow) !important; }
.mm-count { display: none; }
.mm-g { font: 600 .74rem/14px var(--tm-font); }
.mm-legend { padding: 10px 2px; border-top: 0; font-size: .78rem; }
.mm-key { gap: 2px; } .mm-key i { font: 600 .72rem/1.2 var(--tm-font); } .mm-key i:first-child { border-radius: 6px 0 0 6px; } .mm-key i:last-child { border-radius: 0 6px 6px 0; }
.mm-tip { padding: 10px 13px; border: 1px solid var(--fv-line-strong); border-radius: 12px; background: var(--fv-surface);
  box-shadow: 0 12px 30px var(--fv-shadow-deep) !important; font-size: .82rem; }
/* le graphique et les dépêches, à la même hauteur : la liste défile dans son cadre */
.st-key-tm_chart_ctl { padding: 0 18px 8px; border-bottom: 0; }
.st-key-tm_chart_ctl [data-testid="stSelectbox"] [role="group"] { min-height: 38px; border-radius: 12px !important; background: var(--tm-field) !important; }
.st-key-tm_chart_ctl [data-testid="stSelectbox"] input { font: 550 .9rem/1.4 var(--tm-font) !important; }
.st-key-tm_chart_ctl [role="radiogroup"] { gap: 2px; padding: 3px !important; border: 1px solid var(--tm-line) !important; border-radius: 12px; background: var(--tm-field) !important; }
.st-key-tm_chart_ctl button[data-variant="segmented_control"] { min-height: 30px; border: 0 !important; border-radius: 9px !important; background: transparent !important; }
.st-key-tm_chart_ctl button[data-variant="segmented_control"] p { font: 550 .84rem/1 var(--tm-font) !important; }
.st-key-tm_chart_ctl button[data-variant="segmented_control"][aria-checked="true"] { background: var(--tm-panel) !important; box-shadow: 0 1px 3px var(--fv-shadow) !important; }
.st-key-tm_chart_ctl button[data-variant="segmented_control"][aria-checked="true"] p { color: var(--tm-text) !important; }
.tm-gstat { padding: 4px 18px 0; font: 450 .86rem/1.4 var(--tm-font); }
.tm-gstat b { display: none; }
.tm-gstat .tm-last { font: 650 1.7rem/1.2 var(--tm-font); letter-spacing: -.025em; color: var(--tm-text); }
.st-key-tm_p_chart [data-testid="stVegaLiteChart"], .st-key-tm_p_chart [data-testid="stArrowVegaLiteChart"] { padding: 0 0 10px; }
.tm-news thead { display: none; }
.tm-news td { padding: 10px 18px; } .tm-news td.tm-time { padding-right: 12px; font-size: .8rem; }
.tm-news td.tm-title { padding-left: 0; font-size: .9rem; line-height: 1.38; font-weight: 550; }
.tm-news .tm-sub { margin-top: 3px; font: 450 .76rem/1.3 var(--tm-font); }
@media (min-width: 1100px) {
  .st-key-tm_p_nws > *:last-child { flex: 1 1 0 !important; min-height: 0; overflow-y: auto; scrollbar-width: thin; scrollbar-color: var(--fv-line-strong) transparent; }
  .st-key-tm_p_nws { height: 100%; contain: size; }
}
body:has(.st-key-fvterm) [data-testid="stSelectboxVirtualDropdown"], body:has(.st-key-fvterm) div:has(> [data-testid="stSelectboxVirtualDropdown"]) {
  border-color: var(--fv-line-strong); border-radius: 12px !important; }
body:has(.st-key-fvterm) [data-testid="stSelectboxVirtualDropdown"] [role="option"] { font: 500 .88rem/1.4 "Inter", system-ui, sans-serif !important; }
@media (max-width: 640px) {
  .st-key-fvterm { padding: 0; gap: 12px; }
  .st-key-fvterm .tm-head small { display: none; }
  .fv-mm { padding: 0 8px 4px; } .fv-mm button.mm-tab { min-height: 40px; padding: 8px 10px; font-size: .82rem; }
  .tm-table th, .tm-table td { padding-left: 14px; padding-right: 14px; }
  .tm-place-time { font-size: 1.25rem; }
}
</style>"""


# --- Petites briques ------------------------------------------------------------------------------------------------


def head_html(title: str, note: str = "") -> str:
    """L'en-tête d'un panneau : son titre (un vrai titre h2), une précision à droite."""
    small = f"<small>{esc(note)}</small>" if note else ""
    return (
        f'<div class="tm-head">'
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


# La place de cotation d'un symbole Yahoo, d'après son suffixe (ou le préfixe d'une bourse africaine) ; New York sinon
EXCHANGE_SUFFIXES = {
    "PA": "Paris", "AS": "Amsterdam", "DE": "Francfort", "SW": "Zurich", "CO": "Copenhague", "T": "Tokyo",
    "TO": "Toronto", "HK": "Hong Kong", "KS": "Séoul", "SR": "Riyad", "JO": "Johannesburg", "CA": "Le Caire",
    "L": "Londres", "MI": "Milan", "MC": "Madrid", "ST": "Stockholm", "OL": "Oslo", "HE": "Helsinki",
}
EXCHANGE_PREFIXES = {"NGX:": "Lagos", "BRVM:": "BRVM", "CSE:": "Casablanca", "NSE:": "Nairobi"}


def exchange(symbol: str) -> str:
    """La place où une valeur cote : « Paris » pour « MC.PA », « Lagos » pour « NGX:MTNN », « New York » sans suffixe."""
    for prefix, name in EXCHANGE_PREFIXES.items():
        if symbol.startswith(prefix):
            return name
    return EXCHANGE_SUFFIXES.get(symbol.rsplit(".", 1)[-1], "New York") if "." in symbol else "New York"


def display_weight(capitalisation: float) -> float:
    """Le poids affiché d'une tuile : la capitalisation compressée (puissance 0,6). Nvidia pèse 50 fois les 3M en
    bourse, mais seulement 10 fois leur surface sur la carte."""
    return max(float(capitalisation), 0.0) ** MAP_EXPONENT


def map_item(
    name: str, full: str, symbol: str, group: str, weight: float, change: float, price: str, url: str, source,
    place: str | None = None,
) -> dict:
    """Une valeur de la carte : {n nom, a libellé court (tuiles moyennes et petites), f nom complet, s symbole, g groupe,
    x place de cotation, w poids affiché (capitalisation compressée), c variation (brute : le navigateur calcule la
    couleur), p cours avec sa devise, k fiche, t heure du cours, l 1 si en temps réel}."""
    item = {
        "n": name, "a": short_label(name, symbol), "f": full, "s": symbol, "g": group,
        "x": place or exchange(symbol), "w": float(weight), "c": rounded(change), "p": price, "k": url,
    }
    if heure := quote_time(source):
        item["t"] = heure
    if getattr(source, "live", None) is True:
        item["l"] = 1
    return item


def usable(quote) -> bool:
    """Un cours qui peut avoir sa tuile : une variation en %, connue, et un dernier cours fini."""
    return quote.unit == "%" and rounded(quote.change) is not None and math.isfinite(quote.last)


def quote_item(quote, capitalisation: float, group: str | None = None) -> dict:
    """La tuile d'un cours, de poids `capitalisation` compressé ; `group` remplace le groupe du cours."""
    return map_item(
        quote.name, quote.name, quote.symbol, quote.group or "" if group is None else group,
        display_weight(capitalisation), quote.change, f"{theme.price(quote.last)}{NBSP}{currency(quote.symbol)}",
        theme.fiche_url(quote.symbol), quote,
    )


def map_quote_items(quotes, place: str, scale: tuple[dict, float] | None = None) -> list[dict]:
    """Les valeurs d'une liste de cours (en %) qui ont une variation : le groupe est le `group` du cours (le secteur
    d'une place, le pays d'une valeur du monde ou de l'Afrique), le poids vient de scene3d (les mêmes ordres de
    grandeur que les maquettes de l'accueil), compressé par `display_weight`. `scale` : (poids par symbole, poids par
    défaut), à la place de ceux de la place."""
    weights, default = scale or scene3d.CITY_WEIGHTS[place]
    items = [quote_item(q, weights.get(q.symbol, default)) for q in quotes if usable(q)]
    return sorted(items, key=lambda item: -item["w"])[:MAP_MAX]


def map_coin_items(coins) -> list[dict]:
    """Les cryptomonnaies qui ont une capitalisation et une variation sur 24 h, à plat : le poids est la capitalisation
    (en euros, comme le cours), compressée comme celle des actions."""
    items = [
        map_item(
            c.name, c.name, c.symbol.upper(), "", display_weight(c.market_cap), c.change_24h,
            f"{theme.price(c.price)}{NBSP}€", theme.coin_url(c.id), c, place="Crypto",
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


# Le monde, par région : un échantillon équilibré des valeurs chargées (les géants américains ne dépassent pas 45 % de la
# surface). Pays → région ; un pays inconnu est sa propre région.
REGIONS = (
    {country: "Europe" for country in EUROPE_COUNTRIES}
    | {country: "Asie" for country in ("Chine", "Japon", "Corée du Sud", "Taïwan", "Inde", "Hong Kong", "Singapour")}
    | {country: "Moyen-Orient" for country in ("Arabie saoudite", "Émirats arabes unis", "Qatar", "Israël")}
    | {country: "Afrique" for country in africa_core.COUNTRIES}
    | {"États-Unis": "États-Unis", "Canada": "Canada"}
)
WORLD_KEEP = {"Europe": 16, "Asie": 12, "Canada": 10, "Afrique": 10, "Moyen-Orient": 4}  # valeurs par région
WORLD_KEEP_OTHER = 6
US_SHARE = 0.45  # la part maximale des États-Unis dans la surface de l'onglet Monde
US_MIN = 4  # au moins ces valeurs américaines, quelle que soit leur part


def world_pool(world, cac40, africa_stocks, usa, canada) -> list[tuple]:
    """Toutes les valeurs chargées, une fois chacune : (cours, pays, capitalisation approchée en milliards de dollars).
    Les géants du monde d'abord (leur pays et leur poids font foi), puis les États-Unis, le Canada, le CAC 40 (ses
    poids en % de l'indice sont convertis) et l'Afrique."""
    cac_weights = {symbol: weight * CAC_BILLIONS for symbol, weight in scene3d.WEIGHTS.items()}
    found: dict[str, tuple] = {}
    for quotes, weights, default, country in (
        (world, scene3d.WORLD_WEIGHTS, 100, None),
        (usa, scene3d.USA_WEIGHTS, 60, "États-Unis"),
        (canada, scene3d.TSX_WEIGHTS, 8, "Canada"),
        (cac40, cac_weights, 0.5 * CAC_BILLIONS, "France"),
        (africa_stocks, *scene3d.CITY_WEIGHTS["afrique"], None),
    ):
        for quote in quotes:
            if usable(quote):
                found.setdefault(quote.symbol, (quote, country or quote.group or "", weights.get(quote.symbol, default)))
    return list(found.values())


def world_items(world, cac40, africa_stocks, usa, canada) -> list[dict]:
    """L'onglet Monde : les valeurs les plus lourdes de chaque région, groupées par région. Les États-Unis (35 valeurs
    sur 150) ne gardent que celles qui tiennent dans 45 % de la surface, leurs plus grosses d'abord (au moins quatre)."""
    by_region: dict[str, list[tuple]] = defaultdict(list)
    for quote, country, capitalisation in world_pool(world, cac40, africa_stocks, usa, canada):
        by_region[REGIONS.get(country, country)].append((capitalisation, quote))
    for entries in by_region.values():
        entries.sort(key=lambda entry: -entry[0])
    items = [
        quote_item(quote, capitalisation, region)
        for region, entries in by_region.items()
        if region != "États-Unis"
        for capitalisation, quote in entries[: WORLD_KEEP.get(region, WORLD_KEEP_OTHER)]
    ]
    room = sum(item["w"] for item in items) * US_SHARE / (1 - US_SHARE) if items else math.inf
    taken = 0.0
    for count, (capitalisation, quote) in enumerate(by_region.get("États-Unis", [])):
        if count >= US_MIN and taken + display_weight(capitalisation) > room:
            break
        taken += display_weight(capitalisation)
        items.append(quote_item(quote, capitalisation, "États-Unis"))
    return sorted(items, key=lambda item: -item["w"])[:MAP_MAX]


def market_map_data(world, cac40, africa_stocks, coins, usa=(), canada=()) -> dict:
    """Les données de la carte : un onglet par marché qui a des valeurs (Monde par région, États-Unis par secteur,
    Europe par pays, Canada par secteur, Afrique par pays, Crypto). Chaque onglet a sa borne de couleur (la variation,
    en %, qui donne le rouge ou le vert le plus vif). Les poids sont les capitalisations compressées (puissance 0,6)."""
    items = {
        "monde": world_items(world, cac40, africa_stocks, usa, canada),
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


# --- La barre des places --------------------------------------------------------------------------------------------

# Les huit places : (ville, fuseau, ouverture, clôture, indice Yahoo — le secours de Toronto compris). La séance est
# approximative : les jours ouvrés seulement, sans les jours fériés ni les pauses (la même règle que theme.EXCHANGES).
PLACES_BAR = (
    ("New York", "America/New_York", time(9, 30), time(16, 0), ("^GSPC",)),
    ("Toronto", "America/Toronto", time(9, 30), time(16, 0), ("^GSPTSX", "XIU.TO")),
    ("Londres", "Europe/London", time(8, 0), time(16, 30), ("^FTSE",)),
    ("Paris", "Europe/Paris", time(9, 0), time(17, 30), ("^FCHI",)),
    ("Francfort", "Europe/Berlin", time(9, 0), time(17, 30), ("^GDAXI",)),
    ("Tokyo", "Asia/Tokyo", time(9, 0), time(15, 30), ("^N225",)),
    ("Hong Kong", "Asia/Hong_Kong", time(9, 30), time(16, 0), ("^HSI",)),
    ("Johannesburg", "Africa/Johannesburg", time(9, 0), time(17, 0), ("^J203.JO", "^J200.JO")),
)


def is_open(now: datetime, zone: str, opens: time, closes: time) -> bool:
    """La séance de cette place est-elle ouverte à l'instant `now` (avec fuseau) ? Jours fériés et fermetures anticipées compris."""
    local = now.astimezone(ZoneInfo(zone))
    hours = session(zone, local.date(), opens, closes)
    return isinstance(hours, tuple) and hours[0] <= local.time() < hours[1]


def find_quote(quotes, symbols: tuple[str, ...]):
    """Le premier cours trouvé parmi les symboles donnés (l'indice, puis son secours), ou None."""
    by_symbol = {q.symbol: q for q in quotes}
    return next((by_symbol[symbol] for symbol in symbols if symbol in by_symbol), None)


SHORT = {"S&P/TSX 60": "TSX 60", "JSE All Share": "JSE", "JSE All Share Index": "JSE"}  # la place manque sous l'horloge


def places_html(now: datetime, quotes, africa_indices=()) -> str:
    """La barre des places : huit horloges (ville, heure locale, pastille Ouvert ou Fermé) et la variation de l'indice de
    la place ; Johannesburg n'a pas d'indice tant que ses cours manquent. L'heure et l'état sont ensuite tenus à jour
    dans le navigateur (static/fv3d/marketmap.js, attributs data-tz, data-open, data-close)."""
    known = [*quotes, *africa_indices]
    cells = []
    for city, zone, opens, closes, symbols in PLACES_BAR:
        local = now.astimezone(ZoneInfo(zone))
        opened = is_open(now, zone, opens, closes)
        today = session(zone, local.date(), opens, closes)
        holiday, closing = today == HOLIDAY, today[1] if isinstance(today, tuple) else closes
        index = find_quote(known, symbols)
        line = (
            f'<a class="tm-place-idx" href="{theme.fiche_url(index.symbol)}" target="_self">'
            f'<span title="{esc(index.name)}">{esc(SHORT.get(index.name.split(" (")[0], index.name))}</span><span>{delta(index.change, index.unit)}</span></a>'
            if index is not None else '<span class="tm-place-idx"></span>'
        )
        cells.append(
            f'<div class="tm-place{" is-open" if opened else ""}" data-tz="{zone}" data-day="{local:%Y-%m-%d}"{" data-holiday" if holiday else ""} '
            f'data-open="{opens.hour * 60 + opens.minute}" data-close="{closing.hour * 60 + closing.minute}">'
            f'<div class="tm-place-top"><b class="tm-place-city">{esc(city)}</b>'
            f'<span class="tm-pill">{"Ouvert" if opened else "Férié" if holiday else "Fermé"}</span></div>'
            f'<time class="tm-place-time">{local:%H:%M}</time>{line}</div>'
        )
    return f'<div class="tm-places" role="group" aria-label="Places boursières : heure, séance et indice">{"".join(cells)}</div>'


# --- Le moniteur : dix-huit mini-graphiques -------------------------------------------------------------------------

# (code court, symboles Yahoo : l'instrument, puis son secours) dans l'ordre de la grille ; les six premiers de MAIN
# restent sur téléphone
MONITOR = (
    ("SPX", ("^GSPC",)), ("IXIC", ("^IXIC",)), ("DJI", ("^DJI",)), ("TSX", ("^GSPTSX", "XIU.TO")),
    ("SX5E", ("^STOXX50E",)), ("DAX", ("^GDAXI",)), ("FTSE", ("^FTSE",)), ("CAC", ("^FCHI",)),
    ("N225", ("^N225",)), ("HSI", ("^HSI",)), ("EURUSD", ("EURUSD=X",)), ("USDJPY", ("USDJPY=X",)),
    ("OR", ("GC=F",)), ("BRENT", ("BZ=F",)), ("US10Y", ("^TNX",)), ("VIX", ("^VIX",)),
    ("BTC", ("BTC-USD",)), ("ETH", ("ETH-USD",)),
)
MAIN = ("SPX", "IXIC", "CAC", "EURUSD", "OR", "BTC")  # les six cases du téléphone
SPARK_DAYS = 22  # une séance par jour ouvré : un mois
TREND = {"light": ("#0f7a45", "#c9203d", "#8290ae"), "dark": ("#5fe0a0", "#ff6b84", "#8290ae")}  # les jetons du site
UP, DOWN, FLAT = TREND["light"]


def monitor_items(quotes) -> list[tuple[str, object]]:
    """Les instruments du moniteur qui ont un cours : [(code court, cours)], dans l'ordre de la grille."""
    by_symbol = {q.symbol: q for q in quotes}
    found = []
    for code, symbols in MONITOR:
        quote = next((by_symbol[s] for s in symbols if s in by_symbol), None)
        if quote is not None and math.isfinite(quote.last):
            found.append((code, quote))
    return found


def sparkline_svg(values, previous: float | None = None, uid: str = "x", width: int = 200, height: int = 40) -> str:
    """Une mini-courbe en SVG autonome (aucun JavaScript) : la ligne, l'aire en dégradé dessous, et une fine ligne en pointillés
    au niveau de la clôture de la veille (`previous`). Verte si la série finit au-dessus de son début, rouge si elle finit
    dessous, grise si elle est plate. Moins de deux valeurs : une chaîne vide (rien à tracer)."""
    series = [float(v) for v in values if v is not None and math.isfinite(float(v))]
    if len(series) < 2:
        return ""
    up, down, flat = TREND[theme.chart_mode()]
    color = up if series[-1] > series[0] else down if series[-1] < series[0] else flat
    marker = previous if previous is not None and math.isfinite(previous) and previous > 0 else None
    low, high = min(series), max(series)
    if marker is not None:
        low, high = min(low, marker), max(high, marker)
    span = (high - low) or 1.0
    top, bottom = 3.0, height - 3.0

    def y(value: float) -> float:
        return bottom - (value - low) / span * (bottom - top) if high > low else height / 2

    step = width / (len(series) - 1)
    line = " ".join(f"{'M' if n == 0 else 'L'}{n * step:.1f},{y(v):.1f}" for n, v in enumerate(series))
    area = f"{line} L{width},{height} L0,{height} Z"
    gradient = "spk-" + hashlib.sha1(f"{uid}|{len(series)}".encode()).hexdigest()[:8]
    dash = (
        f'<line x1="0" y1="{y(marker):.1f}" x2="{width}" y2="{y(marker):.1f}" stroke="{FLAT}" stroke-width="1" '
        'stroke-dasharray="2 3" vector-effect="non-scaling-stroke" opacity=".7"/>'
        if marker is not None else ""
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" preserveAspectRatio="none">'
        f'<defs><linearGradient id="{gradient}" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{color}" stop-opacity=".2"/><stop offset="1" stop-color="{color}" '
        'stop-opacity="0"/></linearGradient></defs>'
        f'<path d="{area}" fill="url(#{gradient})" stroke="none"/>{dash}'
        f'<path d="{line}" fill="none" stroke="{color}" stroke-width="1.5" stroke-linejoin="round" '
        'stroke-linecap="round" vector-effect="non-scaling-stroke"/></svg>'
    )


def sparkline_img(svg: str, alt: str) -> str:
    """Le SVG d'une mini-courbe comme une image (`st.html` retire le SVG intégré au HTML, pas les images `data:`) ;
    rien si la courbe est vide."""
    if not svg:
        return ""
    uri = "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()
    return f'<img class="tm-spk" src="{uri}" alt="{esc(alt)}" loading="lazy" decoding="async">'


def last_price(quote) -> str:
    """Le dernier cours : un taux (en points de base) s'affiche en % avec trois décimales."""
    return f"{theme.fr_number(quote.last, 3)}{NBSP}%" if quote.unit == "pb" else theme.price(quote.last)


def month_alt(quote) -> str:
    """Le texte de remplacement de la mini-courbe : la variation du mois."""
    try:
        return f"Un mois : {theme.signed(quote.change_over(SPARK_DAYS - 1), quote.unit)}"
    except (IndexError, ValueError, ZeroDivisionError):
        return "Un mois"


def monitor_html(quotes) -> str:
    """Le moniteur : jusqu'à dix-huit cases (code court en bleu, nom, dernier cours, variation et sparkline du mois)."""
    items = monitor_items(quotes)
    if not items:
        return EMPTY
    main = [code for code, _ in items if code in MAIN]
    main += [code for code, _ in items if code not in main][: 6 - len(main)]  # six cases au moins sur téléphone
    cells = []
    for code, q in items:
        cells.append(
            f'<a class="tm-cell{" is-main" if code in main else ""}" href="{theme.fiche_url(q.symbol)}" '
            f'target="_self" title="{esc(q.name)}">'
            f'<div class="tm-cell-top"><b class="tm-cell-code">{esc(code)}</b><span class="tm-cell-name">{esc(q.name)}</span></div>'
            f'<div class="tm-cell-mid"><span class="tm-cell-price">{last_price(q)}</span>'
            f'<span class="tm-cell-chg">{delta(q.change, q.unit)}</span></div>'
            f'{sparkline_img(sparkline_svg(q.history.tail(SPARK_DAYS).tolist(), q.previous, uid=q.symbol), month_alt(q))}</a>'
        )
    return f'<div class="tm-mon">{"".join(cells)}</div>'


# --- Secteurs et mouvements -----------------------------------------------------------------------------------------


def sector_changes(quotes) -> list[tuple[str, float, int]]:
    """La variation moyenne du jour de chaque secteur : [(secteur, moyenne en %, nombre de valeurs)], de la plus forte
    hausse à la plus forte baisse. Les valeurs sans secteur ou sans variation sont ignorées."""
    by_sector: dict[str, list[float]] = defaultdict(list)
    for q in quotes:
        if q.group and usable(q):
            by_sector[q.group].append(q.change)
    rows = [(name, sum(values) / len(values), len(values)) for name, values in by_sector.items()]
    return sorted(rows, key=lambda row: (-row[1], row[0]))


def sectors_html(quotes) -> str:
    """Les secteurs américains : une barre par secteur, vers la droite (vert) ou vers la gauche (rouge) de zéro, triée,
    la variation à droite (le signe et la flèche la disent aussi sans la couleur)."""
    rows = sector_changes(quotes)
    if not rows:
        return EMPTY
    scale = max(max(abs(change) for _, change, _ in rows), 0.3)
    items = []
    for name, change, count in rows:
        kind = "up" if change > 0.005 else "down" if change < -0.005 else "flat"
        width = min(abs(change) / scale, 1) * 50
        bar = f'<i class="tm-{kind}" style="width:{width:.1f}%"></i>' if kind != "flat" else ""
        items.append(
            f'<li><span class="tm-sec-name">{esc(name)} <small>{count}</small></span>'
            f'<span class="tm-sec-bar" aria-hidden="true">{bar}</span>'
            f'<span class="tm-sec-val">{delta(change)}</span></li>'
        )
    return f'<ul class="tm-sec" aria-label="Variation moyenne du jour par secteur américain">{"".join(items)}</ul>'


def every_stock(world, usa, canada, cac40, africa_stocks) -> list:
    """Toutes les actions chargées, une fois chacune (les mêmes valeurs figurent dans plusieurs listes), avec une
    variation en %."""
    found: dict[str, object] = {}
    for quotes in (world, usa, canada, cac40, africa_stocks):
        for quote in quotes:
            if usable(quote):
                found.setdefault(quote.symbol, quote)
    return list(found.values())


def movers(stocks, count: int = 6) -> tuple[list, list]:
    """Les `count` plus fortes hausses et les `count` plus fortes baisses du jour : deux listes de (variation, cours), la
    plus forte d'abord. Une valeur stable n'est ni l'une ni l'autre."""
    ranked = sorted(((q.change, q) for q in stocks if usable(q)), key=lambda item: (-item[0], item[1].symbol))
    return [c for c in ranked if c[0] > 0][:count], [c for c in ranked[::-1] if c[0] < 0][:count]


def movers_html(stocks, count: int = 6) -> str:
    """Les mouvements : les plus fortes hausses et les plus fortes baisses (nom, place de cotation, variation), chacune
    avec un lien vers sa fiche."""
    gains, losses = movers(stocks, count)
    if not gains and not losses:
        return EMPTY
    rows = []
    for title, moves in (("Plus fortes hausses", gains), ("Plus fortes baisses", losses)):
        if moves:
            rows.append(f'<tr class="tm-group"><th colspan="3">{title}</th></tr>')
            rows += [
                f'<tr><td class="tm-name"><a href="{theme.fiche_url(q.symbol)}" target="_self" title="{esc(q.name)}">'
                f'{esc(q.name)}</a></td><td class="tm-place-name">{esc(exchange(q.symbol))}</td>'
                f'<td class="tm-n">{delta(change)}</td></tr>'
                for change, q in moves
            ]
    return (
        '<table class="tm-table tm-mov"><caption class="tm-sr">Les plus fortes hausses et baisses du jour parmi les '
        f'actions suivies</caption><tbody>{"".join(rows)}</tbody></table>'
    )


# --- Le grand graphique ---------------------------------------------------------------------------------------------

CHART_PERIODS = (("1M", 31), ("6M", 183), ("1A", 365), ("5A", None))  # (libellé, jours ; None : tout l'historique)
CHART_HISTORY = "5y"  # un seul historique pour les quatre périodes (et pour la moyenne mobile) : un appel, gardé 15 minutes
MA_DAYS = 50
CHART_FONT = "Inter, system-ui, sans-serif"


def chart_frame(history, period: str, quote=None) -> pd.DataFrame | None:
    """Les clôtures d'un historique sur une période, avec leur moyenne mobile sur 50 séances : un tableau
    (date, close, ma), ou None s'il n'y a pas deux clôtures. La moyenne est calculée sur tout l'historique, puis
    coupée : elle existe dès le début d'une période courte."""
    if history is None:
        return None
    closes = history["Close"] if isinstance(history, pd.DataFrame) and "Close" in history else history
    if isinstance(closes, pd.DataFrame):
        return None
    closes = pd.to_numeric(closes, errors="coerce").dropna()
    if len(closes) < 2:
        return None
    index = pd.DatetimeIndex(closes.index)
    closes.index = index.tz_localize(None) if index.tz is not None else index
    closes = up_to_quote(closes, quote)  # la courbe finit au cours affiché
    frame = pd.DataFrame({"date": closes.index, "close": closes.to_numpy(),
                          "ma": closes.rolling(MA_DAYS, min_periods=MA_DAYS).mean().to_numpy()})
    days = dict(CHART_PERIODS).get(period)
    if days:
        cut = frame["date"].iloc[-1] - timedelta(days=days)
        frame = frame[frame["date"] >= cut] if (frame["date"] >= cut).sum() >= 2 else frame.tail(2)
    return frame.reset_index(drop=True)


def price_chart(frame: pd.DataFrame, name: str = "") -> alt.LayerChart:
    """Le grand graphique du terminal : la ligne du cours et son aire, la moyenne mobile à 50 séances, une grille discrète,
    l'axe des prix à droite et le dernier cours étiqueté en bleu. Clair ou sombre, comme la page ; une info-bulle au survol."""
    dark = theme.chart_mode() == "dark"
    ink, muted, grid = theme.SERIES_COLORS[0], "#a3b0cf" if dark else "#55617d", "#1e2947" if dark else "#dde4f1"
    last = float(frame["close"].iloc[-1])
    decimals = 4 if last < 10 else 2 if last < 10_000 else 0
    fmt = f",.{decimals}f"
    axis_fmt = f",.{0 if last >= 1000 else decimals}f"  # l'axe est court : les milliers sans décimales
    values = pd.concat([frame["close"], frame["ma"].dropna()])
    low, high = float(values.min()), float(values.max())
    pad = (high - low) * 0.06 or abs(high) * 0.01 or 1.0
    domain = [low - pad, high + pad]
    span_days = (frame["date"].iloc[-1] - frame["date"].iloc[0]).days
    date_format = "%d %b" if span_days <= 190 else "%b %Y"
    first_day, last_day = frame["date"].iloc[0], frame["date"].iloc[-1]
    room = (last_day - first_day) * 0.11  # de la place à droite du dernier point pour son étiquette
    x = alt.X("date:T", title=None, scale=alt.Scale(domain=[first_day.isoformat(), (last_day + room).isoformat()], nice=False),
              axis=alt.Axis(grid=False, format=date_format, tickCount=6, labelOverlap="greedy", labelSeparation=12, labelColor=muted,
                                                 labelFlush=False, domainColor=grid, ticks=False, domain=True))
    y = alt.Y("close:Q", title=None, scale=alt.Scale(domain=domain, nice=False, zero=False),
              axis=alt.Axis(orient="right", format=axis_fmt, grid=True, gridColor=grid,
                            labelColor=muted, domain=False, ticks=False, tickCount=6, labelPadding=6))
    base = alt.Chart(frame)
    area = base.mark_area(color=theme.area_fill(ink), clip=True, line=False).encode(x=x, y=y, y2=alt.Y2Datum(datum=domain[0]))
    line = base.mark_line(color=ink, strokeWidth=2, strokeJoin="round", clip=True).encode(x=x, y=y)
    layers = [area, line]
    if frame["ma"].notna().any():
        layers.append(base.mark_line(color=muted, strokeWidth=1.2, strokeDash=[5, 4], clip=True).encode(
            x=x, y=alt.Y("ma:Q", scale=alt.Scale(domain=domain, nice=False, zero=False))))
    tail = frame.tail(1).assign(start=first_day)
    layers.append(alt.Chart(tail).mark_rule(color=ink, strokeDash=[3, 3], strokeWidth=1).encode(
        x="start:T", x2="date:T", y="close:Q"))
    layers.append(alt.Chart(tail).mark_point(color=ink, filled=True, size=46, opacity=1).encode(x="date:T", y="close:Q"))
    layers.append(alt.Chart(tail).mark_text(
        color=ink, align="left", baseline="middle", dx=9, fontSize=12, fontWeight="bold",
        font=CHART_FONT).encode(x="date:T", y="close:Q", text=alt.Text("close:Q", format=fmt)))
    hover = alt.selection_point(fields=["date"], nearest=True, on="pointerover", empty=False, clear="pointerout")
    tips = [alt.Tooltip("date:T", title="Date", format="%d/%m/%Y"), alt.Tooltip("close:Q", title=name or "Cours", format=fmt)]
    if frame["ma"].notna().any():
        tips.append(alt.Tooltip("ma:Q", title="Moyenne 50 j", format=fmt))
    layers.append(base.mark_rule(color=muted, strokeWidth=1).encode(
        x="date:T", opacity=alt.condition(hover, alt.value(0.9), alt.value(0)), tooltip=tips).add_params(hover))
    return (
        alt.layer(*layers).properties(height=430, background="transparent", padding={"left": 18, "right": 16, "top": 10, "bottom": 2})
        .configure(locale=theme.ALTAIR_LOCALE, font=CHART_FONT)
        .configure_view(stroke=None)
    )


def graph_stats_html(name: str, quote, frame: pd.DataFrame | None, period: str) -> str:
    """Le bandeau au-dessus du graphique : le nom, le dernier cours , la variation de la séance et celle de la
    période, la légende de la moyenne mobile."""
    if frame is None:
        return ""
    last = float(frame["close"].iloc[-1])
    first = float(frame["close"].iloc[0])
    over = delta((last / first - 1) * 100 if first else None) if quote is None or quote.unit == "%" else delta(None)
    session = delta(quote.change, quote.unit) if quote is not None else delta(None)
    key = '<span class="tm-key"><i></i>Moyenne 50 j</span>' if frame["ma"].notna().any() else ""
    price = last_price(quote) if quote is not None else theme.price(last)
    return (
        f'<div class="tm-gstat"><b>{esc(name)}</b><span class="tm-last">{price}</span>'
        f'<span>séance {session}</span><span>{esc(period)} {over}</span>{key}</div>'
    )


# --- Barre de commande ----------------------------------------------------------------------------------------------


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
