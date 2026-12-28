"""L'identité visuelle de FinVeille : une plateforme d'information financière, sobre et lisible.

Principes :
- deux palettes complètes, claire (blanc et gris bleuté) et sombre (bleu nuit), définies en CSS avec
  `light-dark(couleur claire, couleur sombre)` : Streamlit indique le thème actif au navigateur
  (propriété CSS `color-scheme`, recopiée sur la page entière pour les dialogues : voir `THEME_SYNC_JS`), donc les
  couleurs suivent le thème choisi, sans relancer le script ;
- une seule couleur de marque, le bleu FinVeille, pour les actions et les liens ;
- la couleur des données est réservée aux rubriques, à la hausse (▲ vert) et à la baisse (▼ rouge),
  toujours accompagnée d'un signe ou d'un nom : l'information ne repose jamais sur la couleur seule ;
- interface et titres en IBM Plex Sans, titres d'articles en Newsreader (police de presse),
  chiffres alignés en IBM Plex Mono.
"""

from __future__ import annotations

import base64
import html
import re
from collections.abc import Mapping
import time as clock_module
from datetime import date, datetime, time, timezone
from pathlib import Path
from urllib.parse import quote as url_quote, urlparse
from zoneinfo import ZoneInfo

import streamlit as st

# Couleurs des catégories : palette validée pour le daltonisme sur les deux fonds
# (toujours accompagnées du nom de la catégorie, jamais seules).
CATEGORY_COLORS = {"marches": "#3987e5", "crypto": "#d95926", "entreprises": "#199e70", "macro": "#c98500"}
# Couleurs utilisées dans les images et les graphiques (mini-courbes, cartes de chaleur, Altair) : on ne peut
# pas y utiliser light-dark(), donc ces teintes moyennes sont lisibles sur les deux fonds.
UP = "#1e9e4f"  # hausse : toujours avec ▲ et le signe +
DOWN = "#e5484d"  # baisse : toujours avec ▼ et le signe −
NEUTRAL = "#8c96a5"  # gris neutre des graphiques (repères, courbes de comparaison)
BRAND = "#2451de"  # le bleu FinVeille (logo)
DISPLAY_TZ = ZoneInfo("Europe/Paris")  # fuseau d'affichage des heures

# Les grandes places boursières, d'est en ouest : (ville, fuseau, ouverture, clôture).
# Horaires de la séance principale, sans les jours fériés ni la pause déjeuner de Hong Kong.
EXCHANGES = [
    ("Tokyo", "Asia/Tokyo", time(9, 0), time(15, 30)),
    ("Hong Kong", "Asia/Hong_Kong", time(9, 30), time(16, 0)),
    ("Paris", "Europe/Paris", time(9, 0), time(17, 30)),
    ("Londres", "Europe/London", time(8, 0), time(16, 30)),
    ("Toronto", "America/Toronto", time(9, 30), time(16, 0)),
    ("New York", "America/New_York", time(9, 30), time(16, 0)),
]

_DAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
_MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
           "novembre", "décembre"]
_MONTHS_SHORT = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]

CSS = """
<style>
/* Newsreader et Schibsted Grotesk sont servies par le site (.streamlit/config.toml, static/fonts/), pas par Google. */

/* =============================================================================================
   1. Jetons de design, en trois couches (guide 26) :
      primitifs (valeurs brutes) → sémantiques (le rôle : fond, texte, hausse…) → composants (bouton, carte…).
      Un composant n'utilise jamais une couleur brute : changer de thème, c'est changer la couche sémantique.
      light-dark(clair, sombre) suit le thème choisi dans Streamlit.
   ============================================================================================= */
.stApp, [data-testid="stDialog"] {  /* les dialogues (« Rechercher ») sont hors de .stApp : mêmes jetons */
  /* --- Primitifs : couleurs ----------------------------------------------------------------- */
  --ink-0: #ffffff;   --ink-50: #f6f8fc;  --ink-100: #eef2f9; --ink-150: #e2e7f0; --ink-200: #c9d2e0;
  --ink-400: #8791a5; --ink-500: #566176; --ink-900: #0b1220;
  --night-950: #060912; --night-900: #0a0e18; --night-850: #0c111d; --night-800: #141c2c; --night-700: #1a2335;
  --night-600: #2a3550; --night-400: #5d6a83; --night-300: #96a2b9; --night-100: #e8edf6;
  --blue-900: #0d1f6b; --blue-700: #1536b4; --blue-600: #2451de; --blue-400: #6d93ff; --blue-200: #a9c1ff;
  --blue-150: #c9d4f5; --blue-100: #dfe7ff; --blue-50: #ecf1ff; --blue-950: #141f3d; --mint-300: #6ee7a8;
  --violet-600: #5b3fd9; --violet-500: #7c3aed; --violet-300: #a78bfa;
  --green-700: #047a3c; --green-400: #34d17f; --green-50: #e3f5ea; --green-950: #0f2a1d;
  --red-700: #c8263a; --red-400: #ff6375; --red-50: #fdeaec; --red-950: #2e1419;
  --amber-700: #9a5b00; --amber-400: #f5b54e; --amber-50: #fff4e0; --amber-950: #2a2111;
  /* --- Primitifs : espacements (base 4 px), rayons, durées ------------------------------------ */
  --space-1: .25rem; --space-2: .5rem; --space-3: .75rem; --space-4: 1rem; --space-5: 1.25rem; --space-6: 1.5rem;
  --space-8: 2rem; --space-10: 2.5rem;
  --radius-sm: 6px; --radius-md: 10px; --radius-lg: 14px; --radius-xl: 20px; --radius-full: 999px;
  --duration-fast: .15s; --duration-base: .2s; --duration-slow: .45s;

  /* --- Sémantiques : le rôle de chaque couleur, en clair et en sombre --------------------------- */
  --fv-bg: light-dark(#f4f6fb, var(--night-950));
  --fv-surface: light-dark(var(--ink-0), var(--night-850));
  --fv-sunken: light-dark(var(--ink-50), var(--night-900));
  --fv-hover: light-dark(var(--ink-100), var(--night-800));
  --fv-line: light-dark(var(--ink-150), var(--night-700));
  --fv-line-strong: light-dark(var(--ink-200), var(--night-600));
  --fv-text: light-dark(var(--ink-900), var(--night-100));
  --fv-muted: light-dark(var(--ink-500), var(--night-300));
  --fv-faint: light-dark(var(--ink-400), var(--night-400));  /* décor seulement (points, filets) : 3,2 à 3,5:1, trop pâle pour du texte */
  --fv-brand: light-dark(var(--blue-600), var(--blue-400));
  --fv-brand-2: light-dark(var(--violet-500), var(--violet-300));  /* le second ton des dégradés */
  --fv-brand-soft: light-dark(var(--blue-50), var(--blue-950));
  --fv-up: light-dark(var(--green-700), var(--green-400));
  --fv-down: light-dark(var(--red-700), var(--red-400));
  --fv-up-soft: light-dark(var(--green-50), var(--green-950));
  --fv-down-soft: light-dark(var(--red-50), var(--red-950));
  --fv-down-on-soft: light-dark(var(--red-700), #ff8a96);  /* la baisse écrite sur une pastille rouge : 5:1 au moins */
  --fv-warn: light-dark(var(--amber-700), var(--amber-400));
  --fv-warn-soft: light-dark(var(--amber-50), var(--amber-950));
  --fv-shadow: light-dark(rgba(15, 23, 42, .07), rgba(0, 0, 0, .5));
  --fv-hi: light-dark(rgba(255, 255, 255, 0), rgba(255, 255, 255, .05));  /* reflet du bord supérieur, en sombre */
  --fv-glow: light-dark(rgba(36, 81, 222, .10), rgba(109, 147, 255, .14));
  --fv-glow-2: light-dark(rgba(124, 58, 237, .07), rgba(167, 139, 250, .10));
  --fv-shadow-deep: light-dark(rgba(15, 23, 42, .22), rgba(0, 0, 0, .8));  /* ombre portée des éléments qui flottent */
  --fv-elev: inset 0 1px 0 var(--fv-hi), 0 1px 2px var(--fv-shadow), 0 14px 32px -20px var(--fv-shadow);
  --fv-elev-hover: inset 0 1px 0 var(--fv-hi), 0 2px 4px var(--fv-shadow), 0 22px 44px -22px var(--fv-shadow);
  --fv-radius: var(--radius-lg);
  --fv-sans: "IBM Plex Sans", system-ui, -apple-system, "Segoe UI", sans-serif;
  --fv-serif: "Newsreader", Georgia, "Times New Roman", serif;
  --fv-mono: "IBM Plex Mono", ui-monospace, Menlo, monospace;

  /* --- Composants ------------------------------------------------------------------------------ */
  --btn-primary-bg: linear-gradient(135deg, var(--blue-600), var(--violet-600));  /* texte blanc : contraste > 6 */
  --btn-primary-glow: 0 8px 20px -8px rgba(36, 81, 222, .55);
  --card-bg: var(--fv-surface); --card-border: var(--fv-line); --card-radius: var(--radius-lg);
  --card-shadow: var(--fv-elev); --card-shadow-hover: var(--fv-elev-hover);
  --chip-radius: var(--radius-full);
  --control-bg: var(--fv-surface); --control-border: var(--fv-line-strong); --control-radius: var(--radius-md);
  --ring: 0 0 0 3px color-mix(in srgb, var(--fv-brand) 26%, transparent);
  --accent-bar: linear-gradient(180deg, var(--fv-brand), var(--fv-brand-2));
  --fv-glare: light-dark(rgba(36, 81, 222, .07), rgba(255, 255, 255, .07));  /* le reflet qui suit la souris */
}
.stApp {
  /* Le fond : deux halos très doux (bleu, violet) en haut de page, qui donnent de la profondeur */
  background: radial-gradient(1100px 520px at 8% -8%, var(--fv-glow), transparent 60%),
    radial-gradient(900px 480px at 100% -4%, var(--fv-glow-2), transparent 62%), var(--fv-bg);
  background-attachment: fixed;
}
[data-testid="stMainBlockContainer"] { max-width: 1240px; padding-top: 4.4rem; padding-bottom: 4rem; }
/* Le plein écran de Streamlit (graphiques, tableaux) : son cadre est fixé à l'écran, mais un ancêtre qui porte un effet
   (verre dépoli, transformation, filtre, animation) devient son repère : le graphique sortait décalé, coupé, sous le
   reste de la page. Pendant le plein écran (le bouton devient « Close fullscreen », suivi de la description de
   l'élément s'il en a une), ses ancêtres perdent ces effets. */
:has([data-testid="stElementToolbar"] button[aria-label^="Close fullscreen"]):not([data-testid="stFullScreenFrame"]) {
  backdrop-filter: none !important; -webkit-backdrop-filter: none !important; filter: none !important;
  transform: none !important; translate: none !important; scale: none !important; rotate: none !important;
  animation: none !important; contain: none !important; will-change: auto !important; z-index: auto !important;
}

/* Streamlit décale les listes de st.html (padding-left: 2rem) : on annule pour nos listes « fv-… » */
.stApp ul[class^="fv-"], .stApp ol[class^="fv-"], .stApp dl[class^="fv-"] { padding-left: 0; margin-left: 0; }
ul[class^="fv-"] > li, ol[class^="fv-"] > li { margin-left: 0; padding-left: 0; }

/* =============================================================================================
   2. Barre d'application : logo, menu, compte
   ============================================================================================= */
/* Streamlit Community Cloud ajoute ses propres boutons dans la barre du haut (« Fork », lien vers le dépôt GitHub) :
   on les cache, la barre reste celle du site. Le menu ⋮ (choix du thème) reste visible. */
[data-testid="stToolbarActions"] { display: none !important; }
header[data-testid="stHeader"] { background: color-mix(in srgb, var(--fv-surface) 78%, transparent);
  backdrop-filter: saturate(160%) blur(14px); -webkit-backdrop-filter: saturate(160%) blur(14px);
  border-bottom: 1px solid var(--fv-line); }
/* Le nom à côté du symbole : « Fin » à l'encre, « Veille » en bleu (deux pseudo-éléments rangés après l'image) */
[data-testid="stLogoLink"], div:has(> img.stLogo) { display: inline-flex; align-items: center;
  color: var(--fv-text) !important; text-decoration: none !important; }
[data-testid="stLogoLink"]::before, div:has(> img.stLogo)::before { content: "Fin"; order: 1; margin-left: .6rem;
  font: 700 1.16rem/1 var(--fv-sans); letter-spacing: -.02em; color: var(--fv-text); }
[data-testid="stLogoLink"]::after, div:has(> img.stLogo)::after { content: "Veille"; order: 2;
  font: 700 1.16rem/1 var(--fv-sans); letter-spacing: -.02em; color: var(--fv-brand); white-space: nowrap;
  background: linear-gradient(90deg, var(--fv-brand), var(--fv-brand-2)); -webkit-background-clip: text;
  background-clip: text; -webkit-text-fill-color: transparent; }
img.stLogo { height: 28px !important; width: 28px !important; max-width: none; }
[data-testid="stTopNavSection"], [data-testid="stTopNavLink"] { border-radius: 999px; transition: background .15s; }
[data-testid="stTopNavSection"]:hover, [data-testid="stTopNavLink"]:hover { background: var(--fv-hover); }
[data-testid="stTopNavSection"] p, [data-testid="stTopNavLink"] p { font-weight: 500; font-size: .92rem; }

/* Le bloc « compte » est placé dans la barre du haut, à gauche du menu ⋮ */
.st-key-fvaccount { position: fixed; top: .62rem; right: 3.3rem; z-index: 999991; width: auto !important; }
.st-key-fvaccount a { padding: .3rem .7rem; border: 1px solid var(--fv-line-strong); border-radius: 999px;
  background: var(--fv-surface); }
.st-key-fvaccount a:hover { border-color: var(--fv-brand); }
.st-key-fvaccount a p { font-size: .85rem; font-weight: 500; max-width: 14rem; overflow: hidden; text-overflow: ellipsis; }
.st-key-fvaccount button { min-height: 2.2rem; padding: .2rem .9rem; }
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > :has(.st-key-fvaccount) { animation: none; }
@media (max-width: 640px) {  /* téléphone : une icône (le texte reste lu par les lecteurs d'écran), loin du menu ⋮ */
  .st-key-fvaccount { right: 3.9rem; }
  .st-key-fvaccount a, .st-key-fvaccount .st-key-fvsearch_open button { width: 44px; height: 44px; min-height: 0;
    padding: 0; justify-content: center; border-radius: 50%; }  /* deux ronds de même taille (search.py : la loupe) */
  .st-key-fvaccount a p { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  [data-testid="stStatusWidget"] button { display: none; }  /* « Stop » : inutile au visiteur, il chevauchait le compte */
}

/* Le cookie de session est posé par un composant invisible (ui.sync_cookie) : il ne doit prendre aucune place */
.st-key-fvcookie { display: none !important; }
/* Le bouton « Continuer avec Google » porte le logo officiel de Google (autorisé pour les boutons de connexion) */
[class*="_google"] button p::before { content: ""; display: inline-block; width: 18px; height: 18px;
  margin-right: .55rem; vertical-align: -3px; background: url("data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCA0OCA0OCI+PHBhdGggZmlsbD0iI0ZGQzEwNyIgZD0iTTQzLjYgMjAuNUg0MlYyMEgyNHY4aDExLjNDMzMuNyAzMi43IDI5LjIgMzYgMjQgMzZjLTYuNiAwLTEyLTUuNC0xMi0xMnM1LjQtMTIgMTItMTJjMy4xIDAgNS44IDEuMiA3LjkgMy4xbDUuNy01LjdDMzQgNi4xIDI5LjMgNCAyNCA0IDEyLjkgNCA0IDEyLjkgNCAyNHM4LjkgMjAgMjAgMjAgMjAtOC45IDIwLTIwYzAtMS4zLS4xLTIuNC0uNC0zLjV6Ii8+PHBhdGggZmlsbD0iI0ZGM0QwMCIgZD0ibTYuMyAxNC43IDYuNiA0LjhDMTQuNyAxNS4xIDE5IDEyIDI0IDEyYzMuMSAwIDUuOCAxLjIgNy45IDMuMWw1LjctNS43QzM0IDYuMSAyOS4zIDQgMjQgNCAxNi4zIDQgOS43IDguMyA2LjMgMTQuN3oiLz48cGF0aCBmaWxsPSIjNENBRjUwIiBkPSJNMjQgNDRjNS4yIDAgOS45LTIgMTMuNC01LjJsLTYuMi01LjJDMjkuMiAzNS4xIDI2LjcgMzYgMjQgMzZjLTUuMiAwLTkuNi0zLjMtMTEuMy04bC02LjUgNUM5LjUgMzkuNiAxNi4yIDQ0IDI0IDQ0eiIvPjxwYXRoIGZpbGw9IiMxOTc2RDIiIGQ9Ik00My42IDIwLjVINDJWMjBIMjR2OGgxMS4zYy0uOCAyLjItMi4yIDQuMi00LjEgNS42bDYuMiA1LjJDMzcgMzkuMiA0NCAzNCA0NCAyNGMwLTEuMy0uMS0yLjQtLjQtMy41eiIvPjwvc3ZnPg==") center / contain no-repeat; }

/* Écran de connexion et assistant de configuration */
/* L'assistant IA (views/assistant.py) */
.stApp ul.fv-promises { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 1.6rem; margin: 1rem 0 .6rem !important; padding: 0 !important; list-style: none; }
.stApp .fv-promises li { display: grid; grid-template-columns: 22px minmax(0, 1fr); gap: .7rem; margin: 0 !important; padding: 0 !important;
  font-size: .9rem; line-height: 1.5; color: var(--fv-muted); }
.fv-promises img { width: 22px; height: 22px; }
@media (max-width: 760px) { .stApp ul.fv-promises { grid-template-columns: 1fr; gap: .8rem; } }
.fv-ai-status { display: inline-flex; align-items: center; gap: .45rem; font-size: .82rem; font-weight: 600; color: var(--fv-text); }
.fv-ai-status::before { content: ""; width: .5rem; height: .5rem; border-radius: 50%; background: var(--fv-faint); }
.fv-ai-status.is-on::before { background: var(--fv-up); }

/* L'illustration de la page de connexion (theme.showcase_html) */
.fv-showcase { display: grid; grid-template-columns: minmax(0, 1fr) 13rem; gap: 0 1.5rem; align-items: center; margin-top: 1rem;
  padding: 1.8rem 2rem 1.6rem; border-radius: 20px; color: #fff; background: linear-gradient(160deg, #14264f, #0b1735); }
.fv-show-title { margin: 0 !important; padding: 0 !important; color: #fff !important; font: 650 1.9rem/1.12 "Inter", var(--fv-sans) !important;
  letter-spacing: -.035em; text-wrap: balance; }
.fv-show-pic { width: 100%; height: auto; }
.stApp ul.fv-show-list { grid-column: 1 / -1; margin: 1.2rem 0 0 !important; padding: 0 !important; list-style: none; }
.stApp .fv-show-list li { display: grid; grid-template-columns: 24px minmax(0, 1fr); gap: 1rem; align-items: center; margin: 0 !important;
  padding: .85rem 0 !important; border-top: 1px solid rgba(255, 255, 255, .14); font-size: .88rem; line-height: 1.45; color: #c3cde6; }
.fv-show-list b { display: block; color: #fff; font-size: .96rem; font-weight: 600; }
.fv-show-list img { width: 24px; height: 24px; }
.fv-show-foot { grid-column: 1 / -1; margin: .4rem 0 0; padding-top: 1rem; border-top: 1px solid rgba(255, 255, 255, .14); font-size: .86rem; color: #c3cde6; }
@media (max-width: 640px) { .fv-showcase { display: none; } }

.fv-or { display: flex; align-items: center; gap: .8rem; margin: .6rem 0 .2rem; font-size: .76rem; color: var(--fv-muted); }
.fv-or::before, .fv-or::after { content: ""; flex: 1; border-top: 1px solid var(--fv-line); }
.fv-avatar { display: grid; place-items: center; width: 48px; height: 48px; border-radius: 50%; flex: none;
  background: var(--fv-brand); color: var(--ink-0); font-weight: 700; font-size: 1.05rem; }
.fv-service { display: inline-block; margin: .45rem 0 .15rem; padding: .12rem .55rem; border-radius: 999px;
  font-size: .75rem; font-weight: 600; background: var(--fv-hover); color: var(--fv-muted); }
.fv-service.is-on { background: var(--fv-up-soft); color: var(--fv-up); }
.fv-service.is-on::before { content: "● "; }

/* =============================================================================================
   3. Composants Streamlit (boutons, champs, menus, onglets)
   ============================================================================================= */
.stApp button, .stApp input, .stApp textarea { font-family: var(--fv-sans); }

/* --- Boutons. États communs : survol, appui (léger enfoncement, sans décaler la mise en page), focus clavier --- */
[data-testid="stBaseButton-secondary"], [data-testid="stBaseButton-secondaryFormSubmit"],
[data-testid="stPopoverButton"], [data-testid="stBaseLinkButton-secondary"] {
  background: var(--control-bg); border-color: var(--control-border); border-radius: var(--control-radius);
  font-weight: 500; box-shadow: inset 0 1px 0 var(--fv-hi), 0 1px 2px var(--fv-shadow);
  transition: border-color var(--duration-fast), background var(--duration-fast), color var(--duration-fast),
    transform var(--duration-fast); }
[data-testid="stBaseButton-secondary"]:hover, [data-testid="stBaseButton-secondaryFormSubmit"]:hover,
[data-testid="stPopoverButton"]:hover, [data-testid="stBaseLinkButton-secondary"]:hover {
  border-color: var(--fv-brand); color: var(--fv-brand); background: color-mix(in srgb, var(--fv-brand-soft) 60%, var(--control-bg)); }
/* Bouton principal : dégradé bleu → violet (texte blanc lisible sur les deux teintes : contraste > 6) */
[data-testid^="stBaseButton-primary"], [data-testid="stBaseLinkButton-primary"] { color: var(--ink-0) !important;
  border: 0 !important; border-radius: var(--control-radius); font-weight: 600;
  background: var(--btn-primary-bg) !important;
  box-shadow: 0 1px 2px var(--fv-shadow), var(--btn-primary-glow);
  transition: filter var(--duration-fast), transform var(--duration-fast); }
[data-testid^="stBaseButton-primary"]:hover, [data-testid="stBaseLinkButton-primary"]:hover { filter: brightness(1.08); }
[data-testid^="stBaseButton-primary"] p, [data-testid="stBaseLinkButton-primary"] p { color: var(--ink-0) !important; }
.stApp button:active:not(:disabled), .stApp a[data-testid^="stBaseLinkButton"]:active { transform: scale(.98); }
[data-testid="stBaseButton-tertiary"], [data-testid="stBaseLinkButton-tertiary"] { color: var(--fv-muted); }
[data-testid="stBaseButton-tertiary"]:hover, [data-testid="stBaseLinkButton-tertiary"]:hover { color: var(--fv-brand); }
.stApp button:disabled { opacity: .5; cursor: not-allowed; }
.stApp a:focus-visible, .stApp button:focus-visible, .stApp [role="radio"]:focus-visible, .stApp summary:focus-visible {
  outline: 2px solid var(--fv-brand); outline-offset: 2px; }

/* --- Champs de saisie et listes : une même surface, une bordure, un halo de marque au focus --- */
[data-testid="stTextInputRootElement"], [data-testid="stNumberInputContainer"], .react-aria-ComboBox > div,
[data-testid="stDateInputField"], [data-testid="stTextAreaRootElement"] {
  background: var(--control-bg) !important; border-color: var(--control-border) !important;
  border-radius: var(--control-radius) !important; transition: border-color var(--duration-fast), box-shadow var(--duration-fast); }
[data-testid="stTextInputRootElement"]:focus-within, [data-testid="stNumberInputContainer"]:focus-within,
.stApp .react-aria-ComboBox > div:focus-within, [data-testid="stTextAreaRootElement"]:focus-within {
  border-color: var(--fv-brand) !important; box-shadow: var(--ring); }
[data-testid="stNumberInputContainer"] input { background: transparent !important; }
[data-testid="stChatInput"] > div { background: var(--control-bg); border: 1px solid var(--control-border);
  border-radius: var(--radius-lg); box-shadow: 0 18px 40px -24px var(--fv-shadow-deep); }
[data-testid="stChatInput"] > div:focus-within { border-color: var(--fv-brand); box-shadow: var(--ring); }
[data-testid="stWidgetLabel"] p { font-weight: 500; color: var(--fv-text); }

/* --- Sélecteur segmenté (Monde / CAC 40 / Devises…) : un rail en creux, le choix actif en relief --- */
.stApp [role="radiogroup"]:has(> [data-variant="segmented_control"]) { display: inline-flex; flex-wrap: wrap; gap: 3px;
  padding: 3px; border: 1px solid var(--fv-line); border-radius: calc(var(--control-radius) + 3px); background: var(--fv-sunken); }
.stApp [data-variant="segmented_control"] { margin: 0 !important; border: 0 !important; border-radius: var(--control-radius) !important;
  background: transparent !important; color: var(--fv-muted) !important; box-shadow: none !important;
  transition: background var(--duration-fast), color var(--duration-fast); }
.stApp [data-variant="segmented_control"]:hover { color: var(--fv-text) !important; }
.stApp [data-variant="segmented_control"][aria-checked="true"] { background: var(--fv-surface) !important;
  color: var(--fv-text) !important; box-shadow: 0 1px 3px var(--fv-shadow), inset 0 1px 0 var(--fv-hi), 0 0 0 1px var(--fv-line) !important; }
.stApp [data-variant="segmented_control"][aria-checked="true"] p { font-weight: 600; }

/* --- Pastilles (rubriques, filtres) : le choix actif se teinte de la couleur de marque --- */
.stApp [data-variant="pills"] { border-radius: var(--chip-radius) !important; background: var(--control-bg) !important;
  border-color: var(--fv-line-strong) !important; color: var(--fv-text) !important;
  transition: border-color var(--duration-fast), background var(--duration-fast); }
.stApp [data-variant="pills"]:hover { border-color: var(--fv-brand) !important; }
.stApp [data-variant="pills"][aria-pressed="true"] { background: var(--fv-brand-soft) !important;
  border-color: var(--fv-brand) !important; color: var(--fv-brand) !important; }
.stApp [data-variant="pills"][aria-pressed="true"] p { font-weight: 600; }

/* --- Panneaux : menus déroulants, sections repliables, formulaires, alertes, bulles --- */
[data-testid="stPopoverBody"] { border-radius: var(--radius-lg); border-color: var(--fv-line);
  background: var(--fv-surface); box-shadow: 0 24px 48px -20px var(--fv-shadow-deep); }
[data-testid="stExpander"] details { background: var(--fv-surface); border-color: var(--fv-line); border-radius: var(--fv-radius);
  box-shadow: var(--fv-elev); }
[data-testid="stExpander"] summary p { font-weight: 600; }
[data-testid="stExpander"] summary:hover { color: var(--fv-brand); }
[data-testid="stForm"] { background: var(--fv-surface); border-color: var(--fv-line); border-radius: var(--fv-radius);
  box-shadow: var(--fv-elev); }
[data-testid="stAlertContainer"] { border-radius: var(--fv-radius); border: 1px solid color-mix(in srgb, currentColor 22%, transparent); }
[data-testid="stToast"] { background: var(--fv-surface); border: 1px solid var(--fv-line); border-radius: var(--radius-lg);
  box-shadow: 0 24px 48px -20px var(--fv-shadow-deep); }
[data-testid="stSidebar"] { border-right: 1px solid var(--fv-line); }
[data-testid="stDataFrame"] { border-radius: var(--fv-radius); }
/* Streamlit pâlit les légendes (opacité 60 %) : 2,5:1 seulement. La couleur secondaire suffit (5,7 à 7,3:1). */
[data-testid="stCaptionContainer"] { color: var(--fv-muted); opacity: 1; }
/* La valeur au-dessus d'un curseur : le bleu de Streamlit n'atteint que 4,2:1 sur le fond sombre ; celui de la
   marque, 6,5:1 */
[data-testid="stSliderThumbValue"] p { color: var(--fv-brand) !important; font-weight: 600; }
/* Le code dans le texte (noms de fichiers, réglages) : lisible dans les deux thèmes */
.stApp :not(pre) > code { padding: .1em .4em; border: 1px solid var(--fv-line); border-radius: var(--radius-sm);
  background: var(--fv-hover) !important; color: var(--fv-text) !important; font: .86em var(--fv-mono); }
/* Les badges de Streamlit (actif / inactif) : texte à pleine couleur sur leur teinte */
.stApp .stMarkdownBadge { color: var(--fv-text) !important; font-weight: 600; }

/* =============================================================================================
   4. Structure des pages : en-tête, sections, cartes
   ============================================================================================= */
/* L'en-tête de page « héros », dans le style des visuels de la marque (docs/branding) : pas de boîte, un grand
   titre dont la fin passe en dégradé, le quadrillage de salle de marché qui s'efface, et sur les pages principales
   des tuiles de cours qui flottent en perspective. */
.fv-hero { position: relative; display: grid; grid-template-columns: minmax(0, 1fr); align-items: center;
  gap: 1.75rem 3rem; margin: 0 0 .5rem; padding: 1.4rem 0 1.8rem; isolation: isolate; }
.fv-hero.has-aside { grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); }
.fv-hero::before { content: ""; position: absolute; inset: 0; z-index: -1; pointer-events: none; opacity: .7;
  background-image: linear-gradient(var(--fv-line) 1px, transparent 1px), linear-gradient(90deg, var(--fv-line) 1px, transparent 1px);
  background-size: 32px 32px;
  -webkit-mask-image: radial-gradient(42% 80% at 70% 45%, #000, transparent 88%);
  mask-image: radial-gradient(42% 80% at 70% 45%, #000, transparent 88%); }
.fv-hero.has-aside::after { content: ""; position: absolute; z-index: -1; right: 0; top: 10%; width: 45%; height: 80%;
  pointer-events: none; background: radial-gradient(closest-side, var(--fv-glow), transparent); }
.fv-hero-title { margin: .95rem 0 0 !important; padding: 0 !important; max-width: 20ch; text-wrap: balance;
  font: 700 clamp(2.1rem, 4vw, 3.15rem)/1.05 var(--fv-sans) !important; letter-spacing: -.038em; color: var(--fv-text); }
.fv-hero.is-home .fv-hero-title { font-size: clamp(2.35rem, 4.8vw, 3.75rem) !important; }
.fv-hero-title em { display: inline-block; font-style: normal;  /* la fin du titre reste d'un seul tenant */
  background: linear-gradient(90deg, var(--fv-brand), var(--fv-brand-2));
  -webkit-background-clip: text; background-clip: text; color: transparent; }
.fv-hero-dek { margin: 1rem 0 0; max-width: 62ch; color: var(--fv-muted); font-size: 1.1rem; line-height: 1.6; }
.fv-hero .fv-sessions { margin-top: 1.35rem; }
.fv-hero-copy > * { animation: fv-rise var(--duration-slow) cubic-bezier(.2, .7, .2, 1) backwards; }
.fv-hero-copy > :nth-child(2) { animation-delay: 60ms; }
.fv-hero-copy > :nth-child(3) { animation-delay: 120ms; }
.fv-hero.is-live .fv-hero-copy > * { animation: none; }  /* le fil se redessine chaque minute : pas d'entrée animée */
@keyframes fv-rise { from { opacity: 0; transform: translateY(10px); } }

/* Les tuiles flottantes : une composition décalée, inclinée comme dans la bannière */
.fv-hero-aside { position: relative; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1rem;
  padding: .5rem 0 2rem; transform: perspective(1400px) rotateY(-11deg) rotateX(4deg); transform-origin: 70% 50%; }
.fv-float { --c: var(--fv-faint); position: relative; display: grid; grid-template-columns: auto minmax(0, 1fr);
  align-items: end; gap: .2rem .75rem; padding: 1rem 1.1rem .95rem;
  overflow: hidden; border: 1px solid var(--fv-line-strong); border-radius: var(--radius-lg);
  background: linear-gradient(180deg, color-mix(in srgb, var(--c) 13%, transparent), transparent 70%),
    color-mix(in srgb, var(--fv-surface) 90%, transparent);
  box-shadow: inset 0 1px 0 var(--fv-hi), 0 28px 56px -26px var(--fv-shadow-deep); backdrop-filter: blur(10px); }
.fv-float::before { content: ""; position: absolute; inset: 0 0 auto; height: 3px; background: var(--c, var(--fv-line-strong)); }
.fv-float.is-up { --c: var(--fv-up); }
.fv-float.is-down { --c: var(--fv-down); }
.fv-float:nth-child(2) { translate: 0 1.75rem; }
.fv-float:nth-child(3) { grid-column: 1 / span 1; translate: 32% -.25rem; }
.fv-float-name, .fv-float-value { grid-column: 1 / -1; }
.fv-float-name { font-size: .8rem; font-weight: 600; color: var(--fv-muted); }
.fv-float-value { font: 600 1.5rem/1.15 var(--fv-mono); letter-spacing: -.01em; color: var(--fv-text);
  font-variant-numeric: tabular-nums; }
.fv-float-delta { justify-self: start; margin-top: .25rem; padding: .1rem .5rem; border-radius: var(--radius-sm);
  background: color-mix(in srgb, var(--c) 14%, transparent); font: 600 .8rem/1.4 var(--fv-mono); }
.fv-float-delta span { color: inherit; }
.fv-float.is-up .fv-float-delta { color: var(--fv-up); }
.fv-float.is-down .fv-float-delta { color: var(--fv-down-on-soft); }
.fv-float > img { justify-self: end; width: 100%; max-width: 104px; height: 34px; }
@media (max-width: 900px) {
  .fv-hero.has-aside { grid-template-columns: minmax(0, 1fr); }
  .fv-hero-aside { grid-template-columns: repeat(3, minmax(0, 1fr)); gap: .6rem; padding: 0; transform: none; }
  .fv-float, .fv-float:nth-child(2), .fv-float:nth-child(3) { translate: none; grid-column: auto; padding: .75rem .8rem .7rem; }
  .fv-float > img { display: none; }
  .fv-float-value { font-size: 1.05rem; }
}
@media (max-width: 640px) {
  .fv-hero { padding: .5rem 0 1.1rem; }
  .fv-hero-dek { font-size: 1rem; }
  .fv-float-name { font-size: .72rem; }
  .fv-float-value { font-size: .95rem; }
  .fv-float-delta { font-size: .7rem; padding: .05rem .35rem; }
}
.fv-eyebrow { display: inline-flex; align-items: center; gap: .45rem; padding: .22rem .7rem .22rem .55rem;
  border: 1px solid color-mix(in srgb, var(--fv-brand) 28%, transparent); border-radius: 999px;
  background: var(--fv-brand-soft); font-size: .68rem; font-weight: 700; letter-spacing: 0;
  text-transform: none; color: var(--fv-brand); }
.fv-eyebrow::before { content: ""; width: .45rem; height: .45rem; border-radius: 50%;
  background: linear-gradient(135deg, var(--fv-brand), var(--fv-brand-2)); }

.fv-section { display: flex; flex-wrap: wrap; align-items: baseline; gap: .2rem .8rem; margin: 2.4rem 0 .5rem; }
/* Plan de la page : titre h1 (l'en-tête), sections h2, articles et titres de cartes h3 (aucun niveau sauté) */
.fv-section h2 { display: inline-flex; align-items: center; gap: .55rem; margin: 0 !important; padding: 0 !important;
  font: 700 1.3rem/1.3 var(--fv-sans) !important; letter-spacing: -.02em; color: var(--fv-text); }
.fv-section h2::before { content: ""; width: 4px; height: 1.05em; border-radius: 2px; background: var(--accent-bar); }
.fv-section small { font-size: .86rem; color: var(--fv-muted); }

/* Une carte : en HTML (.fv-card) ou un st.container(key="fvpanel_…") (Streamlit ajoute la classe st-key-…) */
.fv-card, [class*="st-key-fvpanel_"], [class*="st-key-fvlead_"], [class*="st-key-fvbox_"], [class*="st-key-fvchart_"] {
  background: var(--card-bg);
  border: 1px solid var(--card-border); border-radius: var(--card-radius); box-shadow: var(--card-shadow); }
.fv-card { padding: 1.15rem 1.25rem; }
.fv-card + .fv-card { margin-top: .9rem; }
.fv-card-title { display: flex; justify-content: space-between; align-items: baseline; gap: 1rem;
  margin: 0 0 .8rem !important; padding: 0 !important; font: 650 .95rem/1.3 var(--fv-sans) !important;
  letter-spacing: -.01em; color: var(--fv-text); }
.fv-card-title small { font-weight: 400; font-size: .76rem; color: var(--fv-muted); }
[class*="st-key-fvpanel_"] { gap: 0 !important; padding: .2rem 0; overflow: hidden; }
[class*="st-key-fvbox_"] { padding: 1.3rem 1.4rem 1rem; margin-top: 1rem; }
[class*="st-key-fvchart_"] { padding: .9rem 1rem .5rem; gap: .4rem !important; }
[class*="st-key-fvset_"] { padding: 1.1rem 1.3rem 1.2rem; gap: .9rem !important; background: var(--fv-surface);
  border: 1px solid var(--fv-line); border-radius: var(--fv-radius); box-shadow: var(--fv-elev); }
[class*="st-key-fvset_"] .fv-section { margin-top: 0; }
.fv-box-title { margin: 0 !important; padding: 0 !important; font: 600 1.15rem/1.3 var(--fv-sans) !important; }
.fv-box-text { margin: .35rem 0 0; color: var(--fv-muted); font-size: .9rem; line-height: 1.5; }
.fv-card > .fv-letter:first-child { margin-top: 0; }
.fv-firm.fv-card { padding: 1.15rem 1.25rem; }
.fv-note { font-size: .78rem; color: var(--fv-muted); line-height: 1.5; }

/* =============================================================================================
   5. Le fil : en-tête, rubriques, articles
   ============================================================================================= */
.fv-sessions { display: flex; flex-wrap: wrap; gap: .4rem; margin: 0; padding: 0; list-style: none; }
.stApp .fv-sessions li { display: inline-flex; align-items: center; gap: .45rem; margin: 0; padding: .3rem .7rem;
  border: 1px solid var(--fv-line); border-radius: 999px; background: color-mix(in srgb, var(--fv-surface) 80%, transparent); font-size: .76rem;
  color: var(--fv-muted); white-space: nowrap; }
.fv-sessions li::before { content: ""; width: .45rem; height: .45rem; border-radius: 50%; background: var(--fv-faint); }
.fv-sessions li.is-open { color: var(--fv-text); }
.fv-sessions li.is-open::before { background: var(--fv-up); box-shadow: 0 0 0 3px var(--fv-up-soft); }
.fv-sessions b { font-weight: 600; color: var(--fv-text); }
.fv-sessions time { font-size: .72rem; font-variant-numeric: tabular-nums; }

.fv-cat { display: inline-flex; align-items: center; gap: .35rem; padding: .08rem .45rem; border-radius: 5px;
  background: color-mix(in srgb, var(--c) 13%, transparent); color: color-mix(in srgb, var(--c) 55%, var(--fv-text));
  font-size: .68rem; font-weight: 600; letter-spacing: 0; text-transform: none; white-space: nowrap; }
.fv-cat::before { content: ""; width: .42rem; height: .42rem; border-radius: 50%; background: var(--c, var(--fv-line-strong)); }
.fv-kicker { display: flex; flex-wrap: wrap; align-items: center; gap: .25rem .75rem; font-size: .78rem; color: var(--fv-muted); }
.fv-src { display: inline-flex; align-items: center; gap: .4rem; color: var(--fv-text); font-weight: 500; }
.fv-src img { width: 16px; height: 16px; border-radius: 4px; }
.fv-time { font-size: .76rem; font-variant-numeric: tabular-nums; }
.fv-flag { padding: .05rem .4rem; border-radius: 5px; background: var(--fv-hover); font-size: .68rem; font-weight: 600; }
.fv-echo { padding: .05rem .45rem; border-radius: 5px; background: var(--fv-brand-soft); color: var(--fv-brand);
  font-size: .7rem; font-weight: 600; }
.fv-headline { margin: .45rem 0 .3rem !important; padding: 0 !important; font-family: var(--fv-serif) !important;
  font-weight: 600 !important; font-size: 1.22rem !important; line-height: 1.28 !important; letter-spacing: -.006em; }
.fv-headline a { color: var(--fv-text) !important; text-decoration: none !important; }
.fv-headline a:hover, .fv-headline a:focus-visible { color: var(--fv-brand) !important; }
.fv-dek { margin: 0; color: var(--fv-muted); font-size: .9rem; line-height: 1.55;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.fv-item.is-read .fv-headline a { color: var(--fv-muted) !important; font-weight: 500; }

/* Le squelette de chargement : des formes grises qui ondulent doucement, à la place des articles à venir */
.fv-skeleton { display: grid; gap: 1rem; }
.fv-sk { display: block; height: .8rem; border-radius: 6px; animation: fv-shimmer 1.4s ease-in-out infinite;
  background: linear-gradient(90deg, var(--fv-hover) 0%, var(--fv-line) 45%, var(--fv-hover) 90%); background-size: 300% 100%; }
.fv-sk-title { height: 1.45rem; border-radius: 8px; }
.fv-sk-media { height: auto; min-height: 15rem; border-radius: 12px; }
.fv-sk-lead, .fv-sk-tile { background: var(--card-bg); border: 1px solid var(--card-border); border-radius: var(--card-radius);
  box-shadow: var(--card-shadow); }
.fv-sk-lead { display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr); gap: 1.5rem; padding: 1.2rem; }
.fv-sk-stack { display: grid; align-content: start; gap: .75rem; padding-top: .3rem; }
.fv-sk-tiles { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 1rem; }
.fv-sk-tile { display: grid; gap: .65rem; padding-bottom: 1.1rem; overflow: hidden; }
.fv-sk-tile .fv-sk-media { min-height: 8.5rem; border-radius: 0; }
.fv-sk-tile > .fv-sk:not(.fv-sk-media) { margin-left: 1rem; max-width: calc(100% - 2rem); }
@keyframes fv-shimmer { from { background-position: 100% 0; } to { background-position: 0 0; } }
@media (max-width: 760px) { .fv-sk-lead, .fv-sk-tiles { grid-template-columns: minmax(0, 1fr); }
  .fv-sk-tile:nth-child(n+2) { display: none; } .fv-sk-lead .fv-sk-media { min-height: 11rem; } }
.fv-sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }

/* Les dépêches arrivent en cascade (300 à 450 ms), une seule fois : Streamlit garde les éléments déjà affichés */
[class*="st-key-fvlead_"], [class*="st-key-fvtile_"], [class*="st-key-fvcard_"] {
  animation: fv-rise var(--duration-slow) cubic-bezier(.2, .7, .2, 1) backwards; }
[class*="st-key-fvtile_"] { animation-delay: 80ms; }
[data-testid="stColumn"]:nth-child(2) > div > [class*="st-key-fvtile_"] { animation-delay: 140ms; }
[data-testid="stColumn"]:nth-child(3) > div > [class*="st-key-fvtile_"] { animation-delay: 200ms; }


/* Barre d'outils du fil : la recherche passe sur sa propre ligne sur un petit écran */
.st-key-fvtoolbar { flex-wrap: wrap; row-gap: .5rem; }
.st-key-fvtoolbar > div:first-child { flex: 1 1 18rem; }
@media (max-width: 640px) {
  .stApp .fv-sessions { flex-wrap: nowrap; overflow-x: auto; padding-bottom: .2rem; scrollbar-width: none; }
}

/* Tendances : des « puces » cliquables qui lancent la recherche */
.fv-trends-label { display: inline-flex; align-items: center; gap: .35rem; font-size: .7rem; font-weight: 700;
  letter-spacing: 0; text-transform: none; color: var(--fv-brand); white-space: nowrap; }
.fv-trends-label::before { content: "↗"; font-size: .9rem; }
.st-key-fvtrends { flex-wrap: wrap; row-gap: .4rem; margin-top: -.2rem; }
.st-key-fvtrends button { min-height: 1.75rem; padding: .1rem .7rem; border: 1px solid var(--fv-line) !important;
  border-radius: 999px; background: var(--fv-surface); color: var(--fv-text); }
.st-key-fvtrends button:hover { border-color: var(--fv-brand) !important; color: var(--fv-brand); }
.st-key-fvtrends button p { font-size: .8rem; }

/* Chaque article est un st.container(key="fvcard_…") à l'intérieur d'une carte « fvpanel_ » */
[class*="st-key-fvcard_"], [class*="st-key-fvcompact_"] { position: relative; padding: .95rem 1.25rem .4rem;
  border-bottom: 1px solid var(--fv-line); transition: background .15s; }
[class*="st-key-fvcard_"]::before { content: ""; position: absolute; left: 0; top: .9rem; bottom: .9rem; width: 3px;
  border-radius: 0 3px 3px 0; background: var(--accent-bar); opacity: 0;
  transition: opacity .15s; }
[class*="st-key-fvcard_"]:hover::before { opacity: 1; }
[class*="st-key-fvcard_"]:last-child, [class*="st-key-fvcompact_"]:last-child { border-bottom: 0; }
[class*="st-key-fvcard_"]:hover, [class*="st-key-fvcompact_"]:hover { background: var(--fv-sunken); }
[class*="st-key-fvcompact_"] { padding: .5rem 1.15rem .15rem; }
.fv-item.is-compact .fv-headline { font-size: 1rem !important; margin: .25rem 0 0 !important; }
[class*="st-key-fvcard_"] button, [class*="st-key-fvcard_"] a[data-testid="stBaseLinkButton-tertiary"],
[class*="st-key-fvcompact_"] button, [class*="st-key-fvcompact_"] a[data-testid="stBaseLinkButton-tertiary"],
[class*="st-key-fvlead_"] button, [class*="st-key-fvlead_"] a[data-testid="stBaseLinkButton-tertiary"],
[class*="st-key-fvtile_"] button, [class*="st-key-fvtile_"] a[data-testid="stBaseLinkButton-tertiary"] {
  min-height: 1.8rem; padding: .1rem .45rem; border-radius: 6px; }
[class*="st-key-fvcard_"] button:hover, [class*="st-key-fvcompact_"] button:hover, [class*="st-key-fvlead_"] button:hover,
[class*="st-key-fvtile_"] button:hover, [class*="st-key-fvtile_"] a[data-testid="stBaseLinkButton-tertiary"]:hover,
[class*="st-key-fvcard_"] a[data-testid="stBaseLinkButton-tertiary"]:hover,
[class*="st-key-fvlead_"] a[data-testid="stBaseLinkButton-tertiary"]:hover { background: var(--fv-hover); }
[class*="st-key-fvcard_"] button p, [class*="st-key-fvcompact_"] button p, [class*="st-key-fvlead_"] button p,
[class*="st-key-fvcard_"] a p, [class*="st-key-fvcompact_"] a p, [class*="st-key-fvlead_"] a p { font-size: .8rem; }

/* Les images : la photo de l'article (sans photo, rien : l'article passe en version texte) */
.fv-media { display: block; overflow: hidden; border-radius: 12px; background: var(--fv-hover); }
.fv-media > img { display: block; width: 100%; aspect-ratio: 16 / 10; object-fit: cover; transition: transform .45s ease; }
.fv-media:hover > img { transform: scale(1.035); }

/* La une : grande image à gauche, texte à droite */
[class*="st-key-fvlead_"] { padding: 1.2rem 1.3rem .65rem; border-radius: 18px; }
.fv-item.layout-lead { display: grid; grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr); gap: 1.4rem; align-items: center; }
.layout-lead .fv-media > img { aspect-ratio: 4 / 3; }
.fv-lead .fv-headline { font-size: clamp(1.4rem, 2.4vw, 1.85rem) !important; line-height: 1.18 !important;
  letter-spacing: -.012em; margin-top: .55rem !important; }
.fv-lead .fv-dek { font-size: .98rem; -webkit-line-clamp: 5; }
@media (max-width: 760px) { .fv-item.layout-lead { grid-template-columns: 1fr; gap: .9rem; } }
/* Une sans photo : le titre prend toute la largeur, comme la manchette d'un journal */
.fv-item.layout-lead.no-media { display: block; padding: .3rem .2rem .2rem 1.1rem; border-left: 4px solid var(--c); }
.fv-lead.no-media .fv-headline { font-size: clamp(1.6rem, 3vw, 2.3rem) !important; max-width: 30ch; }
.fv-lead.no-media .fv-dek { max-width: 75ch; -webkit-line-clamp: 3; }

/* Les autres titres : vignettes avec image en haut */
[class*="st-key-fvtile_"] { height: 100%; padding: 0 0 .35rem; gap: .25rem !important; overflow: hidden;
  background: var(--fv-surface); border: 1px solid var(--fv-line); border-radius: var(--fv-radius);
  box-shadow: var(--fv-elev); transition: transform .2s ease, box-shadow .2s, border-color .2s; }
[class*="st-key-fvtile_"]:hover { transform: translateY(-2px); border-color: var(--fv-line-strong); box-shadow: var(--fv-elev-hover); }
/* Vignette sans photo : un liseré de la couleur de la rubrique, et le chapeau en plus du titre */
.layout-tile.no-media { border-top: 3px solid var(--c); }
.layout-tile.no-media .fv-item-text { padding-top: .9rem; }
.layout-tile.no-media .fv-dek { margin-top: .2rem; -webkit-line-clamp: 3; font-size: .85rem; }
@media (prefers-reduced-motion: reduce) { [class*="st-key-fvtile_"] { transition: none; } [class*="st-key-fvtile_"]:hover { transform: none; } }
.layout-tile .fv-media { border-radius: 0; }
.layout-tile .fv-item-text { padding: .7rem .9rem 0; }
.layout-tile .fv-ago { display: none; }  /* colonne étroite : l'heure suffit… */
.layout-tile .fv-kicker { flex-wrap: nowrap; overflow: hidden; white-space: nowrap; }  /* … sur une seule ligne */
.layout-tile .fv-headline { font-size: 1.02rem !important; line-height: 1.3 !important; min-height: 3.9em;
  display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
.fv-tile-src { display: flex; align-items: center; gap: .4rem; margin: .3rem 0 0; font-size: .78rem; color: var(--fv-muted); }
.fv-tile-src img { width: 14px; height: 14px; border-radius: 3px; }
[class*="st-key-fvtile_"] [class*="st-key-fvactions_"] { padding: 0 .5rem; }

/* Une ligne du fil, avec une petite image à droite */
.fv-item.has-thumb { display: grid; grid-template-columns: minmax(0, 1fr) 140px; gap: 1.1rem; align-items: start; }
.fv-thumb { display: block; overflow: hidden; border-radius: 10px; margin-top: .25rem; box-shadow: 0 1px 2px var(--fv-shadow); }
.fv-thumb > img { display: block; width: 140px; aspect-ratio: 3 / 2; object-fit: cover; transition: transform .35s ease; }
.fv-thumb:hover > img { transform: scale(1.04); }
@media (max-width: 640px) { .fv-item.has-thumb { grid-template-columns: minmax(0, 1fr) 96px; }
  .fv-thumb > img { width: 96px; } }
@media (prefers-reduced-motion: reduce) { .fv-media > img, .fv-thumb > img { transition: none; } }

/* Colonne de droite */
.fv-bars { list-style: none; margin: 0; padding: 0; display: grid; gap: .55rem; }
.fv-bars li { display: grid; grid-template-columns: 7rem 1fr 2.2rem; align-items: center; gap: .6rem; margin: 0; font-size: .82rem; }
.fv-track { height: 6px; border-radius: 3px; background: var(--fv-hover); overflow: hidden; }
.fv-track i { display: block; height: 100%; min-width: 2px; border-radius: 3px; background: var(--c, var(--fv-brand)); }
.fv-bars .fv-cat { justify-self: start; }
.fv-num { text-align: right; font-variant-numeric: tabular-nums; }
.fv-sources { list-style: none; margin: 0; padding: 0; }
.fv-sources li { display: flex; align-items: center; gap: .55rem; margin: 0; padding: .42rem 0;
  border-bottom: 1px solid var(--fv-line); font-size: .84rem; }
.fv-sources li:last-child { border-bottom: 0; }
.fv-sources li img { width: 16px; height: 16px; border-radius: 4px; }
.fv-sources li span:last-child { margin-left: auto; color: var(--fv-muted); font-variant-numeric: tabular-nums; }

/* =============================================================================================
   6. Données de marché : bandeau, hausse/baisse, tuiles, carte de chaleur
   ============================================================================================= */
.fv-tape { display: flex; align-items: stretch; margin: -.6rem 0 1.2rem; overflow: hidden; border-radius: 12px;
  background: color-mix(in srgb, var(--fv-surface) 85%, transparent); border: 1px solid var(--fv-line);
  box-shadow: inset 0 1px 0 var(--fv-hi), 0 1px 2px var(--fv-shadow); font-size: .78rem; }
.fv-tape-label { display: flex; align-items: center; gap: .5rem; padding: 0 .95rem; border-right: 1px solid var(--fv-line);
  font-size: .66rem; font-weight: 700; letter-spacing: 0; text-transform: none; color: var(--fv-text); white-space: nowrap;
  background: linear-gradient(90deg, var(--fv-brand-soft), transparent); }
.fv-tape-label::before { content: ""; width: .5rem; height: .5rem; border-radius: 50%; background: var(--fv-up);
  box-shadow: 0 0 0 3px var(--fv-up-soft); animation: fv-pulse 2.4s ease-in-out infinite; }
@keyframes fv-pulse { 50% { box-shadow: 0 0 0 6px transparent; } }
.fv-tape-window { flex: 1; overflow: hidden; mask-image: linear-gradient(90deg, transparent, #000 3%, #000 97%, transparent); }
.fv-tape-track { display: inline-flex; white-space: nowrap; padding: .55rem 0; animation: fv-tape 110s linear infinite; }
/* Un contenu qui bouge doit pouvoir s'arrêter : survol, focus clavier ou doigt posé (et « moins d'animations ») */
.fv-tape:hover .fv-tape-track, .fv-tape:focus-within .fv-tape-track, .fv-tape:active .fv-tape-track { animation-play-state: paused; }
.fv-tick { display: inline-flex; align-items: baseline; gap: .45rem; padding: 0 1.15rem; font-family: var(--fv-mono);
  font-size: .76rem; border-right: 1px solid var(--fv-line); }
.fv-tick b { font-family: var(--fv-sans); font-weight: 600; font-size: .78rem; color: var(--fv-text); }
@keyframes fv-tape { from { transform: translateX(0); } to { transform: translateX(-50%); } }

/* Hausse / baisse : le chiffre et la flèche prennent la couleur (contraste vérifié sur les deux thèmes) */
.fv-up, .fv-down { font-variant-numeric: tabular-nums; }
.fv-up { color: var(--fv-up); }
.fv-down { color: var(--fv-down); }
.fv-flat { color: var(--fv-muted); }
.fv-up::before, .fv-down::before, .fv-flat::before { display: inline-block; margin-right: .25rem; font-size: .78em; }
.fv-up::before { content: "▲"; }
.fv-down::before { content: "▼"; }
.fv-flat::before { content: "■"; font-size: .6em; vertical-align: .12em; }
.fv-pill-up, .fv-pill-down { padding: .08rem .45rem; border-radius: 5px; }
.fv-pill-up { background: var(--fv-up-soft); }
.fv-pill-down { background: var(--fv-down-soft); }

.fv-group { margin: 1rem 0 .45rem; font-size: .74rem; font-weight: 600; letter-spacing: 0; text-transform: none;
  color: var(--fv-muted); }
.fv-tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(215px, 1fr)); gap: .8rem; }
.fv-tile { position: relative; display: grid; grid-template-columns: 1fr 96px; align-items: end; gap: .2rem .7rem;
  grid-template-areas: "label label" "value spark" "delta spark" "sub sub"; overflow: hidden;
  padding: .95rem 1rem .85rem; background: var(--fv-surface); border: 1px solid var(--fv-line);
  border-radius: var(--fv-radius); box-shadow: var(--fv-elev); transition: transform .2s ease, box-shadow .2s, border-color .2s; }
.fv-tile::before { content: ""; position: absolute; inset: 0 0 auto; height: 3px; background: var(--fv-faint); opacity: .7; }
.fv-tile.is-up::before { background: linear-gradient(90deg, var(--fv-up), transparent); }
.fv-tile.is-down::before { background: linear-gradient(90deg, var(--fv-down), transparent); }
.fv-tile.is-up { background: linear-gradient(180deg, color-mix(in srgb, var(--fv-up-soft) 70%, transparent), var(--fv-surface) 55%); }
.fv-tile.is-down { background: linear-gradient(180deg, color-mix(in srgb, var(--fv-down-soft) 70%, transparent), var(--fv-surface) 55%); }
.fv-tile:hover { transform: translateY(-2px); border-color: var(--fv-line-strong); box-shadow: var(--fv-elev-hover); }
.fv-tile-label { grid-area: label; font-size: .8rem; font-weight: 600; color: var(--fv-muted); letter-spacing: .01em; }
.fv-tile-value { grid-area: value; margin-top: .15rem; font-family: var(--fv-mono); font-size: 1.45rem; font-weight: 500;
  letter-spacing: -.03em; line-height: 1.15; color: var(--fv-text); }
.fv-tile-delta { grid-area: delta; font-size: .8rem; font-weight: 600; }
.fv-tile-delta .fv-up, .fv-tile-delta .fv-down { display: inline-block; padding: .08rem .45rem; border-radius: 6px; }
.fv-tile-delta .fv-up { background: var(--fv-up-soft); }
.fv-tile-delta .fv-down { background: var(--fv-down-soft); color: var(--fv-down-on-soft); }
.fv-tile img { grid-area: spark; width: 96px; height: 34px; }
.fv-tile-sub { grid-area: sub; margin-top: .45rem; padding-top: .45rem; border-top: 1px dashed var(--fv-line);
  font-size: .72rem; color: var(--fv-muted); }
@media (prefers-reduced-motion: reduce) { .fv-tile { transition: none; } .fv-tile:hover { transform: none; } }

.fv-heat { display: grid; grid-template-columns: 9.5rem 1fr; gap: 4px 1rem; align-items: stretch; }
.fv-heat-row { display: grid; grid-template-columns: repeat(auto-fill, minmax(118px, 1fr)); gap: 4px; }
.fv-heat-label { font-size: .78rem; font-weight: 600; padding-top: .55rem; color: var(--fv-muted); }
.fv-cell { padding: .5rem .6rem; border-radius: 6px; font-size: .78rem; line-height: 1.3;
  background: color-mix(in srgb, var(--c) var(--a), var(--fv-surface)); border: 1px solid var(--fv-line); }
.fv-cell b { display: block; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.fv-cell span { font-family: var(--fv-mono); font-size: .76rem; color: var(--fv-text); }
.fv-cell span::before { color: inherit; }
.fv-heat-legend { display: flex; align-items: center; gap: .6rem; margin-top: .8rem; font-size: .74rem; color: var(--fv-muted); }
.fv-heat-legend i { width: 140px; height: 8px; border-radius: 4px;
  background: linear-gradient(90deg, color-mix(in srgb, var(--fv-down) 62%, var(--fv-surface)), var(--fv-surface),
  color-mix(in srgb, var(--fv-up) 62%, var(--fv-surface))); border: 1px solid var(--fv-line); }
@media (max-width: 640px) { .fv-heat { grid-template-columns: 1fr; } .fv-heat-label { padding-top: .4rem; } }

/* =============================================================================================
   7. Chiffres clés, listes, tonalité, tableaux
   ============================================================================================= */
/* Les chiffres clés, dans le style des tuiles de la marque : léger voile de couleur, liseré dégradé en haut */
.fv-kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: .9rem; margin-top: .4rem; }
.fv-kpi { position: relative; padding: 1.15rem 1.2rem 1.05rem; border: 1px solid var(--fv-line); border-radius: var(--radius-lg);
  background: linear-gradient(180deg, color-mix(in srgb, var(--fv-brand) 7%, transparent), transparent 60%), var(--fv-surface);
  box-shadow: inset 0 1px 0 var(--fv-hi), 0 18px 40px -26px var(--fv-shadow-deep); min-width: 0; overflow: hidden; }
.fv-kpi::after { content: ""; position: absolute; left: 0; right: 0; top: 0; height: 3px;
  background: linear-gradient(90deg, var(--fv-brand), var(--fv-brand-2)); }
.fv-kpi-label { font-size: .8rem; font-weight: 600; color: var(--fv-muted); }
.fv-kpi-value { margin-top: .4rem; font-size: 1.85rem; font-weight: 700; letter-spacing: -.02em; line-height: 1.12;
  font-variant-numeric: tabular-nums; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.fv-kpi-sub { margin-top: .3rem; font-size: .8rem; color: var(--fv-muted); }
.fv-breadth { display: flex; height: 6px; border-radius: 3px; overflow: hidden; gap: 2px; margin: .5rem 0 .3rem; }
.fv-breadth i { display: block; }
.fv-chart-title { display: flex; align-items: center; justify-content: space-between; margin: .5rem 0 -.1rem; font-size: .8rem; }
.fv-chart-title small { color: var(--fv-muted); font-variant-numeric: tabular-nums; }

.fv-list { list-style: none; margin: 0; padding: 0; }
.fv-list li { display: grid; grid-template-columns: 18px minmax(6rem, 10rem) 1fr 2.6rem; align-items: center; gap: .65rem;
  margin: 0; padding: .45rem 0; border-bottom: 1px solid var(--fv-line); font-size: .85rem; }
.fv-list li:last-child { border-bottom: 0; }
.fv-list li img { width: 18px; height: 18px; border-radius: 4px; }
.fv-list small { color: var(--fv-muted); font-size: .7rem; margin-left: .35rem; }
.fv-tone { list-style: none; margin: 0; padding: 0; }
.fv-tone li { display: grid; grid-template-columns: 8rem 1fr 3.6rem; align-items: center; gap: .7rem; margin: 0;
  padding: .55rem 0; border-bottom: 1px solid var(--fv-line); font-size: .82rem; }
.fv-tone li:last-child { border-bottom: 0; }
.fv-tone .fv-axis { position: relative; height: 10px; }
.fv-tone .fv-axis::before { content: ""; position: absolute; left: 50%; top: -4px; bottom: -4px; width: 1px;
  background: var(--fv-line-strong); }
.fv-tone .fv-axis i { position: absolute; top: 1px; height: 8px; }
.fv-tone .fv-axis i.pos { left: 50%; background: var(--fv-up); border-radius: 0 4px 4px 0; }
.fv-tone .fv-axis i.neg { right: 50%; background: var(--fv-down); border-radius: 4px 0 0 4px; }
.fv-tone small { display: block; margin-top: .2rem; color: var(--fv-muted); font-size: .7rem; }

.fv-table-wrap { overflow-x: auto; background: var(--fv-surface); border: 1px solid var(--fv-line);
  border-radius: var(--fv-radius); box-shadow: var(--fv-elev); }
.fv-table { width: 100%; border-collapse: collapse; font-size: .86rem; }
.fv-table th { padding: .55rem .8rem; background: var(--fv-sunken); border-bottom: 1px solid var(--fv-line);
  text-align: right; font-size: .7rem; font-weight: 600; letter-spacing: 0; text-transform: none;
  color: var(--fv-muted); white-space: nowrap; }
.fv-table td { padding: .55rem .8rem; border-bottom: 1px solid var(--fv-line); text-align: right;
  font-variant-numeric: tabular-nums; white-space: nowrap; }
.fv-table th:first-child, .fv-table td:first-child { text-align: left; }
.fv-table td:first-child { font-weight: 600; white-space: normal; }
.fv-table tbody tr:last-child td { border-bottom: 0; }
.fv-table tbody tr:hover td { background: var(--fv-sunken); }
.fv-table small { color: var(--fv-muted); font-weight: 400; }
.fv-table .fv-swatch { display: inline-block; width: 10px; height: 10px; margin-right: .5rem; vertical-align: -1px;
  border-radius: 3px; background: var(--c, var(--fv-line-strong)); }

.fv-ranking { list-style: none; margin: 0; padding: 0; }
.fv-ranking li { display: flex; justify-content: space-between; gap: 1rem; margin: 0; padding: .5rem 0;
  border-bottom: 1px solid var(--fv-line); font-size: .86rem; }
.fv-ranking li:last-child { border-bottom: 0; }
.fv-ranking small { color: var(--fv-muted); }

/* Chaque valeur mène à sa fiche : un lien qui garde l'allure de son bloc (pas de bleu ni de soulignement), un survol
   qui éclaircit ou souligne le liseré, et un anneau de focus bien visible au clavier */
a.fv-tile, a.fv-float, a.fv-cell, a.fv-tick, a.fv-rank-link { color: inherit; text-decoration: none; cursor: pointer; }
a.fv-tile:hover, a.fv-float:hover, a.fv-cell:hover, a.fv-tick:hover, a.fv-rank-link:hover { color: inherit; text-decoration: none; }
a.fv-tile:focus-visible, a.fv-float:focus-visible, a.fv-cell:focus-visible, a.fv-tick:focus-visible {
  outline: 2px solid var(--fv-brand); outline-offset: 2px; }
a.fv-cell { display: block; transition: border-color .15s, box-shadow .15s, filter .15s; }
a.fv-cell:hover, a.fv-cell:focus-visible { border-color: var(--fv-brand); box-shadow: 0 0 0 1px var(--fv-brand);
  filter: brightness(1.06); position: relative; z-index: 1; }
a.fv-float { transition: border-color .15s, box-shadow .2s; }
a.fv-float:hover, a.fv-float:focus-visible { border-color: var(--fv-brand); }
a.fv-tick { padding-block: .3rem; margin-block: -.3rem; border-radius: 6px; transition: background-color .15s; }
a.fv-tick:focus-visible { outline-offset: -2px; }
a.fv-tick:hover, a.fv-tick:focus-visible { background: var(--fv-sunken); }
a.fv-tick:hover b, a.fv-tick:focus-visible b { color: var(--fv-brand); }
.fv-ranking li:has(.fv-rank-link) { position: relative; transition: background-color .15s; }
.fv-ranking li:has(.fv-rank-link):hover { background: var(--fv-sunken); }
.fv-rank-link::after { content: ""; position: absolute; inset: 0; border-radius: 6px; }  /* toute la ligne est cliquable */
.fv-rank-link:hover b, .fv-rank-link:focus-visible b { color: var(--fv-brand); }
.fv-rank-link:focus-visible { outline: none; }
.fv-rank-link:focus-visible::after { outline: 2px solid var(--fv-brand); outline-offset: -2px; }
.fv-rank-link b { font-weight: 600; }
.fv-agenda { list-style: none; margin: 0; padding: 0; }
.fv-agenda li { display: flex; justify-content: space-between; gap: 1rem; margin: 0; padding: .5rem 0;
  border-bottom: 1px solid var(--fv-line); font-size: .85rem; }
.fv-agenda li:last-child { border-bottom: 0; }
.fv-agenda li span:last-child { text-align: right; font-weight: 500; }
.fv-agenda small { display: block; font-weight: 400; color: var(--fv-muted); font-size: .72rem; }
.fv-convert { margin: .3rem 0 .2rem; font-size: 1.9rem; font-weight: 600; letter-spacing: -.02em;
  font-variant-numeric: tabular-nums; }
.fv-convert small { display: block; margin-top: .2rem; font-size: .8rem; font-weight: 400; color: var(--fv-muted); letter-spacing: 0; }

/* Tableau de bord économique */
.fv-move { color: var(--fv-muted); font-variant-numeric: tabular-nums; white-space: nowrap; }
.fv-macro td { vertical-align: middle; }
.fv-mcell { display: inline-grid; grid-template-columns: auto 64px; align-items: center; gap: 0 .7rem; text-align: right; }
.fv-mcell b { font-size: 1.02rem; font-weight: 600; }
.fv-mcell img { grid-row: span 2; width: 64px; height: 24px; }
.fv-mcell small { font-size: .72rem; color: var(--fv-muted); }
.fv-macro td:first-child small { display: block; margin-top: .15rem; font-weight: 400; font-size: .74rem; color: var(--fv-muted);
  white-space: normal; max-width: 22rem; }
.fv-verdict { display: inline-block; margin-top: .45rem; padding: .1rem .5rem; border-radius: 5px; font-size: .74rem; font-weight: 600;
  background: var(--fv-brand-soft); color: var(--fv-brand); }

/* Cryptomonnaies : nom avec logo, jauge de l'indice peur et avidité */
.fv-coin { display: inline-flex; align-items: center; gap: .55rem; }
.fv-coin img { width: 20px; height: 20px; border-radius: 50%; }
.fv-coin small { font-variant-numeric: tabular-nums; }
.fv-table td img.fv-spark { display: block; width: 96px; height: 28px; margin-left: auto; }
.fv-gauge-value { display: flex; align-items: baseline; gap: .6rem; margin: .2rem 0 .8rem; }
.fv-gauge-value b { font-family: var(--fv-mono); font-size: 2.4rem; font-weight: 500; letter-spacing: -.03em; line-height: 1; }
.fv-gauge-value span { font-size: 1rem; font-weight: 600; }
.fv-gauge-bar { position: relative; height: 10px; border-radius: 5px;
  background: linear-gradient(90deg, var(--fv-down), var(--fv-warn) 30%, var(--fv-faint) 50%,
    color-mix(in srgb, var(--fv-up) 60%, var(--fv-faint)) 70%, var(--fv-up)); }
.fv-gauge-bar i { position: absolute; top: -5px; width: 6px; height: 20px; margin-left: -3px; border-radius: 3px;
  background: var(--fv-text); box-shadow: 0 0 0 2px var(--fv-surface); }
.fv-gauge-scale { display: flex; justify-content: space-between; margin-top: .4rem; font-size: .72rem; color: var(--fv-muted); }
.fv-gauge-history { display: grid; grid-template-columns: repeat(3, 1fr); gap: .5rem; margin-top: 1rem; }
.fv-gauge-history div { padding: .5rem .6rem; border: 1px solid var(--fv-line); border-radius: 8px; font-size: .74rem;
  color: var(--fv-muted); }
.fv-gauge-history b { display: block; font-size: .95rem; color: var(--fv-text); }

/* Quiz */
.fv-quiz-question small { font-size: .74rem; font-weight: 600; letter-spacing: 0; text-transform: none;
  color: var(--fv-brand); }
.fv-quiz-question p { margin: .5rem 0 .1rem; font-family: var(--fv-serif); font-size: 1.25rem; line-height: 1.5; }
.fv-quiz-choice { padding: .55rem 1rem; border: 1px solid var(--fv-line-strong); border-radius: 8px; text-align: center;
  background: var(--fv-surface); font-size: .95rem; color: var(--fv-muted); }
.fv-quiz-choice.is-right { border-color: var(--fv-up); background: var(--fv-up-soft); color: var(--fv-up); font-weight: 600; }
.fv-quiz-choice.is-wrong { border-color: var(--fv-down); background: var(--fv-down-soft); color: var(--fv-down); font-weight: 600; }
.fv-quiz-feedback { margin: .3rem 0; font-weight: 600; }
.fv-quiz-feedback.is-right { color: var(--fv-up); }
.fv-quiz-feedback.is-wrong { color: var(--fv-down); }
.fv-quiz-wrong { font-size: .8rem; color: var(--fv-down); }

/* =============================================================================================
   8. Fiche entreprise
   ============================================================================================= */
.fv-firm { display: flex; align-items: center; gap: .9rem; margin: .8rem 0 .3rem; }
.fv-firm img { width: 48px; height: 48px; border-radius: 12px; background: var(--ink-0); padding: 6px;
  border: 1px solid var(--fv-line); }
.fv-firm h2 { margin: 0 !important; padding: 0 !important; font: 700 clamp(1.4rem, 2.6vw, 1.8rem)/1.15 var(--fv-sans) !important;
  letter-spacing: -.02em; }
.fv-firm p { margin: .2rem 0 0; font-size: .8rem; color: var(--fv-muted); }
.fv-quote-big { display: flex; flex-wrap: wrap; align-items: baseline; gap: .3rem 1rem; margin: .6rem 0 .2rem; }
.fv-quote-big b { font-family: var(--fv-mono); font-size: 1.9rem; font-weight: 500; letter-spacing: -.03em; }
.fv-quote-big span { font-size: .95rem; font-weight: 500; }
.fv-quote-big small { font-size: .78rem; color: var(--fv-muted); }
.fv-cites { margin-top: .6rem; }
.fv-cites-title { margin: 0 0 .4rem !important; font-size: .7rem; font-weight: 700; letter-spacing: 0;
  text-transform: none; color: var(--fv-muted); }
.fv-cites-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: .5rem; }
.fv-cite { display: flex; align-items: flex-start; gap: .55rem; padding: .55rem .7rem; border-radius: 10px;
  background: var(--fv-surface); border: 1px solid var(--fv-line); color: var(--fv-text) !important;
  text-decoration: none !important; transition: border-color .15s, box-shadow .15s; }
.fv-cite:hover { border-color: var(--fv-brand); box-shadow: 0 2px 10px var(--fv-shadow); }
.fv-cite-n { flex: none; display: grid; place-items: center; min-width: 1.35rem; height: 1.35rem; border-radius: 6px;
  font: 600 .72rem/1 var(--fv-mono); background: var(--fv-brand-soft); color: var(--fv-brand); }
.fv-cite img { flex: none; width: 16px; height: 16px; margin-top: .15rem; border-radius: 3px; }
.fv-cite-text { min-width: 0; font-size: .8rem; line-height: 1.35; }
.fv-cite-text b { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
  font-weight: 600; }
.fv-cite-text small { display: block; margin-top: .15rem; color: var(--fv-muted); font-size: .72rem; }
.fv-legend { display: flex; flex-wrap: wrap; gap: .35rem 1.4rem; margin: .2rem 0 0; padding: 0 .3rem; list-style: none; font-size: .86rem; color: var(--fv-muted); }
.fv-legend li { display: inline-flex; align-items: center; gap: .45rem; margin: 0; padding: 0; }
.fv-legend i { width: .65rem; height: .65rem; border-radius: 50%; background: var(--c, var(--fv-line-strong)); }
.fv-legend b { color: var(--fv-text); font-weight: 600; font-variant-numeric: tabular-nums; }
.fv-plain { margin: 0; border-top: 1px solid var(--fv-line); }
.fv-plain div { display: grid; grid-template-columns: minmax(12rem, 1fr) 3fr; gap: .2rem 2rem; padding: .95rem 0; border-bottom: 1px solid var(--fv-line); }
.fv-plain dt { font-weight: 600; font-size: .95rem; color: var(--fv-text); }
.fv-plain dd { margin: 0; max-width: 72ch; font-size: .98rem; line-height: 1.55; color: var(--fv-muted); text-wrap: pretty; }
.fv-plain b { color: var(--fv-text); font-weight: 600; font-variant-numeric: tabular-nums; }
@media (max-width: 640px) { .fv-plain div { grid-template-columns: 1fr; padding: .8rem 0; } }
.fv-ratios { margin: 0; display: grid; grid-template-columns: 1fr auto; }
.fv-ratios dt, .fv-ratios dd { margin: 0; padding: .45rem 0; border-bottom: 1px solid var(--fv-line); font-size: .85rem; }
.fv-ratios dt { cursor: help; color: var(--fv-muted); }
.fv-ratios dd { text-align: right; font-variant-numeric: tabular-nums; font-weight: 600; }
.fv-range { margin: 1rem 0 .2rem; font-size: .78rem; color: var(--fv-muted); }
.fv-range-bar { position: relative; height: 6px; margin: .5rem 0 .35rem; border-radius: 3px;
  background: linear-gradient(90deg, color-mix(in srgb, var(--fv-down) 45%, var(--fv-surface)), var(--fv-hover),
  color-mix(in srgb, var(--fv-up) 45%, var(--fv-surface))); }
.fv-range-bar i { position: absolute; top: -5px; width: 4px; height: 16px; margin-left: -2px; border-radius: 2px;
  background: var(--fv-text); box-shadow: 0 0 0 2px var(--fv-surface); }
.fv-range-ends { display: flex; justify-content: space-between; font-variant-numeric: tabular-nums; }

/* =============================================================================================
   9. Résumé, notes, glossaire, brief
   ============================================================================================= */
.fv-brief { margin: .6rem 0 .3rem; padding: .8rem 1rem .7rem; border: 1px solid color-mix(in srgb, var(--fv-brand) 25%, transparent);
  background: var(--fv-brand-soft); border-radius: 8px; }
.fv-brief-head { display: flex; flex-wrap: wrap; justify-content: space-between; gap: .2rem 1rem; margin-bottom: .4rem;
  font-size: .7rem; font-weight: 700; letter-spacing: 0; text-transform: none; color: var(--fv-brand); }
.fv-brief-head small { font-size: .72rem; font-weight: 400; letter-spacing: 0; text-transform: none; color: var(--fv-muted); }
.fv-brief ul { margin: 0; padding-left: 1.1rem; }
.fv-brief li { margin: .25rem 0; font-size: .92rem; line-height: 1.5; }
.fv-brief-why { margin: .45rem 0 0; font-size: .9rem; line-height: 1.5; }
.fv-brief-note { margin: .45rem 0 0; font-size: .72rem; color: var(--fv-muted); }
.fv-note-block { margin: .5rem 0 .1rem; padding: .5rem .85rem; border-left: 3px solid var(--fv-warn);
  background: var(--fv-warn-soft); border-radius: 0 6px 6px 0; font-size: .92rem; }
.fv-note-block b { display: block; margin-bottom: .15rem; font-size: .66rem; font-weight: 700; letter-spacing: 0;
  text-transform: none; color: var(--fv-warn); }

.fv-word { margin: .5rem 0 .4rem; padding: 1.1rem 1.25rem; background: var(--fv-surface); border: 1px solid var(--fv-line);
  border-left: 4px solid var(--fv-brand); border-radius: var(--fv-radius); box-shadow: var(--fv-elev); }
.fv-word small { font-size: .7rem; font-weight: 600; letter-spacing: 0; text-transform: none; color: var(--fv-brand); }
.fv-word h3 { margin: .3rem 0 .35rem !important; padding: 0 !important; font: 700 1.5rem/1.2 var(--fv-sans) !important;
  letter-spacing: -.02em; }
.fv-word p { margin: 0; font-size: .97rem; line-height: 1.55; color: var(--fv-muted); }
.fv-letter { margin: 1.4rem 0 .3rem; padding-bottom: .3rem; border-bottom: 1px solid var(--fv-line);
  font-size: 1.15rem; font-weight: 700; color: var(--fv-brand); }
.fv-gloss { margin: 0; }
.fv-gloss dt { margin-top: .8rem; font-weight: 600; font-size: .95rem; }
.fv-gloss dt small { margin-left: .5rem; padding: .05rem .4rem; border-radius: 5px; background: var(--fv-hover);
  font-weight: 500; font-size: .7rem; color: var(--fv-muted); }
.fv-gloss dd { margin: .2rem 0 0; color: var(--fv-muted); font-size: .92rem; line-height: 1.55; }

.fv-edition-line { margin: .6rem 0 0; font-size: .8rem; color: var(--fv-muted); }
.fv-lede { margin: .2rem 0 .8rem; font-family: var(--fv-serif); font-size: clamp(1.15rem, 2vw, 1.4rem); line-height: 1.5; }
.fv-front { list-style: none; margin: 0; padding: 0; }
.fv-front li { margin: 0; padding: .8rem 0 .85rem; border-bottom: 1px solid var(--fv-line); }
.fv-front li:last-child { border-bottom: 0; }
.fv-front li a { display: block; margin: .4rem 0 .2rem; color: var(--fv-text) !important; text-decoration: none !important;
  font-family: var(--fv-serif); font-weight: 600; font-size: 1.15rem; line-height: 1.3; }
.fv-front li a:hover { color: var(--fv-brand) !important; }
.fv-front small { color: var(--fv-muted); font-size: .76rem; }
.fv-topics { list-style: none; margin: 0; padding: 0; counter-reset: topic; }
.fv-topics li { display: grid; grid-template-columns: 1.7rem 1fr auto; gap: .5rem; align-items: baseline; margin: 0;
  padding: .5rem 0; border-bottom: 1px solid var(--fv-line); counter-increment: topic; font-size: .92rem; }
.fv-topics li:last-child { border-bottom: 0; }
.fv-topics li::before { content: counter(topic); font-size: .8rem; font-weight: 500;
  color: var(--fv-brand); }
.fv-topics li a { font-weight: 600; color: inherit !important; text-decoration: none !important; }
.fv-topics li a:hover { color: var(--fv-brand) !important; text-decoration: underline !important; text-underline-offset: .2em; }
.fv-topics small { color: var(--fv-muted); font-size: .76rem; font-variant-numeric: tabular-nums; }

/* =============================================================================================
   10. Alertes
   ============================================================================================= */
.fv-alert-banner { display: flex; flex-wrap: wrap; align-items: center; gap: .3rem 1rem; margin: -.3rem 0 1.1rem;
  padding: .6rem .9rem; background: var(--fv-warn-soft); border: 1px solid color-mix(in srgb, var(--fv-warn) 35%, transparent);
  border-radius: var(--fv-radius); font-size: .86rem; }
.fv-alert-banner b { display: inline-flex; align-items: center; gap: .4rem; font-size: .7rem; font-weight: 700;
  letter-spacing: 0; text-transform: none; color: var(--fv-warn); }
.fv-alert-banner b::before { content: ""; width: .5rem; height: .5rem; border-radius: 50%; background: var(--fv-warn); }
.fv-alert-banner a { margin-left: auto; color: var(--fv-warn) !important; font-size: .8rem; font-weight: 600; }
.fv-status { display: inline-flex; align-items: center; gap: .4rem; font-size: .78rem; font-weight: 600; color: var(--fv-warn); }
.fv-status::before { content: ""; width: .5rem; height: .5rem; border-radius: 50%; border: 1.5px solid currentColor; }
.fv-status.is-on::before { background: currentColor; }
.fv-status.is-off { color: var(--fv-muted); font-weight: 500; }
[class*="st-key-fvalert_"] { padding: .55rem 1.1rem; border-bottom: 1px solid var(--fv-line); }
[class*="st-key-fvalert_"]:last-child { border-bottom: 0; }
.fv-alert-row { display: grid; grid-template-columns: 7.5rem 1fr auto; gap: .2rem 1rem; align-items: baseline; font-size: .9rem; }
.fv-alert-row small { color: var(--fv-muted); font-size: .78rem; }
@media (max-width: 640px) { .fv-alert-row { grid-template-columns: 1fr; } }

/* =============================================================================================
   11. Pied de page
   ============================================================================================= */
.fv-footer { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 1rem 2.5rem; margin: 3.5rem 0 0;
  padding: 1.6rem 0 0; border-top: 1px solid var(--fv-line); }
.fv-wordmark { font: 700 1.2rem/1 var(--fv-sans); letter-spacing: -.02em; color: var(--fv-text); }
.fv-wordmark em { font-style: normal; background: linear-gradient(90deg, var(--fv-brand), var(--fv-brand-2));
  -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; }
.fv-footer-brand p { margin: .45rem 0 0; font-size: .85rem; color: var(--fv-muted); }
.fv-footer-links { display: flex; flex-wrap: wrap; gap: .35rem 1.2rem; align-content: start; justify-content: flex-end; }
.fv-footer-links a { font-size: .85rem; font-weight: 500; color: var(--fv-muted) !important; text-decoration: none !important; }
.fv-footer-links a:hover { color: var(--fv-brand) !important; }
.fv-footer-mark { display: inline-flex; align-items: center; gap: .55rem; }
.fv-footer-mark img { border-radius: 8px; box-shadow: 0 6px 16px -6px rgba(36, 81, 222, .6); }
.fv-footer-note { grid-column: 1 / -1; margin: .4rem 0 0; font-size: .74rem; line-height: 1.6; color: var(--fv-muted); }
@media (max-width: 640px) { .fv-footer { grid-template-columns: 1fr; } .fv-footer-links { justify-content: flex-start; } }

/* =============================================================================================
   12. Direction artistique « terminal de nuit » et transitions (guide 29, art.py)
   ============================================================================================= */
/* Le décor de l'en-tête : deux halos qui dérivent lentement, la ligne de cours signature qui se dessine */
.fv-hero-art { position: absolute; inset: 0; z-index: -1; overflow: hidden; pointer-events: none;
  /* bords fondus : le décor se perd dans le fond de la page, sans rectangle visible */
  -webkit-mask-image: linear-gradient(90deg, transparent, #000 7%), linear-gradient(180deg, transparent, #000 12%, #000 84%, transparent);
  -webkit-mask-composite: source-in;
  mask-image: linear-gradient(90deg, transparent, #000 7%), linear-gradient(180deg, transparent, #000 12%, #000 84%, transparent);
  mask-composite: intersect; }
.fv-aurora { position: absolute; width: 50%; aspect-ratio: 1; border-radius: 50%; filter: blur(46px);
  animation: fv-drift 24s ease-in-out infinite alternate; }
.fv-aurora.a1 { left: 0; top: -22%;
  background: radial-gradient(circle, color-mix(in srgb, var(--fv-brand) 26%, transparent), transparent 68%); }
.fv-aurora.a2 { right: 2%; top: -18%; animation-duration: 31s; animation-direction: alternate-reverse;
  background: radial-gradient(circle, color-mix(in srgb, var(--fv-brand-2) 22%, transparent), transparent 68%); }
@keyframes fv-drift { to { transform: translate3d(9%, 16%, 0) scale(1.12); } }
.fv-hero-line { position: absolute; left: 0; bottom: 0; width: 100%; height: 74%; object-fit: cover;
  object-position: right bottom; opacity: .6;
  -webkit-mask-image: linear-gradient(90deg, transparent 8%, #000 52%); mask-image: linear-gradient(90deg, transparent 8%, #000 52%); }
.fv-hero.is-live .fv-aurora { animation: none; }

/* L'illustration de la page : un panneau de verre incliné qui flotte doucement */
.fv-hero-spot { display: grid; place-items: center; transform: perspective(1400px) rotateY(-12deg) rotateX(5deg);
  transform-origin: 70% 50%; }
.fv-hero-spot img { width: min(100%, 360px); height: auto; filter: drop-shadow(0 30px 34px var(--fv-shadow-deep));
  animation: fv-float 7s ease-in-out 1.8s infinite alternate; }
@keyframes fv-float { to { transform: translateY(-10px); } }
@media (max-width: 900px) { .fv-hero-spot { transform: none; } .fv-hero-spot img { width: 230px; } }
@media (max-width: 640px) { .fv-hero-spot { display: none; } }

/* Le titre : le dégradé de la formule balaie le texte une fois, à l'ouverture */
.fv-hero-title em { background-image: linear-gradient(90deg, var(--fv-brand), var(--fv-brand-2) 50%, var(--fv-brand));
  background-size: 200% 100%; animation: fv-sheen 2s cubic-bezier(.2, .7, .2, 1) .25s both; }
@keyframes fv-sheen { from { background-position: 100% 0; } to { background-position: 0 0; } }
.fv-hero.is-live .fv-hero-title em { animation: none; }

/* « En direct » : le point du sur-titre du fil pulse en vert */
.fv-eyebrow.is-live::before { background: var(--fv-up); animation: fv-live 2.4s ease-out infinite; }
@keyframes fv-live { 0% { box-shadow: 0 0 0 0 color-mix(in srgb, var(--fv-up) 55%, transparent); }
  70%, 100% { box-shadow: 0 0 0 7px transparent; } }

/* Changer de page : le contenu arrive en cascade (400 à 600 ms, huit éléments au plus). Une seule fois : Streamlit
   garde les éléments déjà affichés quand on clique sur un bouton de la même page. */
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > * {
  animation: fv-enter .5s cubic-bezier(.2, .7, .2, 1) backwards; }
/* « backwards » et non « both » : une fois finie, l'animation ne laisse aucun transform. Sinon, tout élément fixé à
   l'écran à l'intérieur (le bouton « Se connecter ») se cale sur le bloc animé et glisse sous le bandeau (étape 31). */
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > :nth-child(2) { animation-delay: 40ms; }
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > :nth-child(3) { animation-delay: 80ms; }
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > :nth-child(4) { animation-delay: 120ms; }
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > :nth-child(5) { animation-delay: 160ms; }
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > :nth-child(6) { animation-delay: 200ms; }
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > :nth-child(7) { animation-delay: 240ms; }
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > :nth-child(n+8) { animation-delay: 280ms; }
@keyframes fv-enter { from { opacity: 0; transform: translateY(14px); } }

/* En faisant défiler : les cartes, tableaux et graphiques apparaissent quand ils entrent à l'écran. Seulement là
   où le navigateur sait le faire (sinon, tout reste simplement visible). */
@supports (animation-timeline: view()) {
  .fv-card, .fv-kpis, .fv-tiles, .fv-table-wrap, [class*="st-key-fvchart_"], [class*="st-key-fvbox_"] {
    animation: fv-reveal backwards cubic-bezier(.2, .7, .2, 1); animation-timeline: view();
    animation-range: entry 0% entry 55%; }
}
@keyframes fv-reveal { from { opacity: 0; transform: translateY(22px); } }

/* =============================================================================================
   13. Le monde 3D (guide 30, scene3d.py et static/fv3d/engine.js)
   ============================================================================================= */
/* Le composant qui charge le moteur n'occupe aucune place ; « fvquiet » cache un indicateur de chargement inutile */
.stApp [class*="st-key-fv3d"] { position: absolute !important; width: 1px; height: 1px; overflow: hidden; pointer-events: none; }
.stApp .st-key-fvquiet { display: none; }
/* La toile 3D : fixée derrière tout le contenu, elle apparaît en fondu */
#fv3d { --fv-scene-left: light-dark(rgb(0 0 0 / .06), rgb(0 0 0 / .26));   /* le décor sous le titre */
  --fv-scene-small: light-dark(rgb(0 0 0 / .2), rgb(0 0 0 / .3));
  position: fixed; inset: 0; z-index: 0; pointer-events: none; opacity: 0; transition: opacity 1.1s ease; }
#fv3d.is-on { opacity: 1; }
/* La lisibilité d'abord : le décor est entier dans l'en-tête (--hb : le bas de l'en-tête, mesuré par le moteur),
   discret derrière le contenu (--amb), et il s'efface à gauche, sous le titre. */
#fv3d canvas { display: block; width: 100%; height: 100%;
  -webkit-mask-image: linear-gradient(180deg, #000 0, #000 calc(var(--hb, 60vh) - 6rem), rgb(0 0 0 / var(--amb, .2)) calc(var(--hb, 60vh) + 3rem)),
    linear-gradient(90deg, var(--fv-scene-left) 0, var(--fv-scene-left) 34%, #000 62%);
  -webkit-mask-composite: source-in;
  mask-image: linear-gradient(180deg, #000 0, #000 calc(var(--hb, 60vh) - 6rem), rgb(0 0 0 / var(--amb, .2)) calc(var(--hb, 60vh) + 3rem)),
    linear-gradient(90deg, var(--fv-scene-left) 0, var(--fv-scene-left) 34%, #000 62%);
  mask-composite: intersect; }
@media (max-width: 899px) {  /* une seule colonne : le texte passe devant le décor, plus discret */
  #fv3d canvas { -webkit-mask-image: linear-gradient(180deg, var(--fv-scene-small) 0, var(--fv-scene-small) calc(var(--hb, 60vh) - 4rem), rgb(0 0 0 / var(--amb, .2)) calc(var(--hb, 60vh) + 2rem));
    mask-image: linear-gradient(180deg, var(--fv-scene-small) 0, var(--fv-scene-small) calc(var(--hb, 60vh) - 4rem), rgb(0 0 0 / var(--amb, .2)) calc(var(--hb, 60vh) + 2rem)); }
}
/* Le décor 3D prend la place des illustrations de l'étape 29, gardées pour les navigateurs sans WebGL */
html.fv-3d .fv-hero-art, html.fv-3d .fv-hero-spot, html.fv-3d .fv-hero::before,
html.fv-3d .fv-hero.has-aside::after { display: none; }
html.fv-3d .fv-hero.is-home { min-height: min(64vh, 40rem); }   /* la ville a besoin de place */
html.fv-3d .fv-hero.is-home .fv-hero-dek { max-width: 46ch; }   /* la phrase s'arrête avant la ville */
.fv-3d-caption { display: none; }
html.fv-3d .fv-3d-caption { display: block; max-width: 54ch; margin: 1.1rem 0 0; font-size: .82rem; line-height: 1.55;
  color: var(--fv-muted); }
html.fv-3d .fv-3d-caption::before { content: ""; display: inline-block; width: .5rem; height: .5rem; margin-right: .55rem;
  border-radius: 2px; transform: rotate(45deg) translateY(-1px); background: linear-gradient(135deg, var(--fv-up), var(--fv-brand)); }
@media (hover: none) { .fv-3d-hint { display: none; } }
/* sur le fil, les trois cours se rangent en ligne sous la ville, au lieu de la cacher */
@media (min-width: 900px) {
  html.fv-3d .fv-hero.is-home .fv-hero-aside { align-self: end; grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: .7rem; padding: 0 0 .4rem; transform: perspective(1400px) rotateX(8deg); transform-origin: 50% 100%; }
  html.fv-3d .fv-hero.is-home .fv-float { translate: none; grid-column: auto; padding: .8rem .85rem .75rem; }
  html.fv-3d .fv-hero.is-home .fv-float-value { font-size: 1.15rem; }
  html.fv-3d .fv-hero.is-home .fv-float > img { max-width: 76px; height: 28px; }
}
/* sur les autres pages, les cours passent sous le titre : la droite de l'en-tête est au décor */
@media (min-width: 900px) {
  html.fv-3d .fv-hero.has-aside:not(.is-home) .fv-hero-aside { grid-column: 1; grid-row: 2; max-width: 40rem;
    grid-template-columns: repeat(3, minmax(0, 1fr)); gap: .7rem; padding: 0; transform: none; }
  html.fv-3d .fv-hero.has-aside:not(.is-home) .fv-float { translate: none; grid-column: auto; padding: .8rem .85rem .75rem; }
  html.fv-3d .fv-hero.has-aside:not(.is-home) .fv-float-value { font-size: 1.15rem; }
  html.fv-3d .fv-hero.has-aside:not(.is-home) .fv-float > img { max-width: 76px; height: 28px; }
}
@media (max-width: 899px) { html.fv-3d .fv-hero.is-home { min-height: 0; } }

/* Les cartes d'actualité en relief : la une et les vignettes s'inclinent vers la souris, un reflet suit le
   pointeur (engine.js pose --rx, --ry, --gx, --gy). Souris seulement, et jamais si l'on a demandé moins d'animations. */
@media (hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference) {
  [class*="st-key-fvlead_"], [class*="st-key-fvtile_"] { position: relative;
    transform: perspective(1100px) rotateX(var(--ry, 0deg)) rotateY(var(--rx, 0deg));
    transition: transform .7s cubic-bezier(.2, .7, .2, 1), box-shadow .2s, border-color .2s; }
  [class*="st-key-fvlead_"].is-tilting, [class*="st-key-fvtile_"].is-tilting { transition-duration: .15s, .2s, .2s;
    transform: perspective(1100px) translateY(-3px) rotateX(var(--ry, 0deg)) rotateY(var(--rx, 0deg));
    box-shadow: var(--fv-elev-hover), 0 30px 60px -30px var(--fv-shadow-deep); }
  [class*="st-key-fvlead_"]::after, [class*="st-key-fvtile_"]::after { content: ""; position: absolute; inset: 0;
    z-index: 2; border-radius: inherit; pointer-events: none; opacity: 0; transition: opacity .35s;
    background: radial-gradient(520px circle at var(--gx, 50%) var(--gy, 50%), var(--fv-glare), transparent 42%); }
  .is-tilting::after { opacity: 1; }
}
/* Les photos se « développent » sous le passage du scanner (le motif du décor 3D), une seule fois */
.fv-media { position: relative; }
.fv-media::after { content: ""; position: absolute; inset: 0; pointer-events: none;
  background: linear-gradient(180deg, transparent 44%, color-mix(in srgb, var(--fv-brand) 45%, transparent) 49.4%,
    rgba(255, 255, 255, .75) 50%, transparent 50.6%) 0 100% / 100% 240% no-repeat;
  animation: fv-scanline 1.3s cubic-bezier(.45, 0, .2, 1) .1s both; }
.fv-media > img { animation: fv-develop 1.3s cubic-bezier(.45, 0, .2, 1) .1s backwards; }
@keyframes fv-scanline { from { background-position: 0 100%; } 88% { opacity: 1; } to { background-position: 0 0; opacity: 0; } }
@keyframes fv-develop { from { clip-path: inset(0 0 100% 0); filter: saturate(0) brightness(1.3); } 70% { filter: saturate(.6); } }
/* La une : les mots du titre arrivent l'un après l'autre */
.fv-lead .fv-w { display: inline-block; animation: fv-word .7s cubic-bezier(.2, .7, .2, 1) backwards;
  animation-delay: calc(140ms + var(--i) * 30ms); }
@keyframes fv-word { from { opacity: 0; transform: translateY(.45em); filter: blur(5px); } }
/* Le fil en continu : chaque dépêche se redresse en entrant à l'écran (là où le navigateur sait le faire) */
@supports (animation-timeline: view()) {
  @media (prefers-reduced-motion: no-preference) {
    [class*="st-key-fvcard_"] { transform-origin: 50% 0; animation: fv-tilt-in backwards cubic-bezier(.2, .7, .2, 1);
      animation-timeline: view(); animation-range: entry 0% entry 75%; }
  }
}
@keyframes fv-tilt-in { from { opacity: 0; transform: perspective(900px) rotateX(-24deg) translateY(28px) scale(.97); } }

/* =============================================================================================
   14. Finitions « site de studio » (guide 31) : plus épuré, plus de relief, toujours lisible
   ============================================================================================= */
/* La barre du haut flotte : une pilule de verre détachée des bords, comme sur les sites primés */
@media (min-width: 900px) {
  header[data-testid="stHeader"] { top: .6rem; left: max(.75rem, calc((100% - 1290px) / 2));
    right: max(.75rem, calc((100% - 1290px) / 2)); width: auto; border: 1px solid var(--fv-line); border-radius: 18px;
    background: color-mix(in srgb, var(--fv-surface) 68%, transparent);
    box-shadow: inset 0 1px 0 var(--fv-hi), 0 18px 40px -26px var(--fv-shadow-deep); }
  .st-key-fvaccount { top: 1.22rem; right: calc(max(.75rem, (100% - 1290px) / 2) + 3.3rem); }
  [data-testid="stMainBlockContainer"] { padding-top: 5.6rem; }
}
/* La barre de lecture : un trait de couleur en haut de l'écran, qui avance avec le défilement */
.stApp { timeline-scope: --fv-page; }
[data-testid="stMain"], [data-testid="stAppScrollToBottomContainer"] { scroll-timeline: --fv-page block; }
.fv-progress { display: none; }
@supports (animation-timeline: scroll()) {
  .fv-progress { display: block; position: fixed; top: 0; left: 0; right: 0; z-index: 1000000; height: 2px;
    pointer-events: none; transform-origin: 0 50%; background: linear-gradient(90deg, var(--fv-brand), var(--fv-brand-2), var(--fv-up));
    animation: fv-progress linear both; animation-timeline: --fv-page; }
}
@keyframes fv-progress { from { transform: scaleX(0); } to { transform: scaleX(1); } }

/* Le bandeau des cours : un simple filet, sans boîte ; un voile de verre garde ses chiffres lisibles devant le décor 3D */
.fv-tape { margin: -1rem 0 1.4rem; border: 0; border-block: 1px solid var(--fv-line); border-radius: 0;
  background: color-mix(in srgb, var(--fv-bg) 86%, transparent); box-shadow: none;
  -webkit-backdrop-filter: blur(12px); backdrop-filter: blur(12px); }
.fv-tape-label { border-right: 0; padding-left: 0; }

/* Les places boursières : une ligne de texte discrète, plus de pastilles */
.stApp .fv-sessions { gap: .25rem 1.1rem; }
.stApp .fv-sessions li { padding: 0; border: 0; background: none; font-size: .78rem; }

/* L'en-tête : les mots du titre montent l'un après l'autre derrière un cache (pas sur le fil, redessiné chaque
   minute) ; la fin du titre arrive en dernier, d'un bloc */
.fv-hero-title .fv-hw { display: inline-block; overflow: hidden; vertical-align: top; padding-bottom: .08em; margin-bottom: -.08em; }
.fv-hero-title .fv-hw > span { display: inline-block; animation: fv-word-up .8s cubic-bezier(.2, .8, .2, 1) backwards;
  animation-delay: calc(80ms + var(--i) * 55ms); }
.fv-hero-title em.fv-hw-em { animation: fv-word-up .9s cubic-bezier(.2, .8, .2, 1) backwards, fv-sheen 2s cubic-bezier(.2, .7, .2, 1) .5s backwards;
  animation-delay: calc(140ms + var(--n) * 55ms), .5s; }
@keyframes fv-word-up { from { transform: translateY(105%); opacity: 0; } }

/* Les titres de section, façon magazine : un filet qui file jusqu'au bord */
.fv-section { align-items: center; margin-top: 2.8rem; }
.fv-section h2 { font-size: 1.42rem !important; letter-spacing: -.025em; }
.fv-section h2::before { width: 6px; height: 6px; border-radius: 50%; }
.fv-section::after { content: ""; order: 3; flex: 1 1 4rem; height: 1px; min-width: 2rem;
  background: linear-gradient(90deg, var(--fv-line-strong), transparent); }
.fv-section small { order: 2; }

/* Les cartes : des angles plus doux et, devant le décor 3D, du verre dépoli (ordinateur seulement : le flou coûte cher
   sur un téléphone) */
.stApp { --card-radius: 18px; }
@media (min-width: 900px) {
  html.fv-3d .fv-card, html.fv-3d [class*="st-key-fvpanel_"], html.fv-3d [class*="st-key-fvlead_"],
  html.fv-3d [class*="st-key-fvtile_"], html.fv-3d [class*="st-key-fvbox_"], html.fv-3d [class*="st-key-fvchart_"],
  html.fv-3d [class*="st-key-fvset_"], html.fv-3d .fv-kpi, html.fv-3d .fv-table-wrap {
    background: color-mix(in srgb, var(--card-bg) 88%, transparent);
    -webkit-backdrop-filter: blur(18px) saturate(140%); backdrop-filter: blur(18px) saturate(140%); }
}

/* Les onglets (« Se connecter », « Créer un compte »…) : l'onglet ouvert au bleu lisible de la marque (le bleu de
   Streamlit n'atteint que 4,2:1 sur le fond sombre) */
.stApp [role="tab"][aria-selected="true"] p { color: var(--fv-brand); }

/* L'assistant : un panneau de conversation, la saisie juste en dessous */
.st-key-fvchat { gap: .9rem !important; padding: 1.1rem; border: 1px solid var(--fv-line); border-radius: 22px;
  background: color-mix(in srgb, var(--fv-surface) 80%, transparent); -webkit-backdrop-filter: blur(16px); backdrop-filter: blur(16px); }
.st-key-fvchatlog { gap: .8rem !important; }
.st-key-fvchatlog [data-testid="stChatMessage"] { scroll-margin-top: 6.5rem; }   /* sous la barre du haut */
.st-key-fvchatlog [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarCustom"]) { margin-left: auto; max-width: 85%;
  flex-direction: row-reverse; text-align: right; }
.st-key-fvchat [data-testid="stChatInput"] { margin-top: .2rem; }
.st-key-fvchatbar { margin-top: .4rem; }
@media (max-width: 640px) { .st-key-fvchat { padding: .7rem; border-radius: 18px; }
  .st-key-fvchatlog [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarCustom"]) { max-width: 100%; } }

/* Le bouton principal : un reflet passe au survol */
.stApp button[kind="primary"], .stApp [data-testid="stBaseButton-primary"] { position: relative; overflow: hidden; }
.stApp [data-testid="stBaseButton-primary"]::after { content: ""; position: absolute; inset: 0; pointer-events: none;
  background: linear-gradient(110deg, transparent 30%, rgba(255, 255, 255, .28) 50%, transparent 70%);
  transform: translateX(-120%); transition: transform .7s cubic-bezier(.2, .7, .2, 1); }
.stApp [data-testid="stBaseButton-primary"]:hover::after { transform: translateX(120%); }

/* L'arrivée sur le site : le logo, le nom, un trait qui se remplit, puis le rideau se lève (1,6 s, une fois par
   visite : l'élément reste en place quand on change de page). Jamais si l'on a demandé moins d'animations. */
.fv-intro { position: fixed; inset: 0; z-index: 1000001; display: grid; place-items: center; pointer-events: none;
  background: var(--fv-bg); animation: fv-curtain .6s cubic-bezier(.75, 0, .2, 1) 1.05s forwards; }
.fv-intro-inner { display: grid; justify-items: center; gap: 1rem; animation: fv-intro-in .5s cubic-bezier(.2, .8, .2, 1) backwards; }
.fv-intro img { width: 64px; height: 64px; border-radius: 18px; box-shadow: 0 20px 50px -14px rgba(36, 81, 222, .7); }
.fv-intro-word { font: 700 1.6rem/1 var(--fv-sans); letter-spacing: -.03em; color: var(--fv-text); }
.fv-intro-word em { font-style: normal; color: var(--fv-brand); }
.fv-intro-by { font-size: .85rem; letter-spacing: .02em; color: var(--fv-muted); animation: fv-intro-in .5s cubic-bezier(.2, .8, .2, 1) .25s backwards; }
/* Le badge « Créé par un étudiant » de l'accueil */
.fv-credit { display: inline-flex; align-items: center; gap: .55rem; margin-top: 1.1rem; padding: .3rem .85rem .3rem .3rem;
  border: 1px solid var(--fv-line-strong); border-radius: 999px; font-size: .84rem; color: var(--fv-muted) !important;
  text-decoration: none !important; background: color-mix(in srgb, var(--fv-surface) 82%, transparent);
  -webkit-backdrop-filter: blur(10px); backdrop-filter: blur(10px); transition: border-color .2s, transform .2s; }
.fv-credit b { font-weight: 600; color: var(--fv-text); }
.fv-credit:hover { border-color: var(--fv-brand); transform: translateY(-1px); }
.fv-credit-avatar { display: grid; place-items: center; width: 1.7rem; height: 1.7rem; border-radius: 50%;
  font-size: .68rem; font-weight: 700; color: #fff; background: linear-gradient(135deg, var(--blue-600), var(--violet-600)); }
@media (pointer: coarse) { .fv-credit { min-height: 44px; } }
.fv-intro-line { display: block; width: 9rem; height: 2px; border-radius: 2px; background: var(--fv-line); overflow: hidden; }
.fv-intro-line::after { content: ""; display: block; height: 100%; transform-origin: 0 50%;
  background: linear-gradient(90deg, var(--fv-brand), var(--fv-up)); animation: fv-load .95s cubic-bezier(.6, 0, .2, 1) forwards; }
@keyframes fv-curtain { to { transform: translateY(-100%); visibility: hidden; } }
@keyframes fv-intro-in { from { opacity: 0; transform: translateY(12px) scale(.96); } }
@keyframes fv-load { from { transform: scaleX(0); } to { transform: scaleX(1); } }

/* Le pied de page : la signature, la marque en très grand, les rubriques en colonnes */
.fv-footer { display: block; margin: 5rem 0 0; padding: 2.4rem 0 0; border-top: 1px solid var(--fv-line); }
.fv-footer-top { display: grid; grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); gap: 2rem 3rem; align-items: start; }
.fv-footer-links { display: grid; grid-template-columns: repeat(2, minmax(0, max-content)); gap: .5rem 2.5rem;
  justify-content: end; }
.fv-footer-author { margin: 1.1rem 0 0; font-size: .92rem; color: var(--fv-muted); }
.fv-footer-author strong { color: var(--fv-text); font-weight: 600; }
.fv-footer-giant { margin: 2.2rem 0 0; font: 800 clamp(4.2rem, 15.5vw, 13.5rem)/.8 var(--fv-sans); letter-spacing: -.065em;
  text-align: center; white-space: nowrap; user-select: none;
  background: linear-gradient(180deg, color-mix(in srgb, var(--fv-text) 16%, transparent), transparent 85%);
  -webkit-background-clip: text; background-clip: text; color: transparent; }
.fv-footer-bottom { display: flex; flex-wrap: wrap; justify-content: space-between; gap: .6rem 2rem; margin-top: 1rem;
  padding-top: 1rem; border-top: 1px solid var(--fv-line); }
.fv-footer-note { margin: 0; max-width: 80ch; }
.fv-footer-top-link { font-size: .8rem; font-weight: 600; color: var(--fv-brand) !important; text-decoration: none !important; white-space: nowrap; }
.fv-footer-legal { display: flex; flex-wrap: wrap; gap: .2rem 1.4rem; margin-top: .7rem; }
.fv-footer-legal a { font-size: .76rem; color: var(--fv-muted) !important; text-decoration: none !important; }
.fv-footer-legal a:hover { color: var(--fv-brand) !important; text-decoration: underline !important; }
@media (max-width: 640px) { .fv-footer-top { grid-template-columns: 1fr; } .fv-footer-links { justify-content: start; } }

/* La page « À propos » */
.fv-about-card { display: grid; grid-template-columns: auto minmax(0, 1fr); gap: 1.2rem 1.4rem; align-items: center; }
.fv-about-avatar { display: grid; place-items: center; width: 72px; height: 72px; border-radius: 22px;
  font: 700 1.5rem/1 var(--fv-sans); color: #fff; background: linear-gradient(135deg, var(--blue-600), var(--violet-600));
  box-shadow: 0 18px 40px -16px rgba(36, 81, 222, .7); }
.fv-about-card h3 { margin: 0 !important; padding: 0 !important; font: 700 1.35rem/1.2 var(--fv-sans) !important; }
.fv-about-card p { margin: .3rem 0 0; color: var(--fv-muted); }
.fv-bento { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: .9rem; margin-top: 1rem; }
.fv-bento > div { padding: 1.2rem 1.25rem; border: 1px solid var(--card-border); border-radius: var(--card-radius);
  background: var(--card-bg); box-shadow: var(--card-shadow); }
.fv-bento > .is-wide { grid-column: span 2; }
.fv-bento b { display: block; font: 700 2rem/1.05 var(--fv-sans); letter-spacing: -.03em; color: var(--fv-text); }
.fv-bento b em { font-style: normal; }
.fv-bento span { display: block; margin-top: .35rem; font-size: .88rem; line-height: 1.5; color: var(--fv-muted); }
.fv-stack { display: flex; flex-wrap: wrap; gap: .5rem; margin: .8rem 0 0; padding: 0; list-style: none; }
.stApp .fv-stack li { margin: 0; padding: .35rem .8rem; border: 1px solid var(--fv-line-strong); border-radius: 999px;
  font-size: .82rem; font-weight: 500; color: var(--fv-text); background: var(--fv-surface); }
@media (max-width: 900px) { .fv-bento { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 520px) { .fv-bento { gap: .6rem; } .fv-bento > div { padding: .9rem 1rem; } .fv-bento b { font-size: 1.6rem; } }

/* =============================================================================================
   15. Étape 32 : le récit de la séance (accueil), les cours en rouleaux, une typographie de presse
   ============================================================================================= */
/* Les titres en Schibsted Grotesk, une linéale dessinée pour un groupe de presse : serrée, nette, faite pour l'info */
.stApp { --fv-display: "Schibsted Grotesk", "IBM Plex Sans", system-ui, sans-serif; }
.fv-hero-title, .fv-story-title, .fv-section h2, .fv-box-title, .fv-about-card h3, .fv-bento b, .fv-footer-giant,
.fv-intro-word, .fv-kpi-value { font-family: var(--fv-display) !important; }
.fv-hero-title { letter-spacing: -.035em; }

/* Moins de tics « gabarit » : la rubrique est déjà soulignée dans le menu (plus de sur-titre en capitales), la fin du
   titre n'est plus en dégradé, les cartes ne surgissent plus une à une, les sections n'ont plus de puce */
.fv-hero .fv-eyebrow { display: none; }
.fv-hero-title em { background: none !important; color: inherit !important; -webkit-text-fill-color: currentColor; }
.fv-hero-title em:not(.fv-hw-em) { animation: none; }
.fv-hero-title em.fv-hw-em { animation: fv-word-up .9s cubic-bezier(.2, .8, .2, 1) backwards;
  animation-delay: calc(140ms + var(--n) * 55ms); }
.fv-section h2::before { display: none; }
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > * { animation: none; }
@supports (animation-timeline: view()) {
  .fv-card, .fv-kpis, .fv-tiles, .fv-table-wrap, [class*="st-key-fvchart_"], [class*="st-key-fvbox_"],
  [class*="st-key-fvcard_"] { animation: none; }
}

/* Le récit de la séance : une section haute de plusieurs écrans, sa scène reste collée en haut (position: sticky) ;
   le défilement choisit le chapitre (motion.js), le décor 3D le suit (engine.js) */
.fv-story { position: relative; height: calc(var(--chapters, 4) * 80vh + 30vh); margin-top: -1rem; }
.fv-story-stage { position: sticky; top: 5.4rem; height: calc(100vh - 6.4rem); min-height: 30rem; display: grid;
  grid-template-rows: minmax(0, 1fr) auto; }
.fv-story-chapters { position: relative; align-self: center; width: min(100%, 36rem); min-height: 25rem; }
.fv-ch { position: absolute; inset: 0 auto auto 0; width: 100%; opacity: 0; visibility: hidden; transform: translateY(26px);
  transition: opacity .45s cubic-bezier(.2, .8, .2, 1), transform .7s cubic-bezier(.2, .8, .2, 1), visibility 0s .45s; }
.fv-ch.is-active { opacity: 1; visibility: visible; transform: none; transition-delay: .1s, .1s, 0s; }
.fv-ch-kicker { margin: 0; font-size: 1rem; font-weight: 600; color: var(--fv-brand); }
.fv-story-title { margin: .7rem 0 0 !important; padding: 0 !important; font-weight: 700 !important;
  font-size: clamp(2.4rem, 4.8vw, 4.3rem) !important; line-height: 1.02 !important; letter-spacing: -.045em;
  color: var(--fv-text); text-wrap: balance; }
.fv-move { white-space: nowrap; font-variant-numeric: proportional-nums; }   /* en chiffres tabulaires, la virgule prend la largeur d'un chiffre */
.fv-move.is-up { color: var(--fv-up); }
.fv-move.is-down { color: var(--fv-down); }
.fv-story-headline { display: block; font: 600 .74em/1.12 var(--fv-serif); letter-spacing: -.012em; }
.fv-ch-text { margin: 1.1rem 0 0; max-width: 32rem; font-size: 1.12rem; line-height: 1.6; color: var(--fv-muted); }
.fv-story .fv-sessions { margin-top: 1.3rem; }
.fv-story-cta { display: inline-flex; align-items: center; min-height: 2.9rem; margin-top: 1.5rem; padding: 0 1.3rem;
  border-radius: 12px; background: var(--btn-primary-bg); box-shadow: var(--btn-primary-glow); font-weight: 600;
  color: #fff !important; text-decoration: none !important; }
.fv-story-rail { display: flex; gap: .75rem; width: min(100%, 36rem); margin: 0 0 1.4rem; padding: 0; list-style: none; }
.stApp .fv-story-rail li { flex: 1; display: grid; gap: .35rem; margin: 0; }
.fv-story-rail button { all: unset; box-sizing: border-box; min-height: 2.2rem; cursor: pointer; font-size: .86rem;
  font-weight: 600; color: var(--fv-muted); }
.fv-story-rail button:focus-visible { outline: 2px solid var(--fv-brand); outline-offset: 3px; border-radius: 4px; }
.fv-story-rail li.is-active button, .fv-story-rail button:hover { color: var(--fv-text); }
.fv-story-rail i { position: relative; display: block; height: 3px; border-radius: 3px; overflow: hidden; background: var(--fv-line-strong); }
.fv-story-rail i::after { content: ""; position: absolute; inset: 0; transform-origin: 0 50%;
  transform: scaleX(var(--fill, 0)); background: var(--fv-brand); }
.fv-story-stage .fv-credit { position: absolute; right: 0; bottom: 1.4rem; margin: 0; }
/* Sans le chef d'orchestre (JavaScript absent) : les chapitres se lisent l'un sous l'autre */
html:not(.fv-story-on) .fv-story { height: auto; }
html:not(.fv-story-on) .fv-story-stage { position: static; height: auto; min-height: 0; }
html:not(.fv-story-on) .fv-story-chapters { min-height: 0; }
html:not(.fv-story-on) .fv-ch { position: static; opacity: 1; visibility: visible; transform: none; margin-bottom: 3rem; }
html:not(.fv-story-on) .fv-story-rail { display: none; }
@media (max-width: 760px) {
  .fv-story { height: calc(var(--chapters, 4) * 70vh + 30vh); }
  .fv-story-stage { top: 4.2rem; height: calc(100svh - 4.8rem); min-height: 0; }
  .fv-story-chapters { align-self: start; min-height: 27rem; padding-top: 1.5rem; }
  .fv-story-title { font-size: clamp(2.1rem, 9.5vw, 2.8rem) !important; }
  .fv-ch-text { font-size: 1rem; }
  .fv-story-stage .fv-credit { display: none; }
  .fv-story-rail { gap: .5rem; margin-bottom: .8rem; }
  .fv-story-rail button { font-size: .78rem; min-height: 44px; }
}
@media (pointer: coarse) { .fv-story-cta { min-height: 44px; } }

/* Le choix de la place racontée (France, Canada, États-Unis) : une ligne discrète au-dessus du récit, à gauche comme
   le texte. Sa hauteur est réservée : la page ne saute pas quand le sélecteur arrive. */
.stApp .st-key-fvplace { flex-wrap: nowrap; align-items: center; gap: .6rem; min-height: 2.6rem; margin: -.2rem 0 -.4rem; }
.fv-place-label { font-size: .86rem; font-weight: 600; color: var(--fv-muted); white-space: nowrap; }
.stApp .st-key-fvplace [role="radiogroup"]:has(> [data-variant="segmented_control"]) { flex-wrap: nowrap; }
.stApp .st-key-fvplace [data-variant="segmented_control"] { min-height: 2rem; padding: 0 .7rem; }
.stApp .st-key-fvplace [data-variant="segmented_control"] p { font-size: .84rem; white-space: nowrap; }
/* En attendant les cours d'une place jamais ouverte : le récit garde sa hauteur */
.fv-story-wait { height: calc(4 * 80vh + 30vh); margin-top: -1rem; }
.fv-story-wait p { position: sticky; top: 40vh; margin: 0; padding-top: 4rem; font-size: 1rem; color: var(--fv-muted);
  animation: fv-wait 1.6s ease-in-out infinite alternate; }
@keyframes fv-wait { from { opacity: .45; } }
@media (max-width: 760px) {
  .fv-story-wait { height: calc(4 * 70vh + 30vh); }
  .stApp .st-key-fvplace { gap: .45rem; margin-bottom: .6rem; }
  .stApp .st-key-fvplace [data-variant="segmented_control"] { padding: 0 .5rem; }
}
@media (prefers-reduced-motion: reduce) { .fv-story-wait p { animation: none; } }
/* Dans les horloges du récit, la place racontée ressort */
.fv-sessions li.is-current b { font-weight: 800; text-decoration: underline; text-decoration-color: var(--fv-brand);
  text-decoration-thickness: 2px; text-underline-offset: 4px; }

/* Les cours en rouleaux (motion.js) : chaque chiffre est une colonne 0-9 qui défile jusqu'à sa valeur */
.fv-odo-run { white-space: nowrap; }
.fv-odo-d { position: relative; display: inline-block; height: 1em; overflow: hidden; vertical-align: -.1em; line-height: 1em; }
.fv-odo-ghost { visibility: hidden; }   /* le chiffre final, invisible : il donne sa largeur à la colonne */
.fv-odo-strip { position: absolute; left: 0; top: 0; display: block; }
.fv-odo-strip > span { display: block; height: 1em; line-height: 1em; }

/* Sur écran tactile, chaque bouton fait au moins 44 px de haut : on vise sans zoomer */
@media (pointer: coarse) {
  .stApp button, .stApp a[data-testid^="stBaseLinkButton"], .stApp [data-testid="stPopoverButton"],
  [data-testid="stSidebarNavLink"], [data-testid="stLogoLink"], [data-testid="stTextInputRootElement"],
  [data-testid="stNumberInputContainer"] { min-height: 44px; }
  [data-testid="stMainMenuButton"], [data-testid="stExpandSidebarButton"], [data-testid="stBaseButton-headerNoPadding"],
  [data-testid="stBaseButton-elementToolbar"], [data-testid="stNumberInputStepDown"], [data-testid="stNumberInputStepUp"],
  [data-testid="stChatInputSubmitButton"] { min-width: 44px; min-height: 44px; }
  [data-testid="stTooltipHoverTarget"] { padding: .7rem; margin: -.7rem; }  /* la bulle d'aide « ? » : zone élargie */
  .fv-footer-links a, .fv-footer-top-link, .fv-footer-legal a { display: inline-flex; align-items: center; min-height: 44px; }
  .stApp [role="tab"] { min-height: 44px; }
  .fv-headline a { padding-block: .9rem; }  /* zone de toucher agrandie, sans rien déplacer (lien en ligne) */
  ul[class^="fv-"] li > a { display: inline-flex; align-items: center; min-height: 44px; }  /* listes de dépêches */
  [data-testid="stPageLink-NavLink"] { min-height: 44px; }
}
/* Les commandes propres au site, sur téléphone (écran tactile ou étroit) : 44 px de haut aussi */
@media (pointer: coarse), (max-width: 640px) {
  .stApp .st-key-fvplace { min-height: 44px; }
  .stApp .st-key-fvplace [data-variant="segmented_control"] { min-height: 44px; }   /* France, Canada, États-Unis */
  .fv-table a.fv-coin { min-height: 44px; }   /* une cryptomonnaie : la ligne entière est le lien (crypto.py) */
  .fv-table td:has(> a.fv-coin) { padding-block: 0; }   /* la ligne ne grossit presque pas : le lien prend la place du remplissage */
}
/* Le bandeau des cours : chaque cours est un lien. Le doigt en demande 44 px de haut ; le bandeau ne grossit pas : le
   remplissage du lien est annulé par une marge négative, et le bandeau laisse déborder cette zone de toucher
   (le masque du dégradé coupe le dessin, jamais le toucher ; vers les côtés, le bandeau coupe toujours). */
@media (pointer: coarse) {
  .fv-tape, .fv-tape-window { overflow-x: clip; overflow-y: visible; }
  .fv-tape-label { border-radius: 12px 0 0 12px; }   /* le bandeau ne coupe plus les coins : le libellé les arrondit */
  a.fv-tick { box-sizing: border-box; min-height: 44px; padding-block: 14px; margin-block: -14px; }
}
.stApp button, .stApp a[href], .stApp [role="tab"], .stApp summary { cursor: pointer; touch-action: manipulation; }

/* ==== 16. Les maquettes (guide 33) ===============================================================================
   Un objet 3D par page, posé dans l'en-tête (et la ville du CAC 40 dans le récit de l'accueil), fait de la matière du
   site : verre sombre, arêtes de lumière, données en lumière. Le moteur (static/fv3d/vitrines.js) dessine dans la toile
   de chaque emplacement ; le décor plein écran recule au rang d'ambiance. */
.fv-obj-wrap { margin: 0; }
.fv-obj { position: relative; width: 100%; aspect-ratio: 5 / 4; touch-action: pan-y; user-select: none;
  -webkit-user-select: none; }
html.fv-obj-on .fv-obj { cursor: grab; }
html.fv-obj-on .fv-obj.is-grabbing { cursor: grabbing; }
.fv-obj-canvas { position: absolute; inset: 0; display: block; width: 100%; height: 100%;
  /* la toile a le fond de la page ; ses bords s'y fondent */
  -webkit-mask-image: linear-gradient(90deg, transparent, #000 8%, #000 92%, transparent),
    linear-gradient(180deg, transparent, #000 7%, #000 93%, transparent);
  -webkit-mask-composite: source-in;
  mask-image: linear-gradient(90deg, transparent, #000 8%, #000 92%, transparent),
    linear-gradient(180deg, transparent, #000 7%, #000 93%, transparent);
  mask-composite: intersect; }
.fv-obj-fallback { position: absolute; inset: 8% 10%; width: 80%; height: 84%; object-fit: contain;
  filter: drop-shadow(0 30px 34px var(--fv-shadow-deep)); }
html.fv-obj-on .fv-obj-fallback { display: none; }
html.fv-obj-on .fv-obj.is-fallback .fv-obj-fallback { display: block; }   /* plus de contexte WebGL : l'illustration */
html.fv-obj-on .fv-obj.is-fallback { cursor: auto; }
.fv-obj-wrap figcaption { max-width: 34rem; margin: .2rem auto 0; font-size: .86rem; line-height: 1.5; text-align: center;
  color: light-dark(#475165, var(--night-300)); }  /* posée sur le décor 3D : un cran plus foncée en clair (ink-500 et 20 % d'ink-900) */
/* le nom et le chiffre de ce que l'on survole, et les étiquettes posées sur la maquette */
.fv-obj-tip, .fv-obj-label { position: absolute; z-index: 2; pointer-events: none; white-space: nowrap;
  padding: .3rem .65rem; border: 1px solid var(--fv-line-strong); border-radius: 999px;
  background: color-mix(in srgb, var(--fv-surface) 88%, transparent); backdrop-filter: blur(8px);
  box-shadow: 0 10px 24px -12px var(--fv-shadow-deep); font: 600 .82rem/1.3 var(--fv-sans); color: var(--fv-text); }
.fv-obj-tip { transform: translate(-50%, calc(-100% - 14px)); opacity: 0; transition: opacity .15s ease;
  border-radius: 12px; text-align: center; }
.fv-obj-tip b { display: block; font-weight: 600; }
.fv-obj-tip small { display: block; margin-top: .1rem; font-size: .74rem; font-weight: 500; color: var(--fv-brand); }
html.fv-obj-on .fv-obj.is-pointing { cursor: pointer; }   /* ce que vise le pointeur fait quelque chose au clic */
/* l'élément de la page qu'une maquette vient de montrer (une tuile de cours, une ligne du classement) brille un instant */
.fv-flash { animation: fv-flash 1.8s cubic-bezier(.2, .8, .2, 1); }
@keyframes fv-flash {
  0%, 35% { box-shadow: 0 0 0 2px var(--fv-brand), 0 0 34px color-mix(in srgb, var(--fv-brand) 45%, transparent);
    background-color: color-mix(in srgb, var(--fv-brand) 14%, transparent); }
  100% { box-shadow: none; }
}
.fv-obj-tip.is-on { opacity: 1; }
.fv-obj-label { transform: translate(-50%, -100%); transition: opacity .3s ease; }
.fv-obj-label[data-tone="up"] { border-color: color-mix(in srgb, var(--fv-up) 60%, transparent); }
.fv-obj-label[data-tone="down"] { border-color: color-mix(in srgb, var(--fv-down) 60%, transparent); }
/* l'en-tête : le texte à gauche, la maquette à droite ; les tuiles de cours passent sous le titre */
.fv-hero.has-obj { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); grid-template-areas: "copy obj" "tiles obj";
  align-items: center; padding-bottom: .6rem; }
.fv-hero.has-obj .fv-hero-copy { grid-area: copy; align-self: end; }
.fv-hero.has-obj .fv-hero-obj { grid-area: obj; align-self: center; margin: -1.5rem -1rem -1rem 0; }
.fv-hero.has-obj .fv-hero-aside { grid-area: tiles; align-self: start; grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: .7rem; padding: 0; transform: none; max-width: 40rem; }
.fv-hero.has-obj .fv-float { translate: none; grid-column: auto; padding: .8rem .85rem .75rem; }
.fv-hero.has-obj .fv-float-value { font-size: 1.15rem; }
.fv-hero.has-obj .fv-float > img { max-width: 76px; height: 28px; }
.fv-hero.has-obj::after { display: none; }
@media (max-width: 900px) {
  .fv-hero.has-obj { grid-template-columns: minmax(0, 1fr); grid-template-areas: "copy" "obj" "tiles"; }
  .fv-hero.has-obj .fv-hero-obj { margin: 0 auto; width: min(100%, 26rem); }
}
/* le récit de l'accueil : les chapitres à gauche, la maquette du CAC 40 à droite, sa caméra suit le chapitre */
.fv-story.has-obj .fv-story-stage { grid-template-columns: minmax(0, 34rem) minmax(0, 1fr); column-gap: 1.5rem;
  grid-template-areas: "ch obj" "rail obj"; }
.fv-story.has-obj .fv-story-chapters { grid-area: ch; }
.fv-story.has-obj .fv-story-rail { grid-area: rail; }
.fv-story-obj { grid-area: obj; align-self: center; min-height: 0; height: 100%; display: grid; align-items: center; }
.fv-story-obj .fv-obj { aspect-ratio: auto; height: min(100%, 44rem); }
@media (max-width: 760px) {
  .fv-story.has-obj .fv-story-stage { grid-template-columns: minmax(0, 1fr); grid-template-rows: auto minmax(0, 1fr) auto;
    grid-template-areas: "ch" "obj" "rail"; }
  .fv-story.has-obj .fv-story-chapters { min-height: 17.5rem; }
  .fv-story.has-obj .fv-ch-text { font-size: .95rem; }
  .fv-story.has-obj .fv-sessions { display: none; }
}
html:not(.fv-story-on) .fv-story-obj { display: none; }
/* le décor plein écran n'est plus qu'une ambiance : les objets sont dans la page */
#fv3d.is-on { opacity: .55; }

@media (prefers-reduced-motion: reduce) {
  .fv-tape-window { overflow-x: auto; mask-image: none; }
  .fv-tape-track, .fv-tape-label::before, .fv-sk, .fv-hero-copy > *, [class*="st-key-fvlead_"],
  [class*="st-key-fvtile_"], [class*="st-key-fvcard_"], .fv-aurora, .fv-hero-spot img, .fv-hero-title em,
  .fv-eyebrow.is-live::before, [data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > *,
  .fv-card, .fv-kpis, .fv-tiles, .fv-table-wrap, [class*="st-key-fvchart_"], [class*="st-key-fvbox_"],
  .fv-media::after, .fv-media > img, .fv-lead .fv-w, .fv-hero-title .fv-hw > span, .fv-hero-title em.fv-hw-em { animation: none; }
  .fv-intro { display: none; }
  .fv-media::after { display: none; }
  .fv-ch { transition: none; }
  .fv-obj-tip, .fv-obj-label { transition: none; }
  .fv-flash { animation: none; outline: 2px solid var(--fv-brand); }
}
/* ==== L'affiche de l'accueil (guide 41) =============================================================================
   Un aplat bleu sur toute la largeur de l'écran, le nom en Archivo très large qui monte une fois, la séance dessous. */
@font-face { font-family: "Archivo"; src: url("app/static/fonts/archivo-latin-variable.woff2") format("woff2");
  font-weight: 500 900; font-stretch: 62% 125%; font-display: swap; }
.fv-poster { --poster: #1534ff; position: relative; width: 100vw; margin: -45px calc(50% - 50vw) -2rem;   /* jusqu'en haut de l'écran, sous la barre flottante */
  padding: 5.6rem 0 9rem; color: #fff; overflow: hidden; font-family: "Inter", var(--fv-sans);
  /* le bleu se fond dans la page sur ses derniers 9 rem : pas de bord net, en clair comme en sombre */
  background: linear-gradient(180deg, var(--poster) 0, var(--poster) calc(100% - 11rem), var(--fv-bg) 100%); }
[data-testid="stMain"] { overflow-x: clip; }   /* l'affiche déborde exprès du conteneur : pas de défilement latéral */
.fv-poster-mast { margin: 0; padding: 0 2vw; font-family: "Inter", sans-serif !important; font-weight: 900 !important;
  font-stretch: 125%; font-size: 19.2vw !important; line-height: .8 !important; letter-spacing: -.06em; color: #fff !important;
  white-space: nowrap; overflow: hidden; }
.fv-poster-mast span { display: inline-block; transform: translateY(105%); animation: fv-poster-up .9s cubic-bezier(.2, .9, .1, 1) .05s forwards; }
.fv-poster-mast span + span { animation-delay: .13s; }
@keyframes fv-poster-up { to { transform: none; } }
.fv-poster-sum { margin: 1.4rem 2vw 0 !important; padding: 0 0 1rem; border-bottom: 2px solid rgb(255 255 255 / .35);
  font-size: clamp(1rem, 1.35vw, 1.3rem) !important; font-weight: 500; color: #fff !important; }
.fv-poster-sum b { font-weight: 700; margin-right: .4rem; }
.fv-poster-row { display: grid; grid-template-columns: 1.3fr 1fr 1fr 1fr; margin: 0 2vw; }
.fv-poster-cell { display: block; padding: 1.3rem 1.4rem 1.2rem; border-right: 2px solid rgb(255 255 255 / .22);
  color: #fff !important; text-decoration: none !important; transition: background .2s; }
.fv-poster-cell:last-child { border-right: 0; }
a.fv-poster-cell:hover, a.fv-poster-cell:focus-visible { background: rgb(255 255 255 / .08); }
.fv-poster-label { display: block; font-size: .92rem; font-weight: 500; font-stretch: 85%; opacity: .85; }
.fv-poster-value { display: block; margin-top: .3rem; font-size: clamp(2.6rem, 5.4vw, 5.6rem); line-height: 1;
  font-weight: 800; font-stretch: 72%; letter-spacing: -.02em; font-variant-numeric: tabular-nums; }
.fv-poster-chg { display: inline-block; margin-top: .55rem; padding: .15rem .6rem; border-radius: 6px; font-weight: 700;
  font-size: 1.15rem; background: #fff; color: var(--poster); }
.fv-poster-chg.is-down { background: #ff3b4e; color: #fff; }
.fv-poster-spark { display: block; width: 100%; height: 56px; margin-top: .9rem; }
.fv-poster-cell.is-lead strong { display: block; margin-top: .5rem; font-size: clamp(1.25rem, 1.9vw, 1.9rem); line-height: 1.18;
  font-weight: 650; letter-spacing: -.01em; }
.fv-poster-cell.is-lead em { display: block; margin-top: .8rem; font-style: normal; font-size: .95rem; opacity: .85; }
@media (max-width: 900px) {
  .fv-poster-mast { font-size: 17.6vw !important; padding: 0 3vw; }
  .fv-poster-row { grid-template-columns: 1fr 1fr; }
  .fv-poster-cell { border-right: 0; border-bottom: 2px solid rgb(255 255 255 / .22); padding: 1rem .9rem; }
  .fv-poster-cell.is-lead { grid-column: 1 / -1; }
  .fv-poster-value { font-size: 2.4rem; }
}
@media (prefers-reduced-motion: reduce) { .fv-poster-mast span { animation: none; transform: none; } }
/* L'accueil : l'affiche passe sous la barre du haut, et le bandeau des cours, redondant avec elle, s'efface */
.stApp:has(.fv-poster) [data-testid="stElementContainer"]:has(.fv-tape) { display: none; }
.stApp:has(.fv-poster) [data-testid="stMainBlockContainer"] { padding-top: 0 !important; }
/* ==== Le langage de l'affiche dans tout le site (guide 41) =========================================================
   Les mêmes choix que l'affiche de l'accueil, sans aplat : le bleu FinVeille franc (plus de violet ni de halo), les
   titres et les chiffres en Archivo (serré pour les nombres, comme les cours de l'affiche), des cartes nettes avec un
   filet franc et sans ombre, des pastilles de variation pleines. */
.stApp, [data-testid="stDialog"] {
  --fv-brand: light-dark(#1534ff, #6f88ff);
  --fv-brand-2: var(--fv-brand);
  --fv-glow: transparent; --fv-glow-2: transparent; --fv-glare: transparent; --fv-hi: transparent;
  --btn-primary-bg: #1534ff; --btn-primary-glow: none;
  --accent-bar: var(--fv-brand);
  --fv-display: "Inter", "IBM Plex Sans", system-ui, sans-serif;
  --fv-elev: none; --fv-elev-hover: none; --card-shadow: none; --card-shadow-hover: none;
  --fv-line: light-dark(#dfe3ee, #1d2335); --fv-line-strong: light-dark(#c3cad9, #2c3550);
}
/* Titres : Archivo, gras et serré */
.fv-hero-title, .fv-story-title, .fv-section h2, .fv-box-title, .fv-about-card h3,
.stApp h1, .stApp h2, .stApp h3 { font-family: "Inter", var(--fv-sans) !important; font-weight: 800 !important;
  font-stretch: 88%; letter-spacing: -.025em; }
.fv-hero-title { font-size: clamp(2.6rem, 5.4vw, 4.6rem) !important; line-height: .95 !important; font-weight: 900 !important;
  font-stretch: 92%; letter-spacing: -.04em; max-width: 16ch; }
.fv-hero-title em { color: var(--fv-brand) !important; -webkit-text-fill-color: var(--fv-brand); background: none !important; }
.fv-section h2 { font-size: 1.7rem !important; }
.fv-section h2::before { width: 10px; height: 10px; border-radius: 2px; background: var(--fv-brand); }
/* Les titres des dépêches, comme la une de l'affiche */
.fv-headline, .fv-lead .fv-headline { font-family: "Inter", var(--fv-sans) !important; font-weight: 700 !important;
  font-stretch: 92%; letter-spacing: -.012em; }
/* Les chiffres : Archivo serré, comme les cours de l'affiche */
.fv-kpi-value, .fv-tile-value, .fv-float-value, .fv-tick, .fv-table td { font-family: "Inter", var(--fv-sans) !important;
  font-variant-numeric: tabular-nums; }
.fv-kpi-value, .fv-tile-value, .fv-float-value { font-weight: 800 !important; font-stretch: 75%; letter-spacing: -.01em; }
.fv-kpi-value { font-size: 2.3rem !important; }
.fv-tile-value { font-size: 1.9rem !important; }
.fv-tick { font-stretch: 90%; font-size: .82rem; }
/* Cartes, tuiles, boîtes : un filet franc, pas d'ombre, pas de liseré dégradé */
.fv-card, .fv-kpi, .fv-tile, .fv-float, .fv-table-wrap, [class*="st-key-fvpanel_"], [class*="st-key-fvlead_"],
[class*="st-key-fvbox_"], [class*="st-key-fvchart_"], [class*="st-key-fvtile_"], [class*="st-key-fvcard_"] {
  box-shadow: none !important; border-width: 1.5px !important; background-image: none !important; }
.fv-tile::before, .fv-kpi::before, .fv-float::before { height: 4px !important; opacity: 1 !important; background: var(--fv-line-strong) !important; }
.fv-tile.is-up::before, .fv-float.is-up::before { background: var(--fv-up) !important; }
.fv-tile.is-down::before, .fv-float.is-down::before { background: var(--fv-down) !important; }
.fv-kpi::before { background: var(--fv-brand) !important; }
[class*="st-key-fvlead_"]::after, [class*="st-key-fvtile_"]::after { display: none !important; }
.fv-card:hover, .fv-tile:hover, [class*="st-key-fvtile_"]:hover, [class*="st-key-fvcard_"]:hover { border-color: var(--fv-brand) !important;
  transform: none !important; }
/* Les variations : des pastilles pleines, comme sur l'affiche */
.fv-pill-up, .fv-pill-down { color: #fff !important; font-weight: 700; }
.fv-pill-up { background: light-dark(#14a05a, #1f9e57) !important; }
.fv-pill-down { background: light-dark(#e0303f, #e5484d) !important; }
.fv-pill-up::before, .fv-pill-down::before { color: #fff; }
.fv-float.is-up .fv-float-delta, .fv-tile-delta .fv-up { background: light-dark(#14a05a, #1f9e57) !important; color: #fff !important; }
.fv-float.is-down .fv-float-delta, .fv-tile-delta .fv-down { background: light-dark(#e0303f, #e5484d) !important; color: #fff !important; }
.fv-float-delta, .fv-tile-delta .fv-up, .fv-tile-delta .fv-down { font-family: "Inter", var(--fv-sans) !important; font-weight: 700 !important; border-radius: 4px !important; }
.fv-float { background: var(--fv-surface) !important; backdrop-filter: none !important; }
.stApp .fv-float-value { font-size: 1.7rem !important; line-height: 1.05 !important; margin-top: .15rem; }
@media (max-width: 640px) { .stApp .fv-float-value { font-size: 1.3rem !important; } }
/* Boutons principaux : le bleu plein de l'affiche */
.stApp [data-testid="stBaseButton-primary"] { background: #1534ff !important; border-color: #1534ff !important; box-shadow: none !important; }
.stApp [data-testid="stBaseButton-primary"]:hover { background: #0f27c7 !important; }
/* Le fond : net, sans halo violet */
.stApp { background: var(--fv-bg) !important; }
/* ==== Du mouvement partout (guide 41) : chaque section se révèle au défilement ==================================== */
.fv-section h2 { font-size: clamp(1.8rem, 3.2vw, 2.6rem) !important; font-weight: 900 !important; letter-spacing: -.035em; }
.fv-tile, .fv-float, .fv-kpi, .fv-card, [class*="st-key-fvtile_"], [class*="st-key-fvcard_"] {
  transition: transform .25s cubic-bezier(.2,.8,.2,1), border-color .2s !important; }
.fv-tile:hover, .fv-float:hover, .fv-card:hover, [class*="st-key-fvtile_"]:hover, [class*="st-key-fvcard_"]:hover {
  transform: translateY(-4px) !important; border-color: var(--fv-brand) !important;
  box-shadow: 0 0 0 1.5px var(--fv-brand), 0 18px 40px -22px color-mix(in srgb, var(--fv-brand) 55%, transparent) !important; }
@supports (animation-timeline: view()) {
  @media (prefers-reduced-motion: no-preference) {
    .fv-section h2, .fv-tile, .fv-kpi, .fv-card, .fv-table-wrap, [class*="st-key-fvbox_"], [class*="st-key-fvchart_"],
    [class*="st-key-fvcard_"], [class*="st-key-fvpanel_"] {
      animation: fv-reveal linear both; animation-timeline: view(); animation-range: entry 0% entry 55%; }
    .fv-section h2 { animation-name: fv-reveal-title; }
    .fv-tile:nth-child(2), .fv-card:nth-child(2) { animation-range: entry 6% entry 62%; }
    .fv-tile:nth-child(3), .fv-card:nth-child(3) { animation-range: entry 12% entry 68%; }
    .fv-tile:nth-child(4), .fv-card:nth-child(4) { animation-range: entry 18% entry 74%; }
  }
}
@keyframes fv-reveal { from { opacity: 0; transform: translateY(36px) scale(.97); } }
@keyframes fv-reveal-title { from { opacity: 0; transform: translateX(-28px); letter-spacing: .02em; } }
/* ==== Le haut de l'accueil (guide 41) : le film du jour en carte, les titres du moment à côté ; les dépêches suivent
   sans long défilement. Pas d'aplat pleine largeur : deux cartes nettes, comme le reste du site. */
.fv-home { display: grid; grid-template-columns: minmax(0, 1.65fr) minmax(0, 1fr); gap: 1rem; margin: .4rem 0 1.4rem;
  font-family: "Inter", var(--fv-sans); }
.fv-home:not(.has-news) { grid-template-columns: 1fr; }
.fv-film, .fv-home-news { position: relative; border: 1.5px solid var(--fv-line); border-radius: 18px; background: var(--fv-surface);
  overflow: hidden; }
.fv-film { display: flex; flex-direction: column; }
.fv-film-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 1rem; padding: 1.1rem 1.3rem 0; }
.fv-film-kicker { display: flex; align-items: center; gap: .5rem; margin: 0 0 .35rem; font-size: .72rem; font-weight: 700;
  letter-spacing: .07em; text-transform: uppercase; color: var(--fv-muted); }
.fv-film-state { padding: .12rem .45rem; border-radius: 4px; font-size: .66rem; letter-spacing: .06em; color: #fff; background: #6b7488; }
.fv-film-state.is-live { background: #e5484d; }
.fv-film-title { margin: 0 !important; padding: 0 !important; font: 900 1.75rem/1 "Inter", var(--fv-sans) !important;
  font-stretch: 92%; letter-spacing: -.035em; color: var(--fv-text); }
.fv-film-sub { margin: .35rem 0 0; font: 500 .86rem/1.4 var(--fv-sans); color: var(--fv-muted); }
.fv-film-tools { display: flex; align-items: center; gap: .6rem; flex: none; }
.fv-film-index { display: inline-flex; align-items: baseline; gap: .4rem; padding: .4rem .7rem; border: 1.5px solid var(--fv-line);
  border-radius: 999px; font-size: .8rem; font-weight: 600; color: var(--fv-text) !important; text-decoration: none !important; white-space: nowrap; }
.fv-film-index b { font-weight: 800; font-stretch: 80%; }
.fv-film-index:hover { border-color: var(--fv-brand); }
.fv-film-play { flex: none; width: 2.4rem; height: 2.4rem; border-radius: 50%; border: 1.5px solid var(--fv-line-strong);
  background: var(--fv-surface); color: var(--fv-text); font-size: .78rem; cursor: pointer; }
.fv-film-play:hover { border-color: var(--fv-brand); color: var(--fv-brand); }
.fv-film-obj { position: relative; flex: 1 1 auto; min-height: 15.5rem; margin: .2rem 0 0; cursor: pointer; }
.fv-film-obj .fv-obj { position: absolute; inset: 0; aspect-ratio: auto; height: auto; }
.fv-film .fv-obj-label { font-family: "Inter", var(--fv-sans); font-weight: 700; font-size: .8rem; padding: .22rem .5rem; }
.fv-film .fv-obj-label[data-tone=""] { font-size: .7rem; font-weight: 600; padding: .14rem .4rem; }
.fv-film-cards { position: relative; height: 5.4rem; margin: 0 .8rem; }
.fv-film-scene { position: absolute; inset: 0; display: grid; grid-template-columns: minmax(0, 1fr) auto auto; align-items: center;
  gap: 1rem; padding: .7rem 1rem; border-radius: 12px; border: 1.5px solid var(--fv-line);
  background: color-mix(in srgb, var(--fv-text) 3%, var(--fv-surface)); color: var(--fv-text) !important; text-decoration: none !important;
  opacity: 0; transform: translateY(6px); pointer-events: none; transition: opacity .35s ease, transform .45s cubic-bezier(.2,.8,.2,1), border-color .2s; }
.fv-film-scene.is-active { opacity: 1; transform: none; pointer-events: auto; }
.fv-film-scene:hover { border-color: var(--fv-brand); }
.fv-film-who { display: flex; flex-direction: column; min-width: 0; }
.fv-film-role { font-size: .68rem; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; color: var(--fv-brand);
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.fv-film-name { margin-top: .1rem; font-size: 1.4rem; font-weight: 900; font-stretch: 90%; letter-spacing: -.025em; line-height: 1.05;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.fv-film-facts { margin-top: .2rem; font: 500 .76rem/1.3 var(--fv-sans); color: var(--fv-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.fv-film-figs { display: flex; flex-direction: column; align-items: flex-end; gap: .3rem; }
.fv-film-figs b { font-size: 1.5rem; font-weight: 800; font-stretch: 78%; font-variant-numeric: tabular-nums; line-height: 1; }
.fv-film-chg { padding: .14rem .42rem; border-radius: 5px; font-weight: 800; font-size: .8rem; color: #fff; white-space: nowrap;
  font-variant-numeric: tabular-nums; }
.fv-film-chg.is-up { background: light-dark(#14a05a, #1f9e57); }
.fv-film-chg.is-down { background: light-dark(#e0303f, #e5484d); }
.fv-film-go { padding: .5rem .75rem; border-radius: 8px; background: var(--fv-brand); color: #fff; font-size: .8rem; font-weight: 700; white-space: nowrap; }
.fv-film-strip { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: .4rem; margin: .6rem .8rem .8rem; padding: 0; list-style: none; }
.fv-film-strip li { margin: 0; padding: 0; min-width: 0; }
.fv-film-strip button { position: relative; display: grid; grid-template-columns: minmax(0, 1fr); gap: .15rem; width: 100%; padding: .45rem .5rem .55rem;
  border: 1.5px solid var(--fv-line); border-radius: 10px; background: var(--fv-surface); color: var(--fv-text); text-align: left;
  cursor: pointer; overflow: hidden; font-family: "Inter", var(--fv-sans); transition: border-color .2s, background .2s; }
.fv-film-strip button:hover { border-color: var(--fv-line-strong); }
.fv-film-strip button.is-active { border-color: var(--fv-brand); background: color-mix(in srgb, var(--fv-brand) 7%, var(--fv-surface)); }
.fv-film-strip button::after { content: ""; position: absolute; left: 0; bottom: 0; height: 3px; width: 100%; background: var(--fv-brand);
  transform-origin: left; transform: scaleX(var(--fill, 0)); }
.fv-chip-name { font-size: .78rem; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.fv-film-strip img { width: 100%; height: 22px; }
.fv-chip-chg { font-size: .74rem; font-weight: 800; font-variant-numeric: tabular-nums; }
.fv-chip-chg.is-up { color: var(--fv-up); }
.fv-chip-chg.is-down { color: var(--fv-down); }
.fv-home-mkts { display: grid; gap: 0; margin-bottom: .3rem; }
.fv-home-mkts a { display: grid; grid-template-columns: minmax(0, 1fr) auto 4.6rem; align-items: center; gap: .6rem; padding: .45rem 0;
  border-top: 1px solid var(--fv-line); font-size: .86rem; font-weight: 600; }
.fv-home-mkts a:hover span:first-child { color: var(--fv-brand); }
.fv-home-mkts b { font-weight: 800; font-stretch: 80%; font-variant-numeric: tabular-nums; }
.fv-home-mkts .fv-film-chg { justify-self: end; }
.fv-home-news { display: flex; flex-direction: column; padding: 1.1rem 1.2rem 1rem; }
.fv-home-label { margin: .2rem 0 .4rem; font-size: .72rem; font-weight: 700; letter-spacing: .07em; text-transform: uppercase; color: var(--fv-muted); }
.fv-home-news ol { flex: 1; margin: 0; padding: 0; list-style: none; counter-reset: fvh; }
.fv-home-news li { margin: 0; padding: .7rem 0; border-top: 1px solid var(--fv-line); counter-increment: fvh; }
.fv-home-news li:first-child { border-top: 0; padding-top: .2rem; }
.fv-home-news a { color: var(--fv-text) !important; text-decoration: none !important; }
.fv-home-news li a { display: grid; grid-template-columns: 1.6rem minmax(0, 1fr); column-gap: .3rem; }
.fv-home-news li a::before { content: counter(fvh); grid-row: span 2; font-size: 1.35rem; font-weight: 900; color: var(--fv-brand); line-height: 1.1; }
.fv-home-meta { font: 500 .74rem/1.3 var(--fv-sans); color: var(--fv-muted); }
.fv-home-head { margin-top: .15rem; font-size: 1rem; font-weight: 700; font-stretch: 94%; line-height: 1.25; letter-spacing: -.01em;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.fv-home-news li a:hover .fv-home-head { color: var(--fv-brand); }
.fv-home-all { margin-top: .4rem; font-size: .84rem; font-weight: 700; color: var(--fv-brand) !important; }
@media (max-width: 900px) {
  .fv-home { grid-template-columns: 1fr; }
  .fv-film-obj { min-height: 15rem; }
  .fv-film-title { font-size: 1.5rem !important; }
  .fv-film-sub { display: none; }
  .fv-home-news li:nth-child(n+4) { display: none; }
  .fv-film-strip { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .fv-film-go { display: none; }
  .fv-film-index { display: none; }
  .fv-film-scene { grid-template-columns: minmax(0, 1fr) auto; }
}
@media (prefers-reduced-motion: reduce) { .fv-film-scene { transition: none; } }
.st-key-fvplace, .st-key-fvplace > div { flex-wrap: wrap !important; row-gap: .5rem; }
/* ==== La lumière du pointeur et l'entrée de l'accueil (guide 41) ==================================================== */
.fv-tile, .fv-float, .fv-kpi, .fv-card, .fv-film, .fv-home-news, .fv-film-strip button, .fv-table-wrap,
[class*="st-key-fvcard_"], [class*="st-key-fvtile_"], [class*="st-key-fvbox_"], [class*="st-key-fvpanel_"], [class*="st-key-fvlead_"] {
  isolation: isolate; }
.fv-lit { background-image: radial-gradient(520px circle at var(--fv-mx, 50%) var(--fv-my, 50%),
  color-mix(in srgb, var(--fv-brand) 13%, transparent), transparent 60%) !important; }
.fv-lit:is(.fv-tile, .fv-float, .fv-film-strip button) { transform: perspective(700px) rotateX(var(--fv-rx, 0)) rotateY(var(--fv-ry, 0)) translateY(-3px) !important;
  transition: transform .12s ease-out, border-color .2s !important; }
.fv-film-strip button:active, .stApp button:active, .fv-film-go:active, .fv-film-index:active { transform: scale(.97) !important; }
@keyframes fv-home-in { from { opacity: 0; transform: translateY(18px) scale(.985); } }
@keyframes fv-sheen { from { transform: translateX(-120%) skewX(-18deg); } to { transform: translateX(260%) skewX(-18deg); } }
@media (prefers-reduced-motion: no-preference) {
  .fv-home > .fv-film { animation: fv-home-in .8s cubic-bezier(.2,.8,.2,1) both; }
  .fv-home > .fv-home-news { animation: fv-home-in .8s .18s cubic-bezier(.2,.8,.2,1) both; }
  .fv-film::after { content: ""; position: absolute; z-index: 5; top: 0; bottom: 0; left: 0; width: 38%; pointer-events: none;
    background: linear-gradient(90deg, transparent, color-mix(in srgb, #fff 16%, transparent), transparent);
    animation: fv-sheen 1.6s .9s cubic-bezier(.4,0,.2,1) both; }
  .fv-home-news li, .fv-home-mkts a { animation: fv-home-in .6s cubic-bezier(.2,.8,.2,1) both; }
  .fv-home-news li:nth-child(1) { animation-delay: .35s; } .fv-home-news li:nth-child(2) { animation-delay: .43s; }
  .fv-home-news li:nth-child(3) { animation-delay: .51s; } .fv-home-news li:nth-child(4) { animation-delay: .59s; }
  .fv-home-mkts a:nth-child(1) { animation-delay: .7s; } .fv-home-mkts a:nth-child(2) { animation-delay: .76s; }
  .fv-home-mkts a:nth-child(3) { animation-delay: .82s; } .fv-home-mkts a:nth-child(4) { animation-delay: .88s; }
  .fv-home-mkts a:nth-child(5) { animation-delay: .94s; }
  .fv-film-strip li { animation: fv-home-in .55s cubic-bezier(.2,.8,.2,1) both; }
  .fv-film-strip li:nth-child(1) { animation-delay: .9s; } .fv-film-strip li:nth-child(2) { animation-delay: .96s; }
  .fv-film-strip li:nth-child(3) { animation-delay: 1.02s; } .fv-film-strip li:nth-child(4) { animation-delay: 1.08s; }
  .fv-film-strip li:nth-child(5) { animation-delay: 1.14s; } .fv-film-strip li:nth-child(6) { animation-delay: 1.2s; }
}
/* ==== Étape 42 : un site sobre, sans les tics des sites générés =======================================================
   Plus de flèches décoratives, de petits points, de surtitres en capitales, de mot coloré dans les titres, de halos
   flous, de bordures à gauche, de pastilles, de numéros, d'apparitions au défilement ni de nuage de points. Les
   couleurs de hausse et de baisse restent : c'est l'information. */
:root, .stApp { --fv-serif: "IBM Plex Sans", system-ui, -apple-system, "Segoe UI", sans-serif; }
/* flèches, points, ronds */
.fv-trends-label::before, .fv-service.is-on::before, .fv-tape-label::before, .fv-cat::before, .fv-eyebrow::before,
.fv-section h2::before, .fv-film-rec { content: none !important; display: none !important; }
.fv-tape-label { background: none !important; padding-left: 0 !important; font-size: .74rem !important; color: var(--fv-muted) !important; }
/* surtitres : en minuscules, à leur taille, ou retirés */
.fv-eyebrow, .fv-ch-kicker { display: none !important; }
.fv-film-role, .fv-home-label, .fv-film-kicker, .stApp th { text-transform: none !important; letter-spacing: 0 !important; }
.fv-film-role { font-size: .8rem !important; font-weight: 600 !important; color: var(--fv-muted) !important; }
.fv-film-kicker { margin: .3rem 0 0 !important; font-size: .9rem !important; font-weight: 500 !important; }
.fv-home-label { margin: .1rem 0 .5rem !important; font: 800 1.15rem/1.2 "Inter", var(--fv-sans) !important; color: var(--fv-text) !important;
  padding: 0 !important; }
.fv-home-news ul { flex: 1; margin: 0 0 .9rem; padding: 0; list-style: none; }
.fv-home-news li a { display: block !important; }
.fv-home-news li a::before { content: none !important; }
.fv-home-meta { display: block; }
/* un titre, une couleur */
.fv-hero-title em, .fv-hero-title .fv-hw-em { color: inherit !important; -webkit-text-fill-color: currentColor !important;
  background: none !important; font-style: normal !important; }
/* pas tout en cartes : la colonne des titres est une simple colonne */
.fv-home-news { border: 0 !important; border-left: 1px solid var(--fv-line) !important; border-radius: 0 !important;
  background: transparent !important; padding: .2rem 0 .2rem 1.4rem !important; }
@media (max-width: 900px) { .fv-home-news { border-left: 0 !important; border-top: 1px solid var(--fv-line) !important; padding: 1.2rem 0 0 !important; } }
/* halos et flous */
.stApp *, .stApp *::before, .stApp *::after { -webkit-backdrop-filter: none !important; backdrop-filter: none !important; text-shadow: none !important; }
header[data-testid="stHeader"], .st-key-fvchat, .fv-credit, .fv-tape { background: var(--fv-surface) !important; }
.fv-tape { background: transparent !important; }
html.fv-3d .fv-card, html.fv-3d [class*="st-key-fvpanel_"], html.fv-3d [class*="st-key-fvlead_"], html.fv-3d [class*="st-key-fvtile_"],
html.fv-3d [class*="st-key-fvbox_"], html.fv-3d [class*="st-key-fvchart_"], html.fv-3d [class*="st-key-fvset_"], html.fv-3d .fv-kpi,
html.fv-3d .fv-table-wrap { background: var(--card-bg) !important; }
.fv-aurora, .fv-hero::before, .fv-media::after, .fv-film::after { display: none !important; }
.fv-hero-spot img { filter: none !important; }
.fv-lit { background-image: none !important; }
.fv-tile:hover, .fv-float:hover, .fv-card:hover, [class*="st-key-fvtile_"]:hover, [class*="st-key-fvcard_"]:hover,
.fv-film-strip button:hover { box-shadow: none !important; transform: none !important; }
.fv-obj-tip, .fv-obj-label { border-radius: 4px !important; box-shadow: none !important; background: var(--fv-surface) !important; }
/* bordures à gauche */
[class*="st-key-fvanalysis_"], .st-key-fvdigest, .fv-item.layout-lead.no-media, .fv-note-block, .fv-word { border-left-width: 1px !important; border-left-color: var(--fv-line) !important; }
[class*="st-key-fvcard_"]::before { display: none !important; }
/* pastilles : les variations sont du texte coloré, les rubriques du texte discret */
.fv-film-chg, .fv-pill-up, .fv-pill-down, .fv-float-delta, .fv-tile-delta .fv-up, .fv-tile-delta .fv-down,
.fv-float.is-up .fv-float-delta, .fv-float.is-down .fv-float-delta { background: none !important; padding: 0 !important; border-radius: 0 !important;
  font-weight: 700 !important; }
.fv-film-chg.is-up, .fv-pill-up, .fv-float.is-up .fv-float-delta, .fv-tile-delta .fv-up { color: var(--fv-up) !important; }
.fv-film-chg.is-down, .fv-pill-down, .fv-float.is-down .fv-float-delta, .fv-tile-delta .fv-down { color: var(--fv-down) !important; }
.fv-film-figs b { font-size: 1.35rem !important; }
.fv-cat { padding: 0 !important; background: none !important; border-radius: 0 !important; font-weight: 600; color: var(--fv-text) !important; }
.fv-echo { padding: 0 !important; background: none !important; border-radius: 0 !important; color: var(--fv-muted) !important; font-weight: 500 !important; }
.fv-film-index { border: 0 !important; border-radius: 0 !important; padding: 0 !important; }
.fv-film-strip button { border-radius: 6px !important; }
.fv-film-go { background: none !important; color: var(--fv-brand) !important; padding: 0 !important; text-decoration: underline !important;
  text-underline-offset: 3px; }
/* rien n'apparaît au défilement ni à l'ouverture : la page s'affiche telle quelle */
.fv-hero-copy > *, [class*="st-key-fvlead_"], [class*="st-key-fvtile_"], [class*="st-key-fvcard_"],
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > *, .fv-card, .fv-kpis, .fv-tiles, .fv-table-wrap,
[class*="st-key-fvchart_"], [class*="st-key-fvbox_"], [class*="st-key-fvpanel_"], .fv-media > img, .fv-lead .fv-w,
.fv-hero-title .fv-hw > span, .fv-hero-title em, .fv-hero-title .fv-hw-em, .fv-section h2, .fv-tile, .fv-kpi, .fv-home > *,
.fv-home-news li, .fv-home-mkts a, .fv-film-strip li, .fv-hero-spot img, .fv-poster-mast span {
  animation: none !important; opacity: 1 !important; transform: none !important; }
.fv-tile.is-up::before, .fv-tile.is-down::before, .fv-tile::before { height: 3px !important; }
/* ==== Étape 43 : un rendu réaliste =====================================================================================
   Comme une application de bourse soignée : du blanc et du noir francs, des gris neutres, la police Inter (sa coupe
   Display s'applique d'elle-même aux grandes tailles), des titres demi-gras plutôt que des titres d'affiche, des
   chiffres alignés. La maquette du film est une maquette d'architecte (models.js::skyline), ses étiquettes des
   repères de plan. */
@font-face { font-family: "Inter"; src: url("app/static/fonts/inter-latin-variable.woff2") format("woff2");
  font-weight: 100 900; font-style: normal; font-display: swap; }
.stApp, [data-testid="stDialog"] {
  --fv-bg: light-dark(#f1f4fb, #060a16);
  --fv-surface: light-dark(#ffffff, #0f1730);
  --fv-sunken: light-dark(#e8edf8, #0a1022);
  --fv-hover: light-dark(#edf2fc, #1a2546);
  --fv-line: light-dark(#dde4f1, #1e2947);
  --fv-line-strong: light-dark(#c4cee2, #33426d);
  --fv-text: light-dark(#0c1836, #f0f4ff);
  --fv-muted: light-dark(#55617d, #a3b0cf);
  --fv-faint: light-dark(#8290ae, #6b7aa3);
  --fv-brand: light-dark(#1f4ed8, #7ba0ff);
  --fv-brand-2: var(--fv-brand);
  --fv-brand-soft: light-dark(#e4ecff, #17275a);
  --fv-up: light-dark(#0f7a45, #5fe0a0);
  --fv-down: light-dark(#c9203d, #ff6b84);
  --fv-up-soft: light-dark(#e0f5ea, #0d3034);
  --fv-down-soft: light-dark(#fdebee, #371a34);
  --fv-down-on-soft: var(--fv-down);
  --fv-shadow: light-dark(rgba(0, 0, 0, .06), rgba(0, 0, 0, .6));
  --fv-shadow-deep: light-dark(rgba(0, 0, 0, .12), rgba(0, 0, 0, .7));
  --card-bg: var(--fv-surface); --card-border: var(--fv-line);
  --fv-sans: "Inter", system-ui, -apple-system, "Segoe UI", sans-serif;
  --fv-serif: var(--fv-sans);
  --fv-display: var(--fv-sans);
  --btn-primary-bg: var(--fv-brand);
}
.stApp { background: var(--fv-bg) !important; font-family: var(--fv-sans); font-optical-sizing: auto;
  font-feature-settings: "cv11", "ss01"; -webkit-font-smoothing: antialiased; }
/* les titres : demi-gras, serrés, comme une interface et non comme une affiche */
.stApp h1, .stApp h2, .stApp h3, .fv-hero-title, .fv-section h2, .fv-film-title, .fv-home-label, .fv-box-title,
.fv-card-title, .fv-about-card h3, .fv-story-title { font-family: var(--fv-sans) !important; font-weight: 600 !important;
  font-stretch: 100% !important; }
.fv-hero-title { font-size: clamp(2.3rem, 4.4vw, 3.6rem) !important; line-height: 1.04 !important; letter-spacing: -.032em !important; }
.fv-section h2 { font-size: clamp(1.35rem, 2.2vw, 1.75rem) !important; letter-spacing: -.022em !important; }
.fv-film-title { font-size: 1.6rem !important; letter-spacing: -.025em !important; }
.fv-home-label { font-size: 1.05rem !important; letter-spacing: -.012em !important; }
.fv-headline, .fv-lead .fv-headline, .fv-home-head, .fv-film-name { font-family: var(--fv-sans) !important; font-weight: 600 !important;
  font-stretch: 100% !important; letter-spacing: -.014em !important; }
.fv-film-name { font-size: 1.3rem !important; }
/* les chiffres : Inter à chasse fixe, demi-gras */
.fv-kpi-value, .fv-tile-value, .fv-float-value, .fv-film-figs b, .fv-home-mkts b, .fv-tick, .fv-table td, .fv-film-index b,
.fv-quote-big b { font-family: var(--fv-sans) !important; font-weight: 600 !important; font-stretch: 100% !important;
  font-variant-numeric: tabular-nums; letter-spacing: -.015em !important; }
.fv-kpi-value { font-size: 2rem !important; } .fv-tile-value { font-size: 1.65rem !important; }
.stApp .fv-float-value { font-size: 1.45rem !important; }
/* les surfaces : des cartes nettes, une ombre à peine visible, pas de liseré coloré en haut */
.fv-card, .fv-kpi, .fv-tile, .fv-float, .fv-table-wrap, .fv-film, [class*="st-key-fvpanel_"], [class*="st-key-fvlead_"],
[class*="st-key-fvbox_"], [class*="st-key-fvchart_"], [class*="st-key-fvtile_"], [class*="st-key-fvcard_"] {
  border: 1px solid var(--fv-line) !important; border-width: 1px !important; border-radius: 14px !important;
  box-shadow: 0 1px 2px var(--fv-shadow) !important; background-color: var(--fv-surface) !important; }
.fv-tile::before, .fv-kpi::before, .fv-float::before { display: none !important; }
.fv-film-strip button { border-color: var(--fv-line) !important; border-radius: 10px !important; }
.fv-film-strip button.is-active { border-color: var(--fv-text) !important; background: var(--fv-sunken) !important; }
.fv-film-strip button::after { background: var(--fv-text) !important; height: 2px !important; }
.fv-film-scene { border-color: var(--fv-line) !important; background: var(--fv-sunken) !important; }
/* la courbe et les illustrations décoratives des en-têtes */
.fv-hero-line { display: none !important; }
/* le bandeau des cours : du texte, aligné, sans boîte */
.fv-tape { border-block-color: var(--fv-line) !important; }
/* les étiquettes de la maquette : des repères de plan, un trait fin jusqu'au toit */
.fv-film .fv-obj-label { transform: translate(-50%, calc(-100% - 22px)) !important; border-radius: 3px !important;
  border: 1px solid var(--fv-line-strong) !important; background: var(--fv-surface) !important; color: var(--fv-text) !important;
  font: 500 .74rem/1.2 var(--fv-sans) !important; padding: .22rem .45rem !important; letter-spacing: 0 !important; }
.fv-film .fv-obj-label::after { content: ""; position: absolute; left: 50%; top: 100%; width: 1px; height: 22px;
  background: var(--fv-text); opacity: .45; }
.fv-film .fv-obj-label[data-tone="up"], .fv-film .fv-obj-label[data-tone="down"] { font-weight: 600 !important;
  border-color: var(--fv-text) !important; }
.fv-film .fv-obj-label[data-tone="up"] { border-color: var(--fv-up) !important; color: var(--fv-up) !important; }
.fv-film .fv-obj-label[data-tone="down"] { border-color: var(--fv-down) !important; color: var(--fv-down) !important; }
.fv-film .fv-obj-label[data-tone=""] { font-size: .7rem !important; }
/* les boutons : un bleu plein, sans dégradé */
.stApp [data-testid="stBaseButton-primary"] { background: var(--fv-brand) !important; border-color: var(--fv-brand) !important; }
/* ==== Étape 44 : l'accueil cliquable et léger ; des choix rassemblés ================================================= */
.fv-film-strip button::after { display: none !important; }
.fv-film-strip button { cursor: pointer; }
.fv-chip-gap { display: block; height: 22px; }
.stApp [data-testid="stCheckbox"] label { align-items: center; }   /* l'interrupteur au milieu de sa ligne, même haute au doigt */
/* Téléphone : les choix tiennent sur une ligne qu'on fait glisser, les tuiles de cours vont par deux, sans courbe */
@media (max-width: 640px) {
  /* étape 46 : les choix passent à la ligne, tous visibles d'un coup d'œil (plus de ligne qu'on fait glisser) */
  .stApp [role="radiogroup"]:has(> [data-variant="segmented_control"]) { flex-wrap: wrap !important; overflow: visible; max-width: 100%; }
  .stApp [data-variant="segmented_control"] { flex: 1 1 auto !important; padding-inline: .6rem !important; }
  /* les onglets aussi : sur plusieurs lignes, l'onglet ouvert en pastille */
  .stApp [role="tablist"] { flex-wrap: wrap !important; overflow: visible !important; gap: .3rem !important; }
  .stApp [role="tablist"] .react-aria-SelectionIndicator, .stApp [role="tablist"]::after { display: none !important; }
  .stApp [role="tab"] { min-height: 40px; padding: 0 .8rem !important; border-radius: 999px; border: 1px solid var(--fv-line) !important; }
  .stApp [role="tab"][aria-selected="true"] { background: var(--fv-text) !important; border-color: var(--fv-text) !important; }
  .stApp [role="tab"][aria-selected="true"] p { color: var(--fv-bg) !important; }
  .stApp .fv-tiles { grid-template-columns: repeat(2, minmax(0, 1fr)) !important; gap: .5rem !important; }
  .stApp .fv-tile { padding: .75rem .8rem !important; }
  .stApp .fv-tile > img { display: none !important; }
  .stApp .fv-tile-value { font-size: 1.25rem !important; }
  .stApp .fv-tile-sub { font-size: .72rem !important; }
}
.fv-film-strip button.is-active { box-shadow: inset 0 0 0 1px var(--fv-text) !important; }
.st-key-fvplace { margin: -.4rem 0 .6rem; }
.st-key-fvplace [data-testid="stPopover"] button { border-radius: 999px; }
/* les panneaux sont rendus hors de .stApp (sans ses jetons) : un fond plein, aux couleurs du thème recopié sur la page entière */
[data-testid="stPopoverBody"] { background: light-dark(#ffffff, #141d3a) !important; border: 1px solid light-dark(#dde4f1, #2a3761) !important;
  box-shadow: 0 18px 40px -16px light-dark(rgba(0,0,0,.18), rgba(0,0,0,.7)) !important; color: light-dark(#0c1836, #f0f4ff); }
/* ==== Étape 45 : téléphone d'abord ===================================================================================
   Sur téléphone, l'en-tête d'une page se résume au titre et à sa phrase : la maquette décorative prenait le premier
   écran (470 à 670 px sur 812) et faisait travailler la carte graphique pour rien. Celle de l'accueil reste : on la
   touche pour choisir une entreprise. */
@media (max-width: 640px) {
  .fv-hero .fv-hero-obj, .fv-hero .fv-hero-spot, .fv-hero-obj + figcaption, .fv-hero .fv-obj-wrap figcaption { display: none !important; }
  .fv-hero, .fv-hero.has-obj { padding: .2rem 0 .6rem !important; grid-template-areas: "copy" "tiles" !important; gap: .8rem !important; }
  .fv-hero-title { font-size: 1.85rem !important; line-height: 1.1 !important; margin-bottom: .3rem !important; }
  .fv-hero-dek, .fv-hero-copy p { font-size: .95rem !important; line-height: 1.5 !important; }
  [data-testid="stMainBlockContainer"] { padding-left: 1rem !important; padding-right: 1rem !important; padding-bottom: 5rem !important; }
  .fv-section { margin-top: 1.4rem !important; }
  .fv-section h2 { font-size: 1.25rem !important; }
  /* des cibles de doigt d'au moins 44 px */
  .stApp button, .stApp [data-testid="stPopoverButton"], .stApp [data-variant="segmented_control"], .stApp [data-variant="pills"],
  .stApp a.mk-hit, .stApp .fv-film-strip button { min-height: 44px; }
  .stApp :is([data-testid="stNumberInputContainer"], [data-testid="stTextInputRootElement"], .react-aria-ComboBox > div) { height: auto !important; min-height: 44px; }
  .stApp input, .stApp textarea { min-height: 42px; font-size: 16px !important; }   /* 16 px : pas de zoom à la saisie sur iPhone */
  /* les tableaux larges glissent dans leur carte au lieu d'élargir la page */
  .fv-table-wrap { overflow-x: auto; -webkit-overflow-scrolling: touch; }
  .fv-table td, .fv-table th { white-space: nowrap; }
  /* le panneau ouvert tient dans l'écran et défile */
  [data-testid="stPopoverBody"] { max-height: 75vh; overflow-y: auto; max-width: calc(100vw - 1.5rem) !important; }
}
@media (max-width: 640px) {
  .fv-home-mkts a { min-height: 44px; }
  .fv-home-all { display: flex !important; align-items: center; min-height: 44px; }
}
/* le bouton principal : un bleu assez foncé pour son texte blanc, en sombre aussi (5,2:1 ; le bleu clair n'en donnait
   que 3,2:1, mesuré par tools/ux_audit.py) */
.stApp [data-testid^="stBaseButton-primary"], [data-testid="stDialog"] [data-testid^="stBaseButton-primary"] {
  background: light-dark(#1f4ed8, #2f62e8) !important; border-color: light-dark(#1f4ed8, #2f62e8) !important; color: #fff !important; }
.stApp [data-testid^="stBaseButton-primary"]:hover { background: light-dark(#1a43bd, #2856d0) !important; }
.stApp [data-testid^="stBaseButton-primary"] p { color: #fff !important; }   /* le bouton d'envoi d'un formulaire aussi */
/* les cartes de chiffres : plus de liseré de couleur en haut (un reste de l'ancien style) */
.fv-kpi::after, .fv-tile::after, .fv-float::after { display: none !important; }
/* partout : un focus visible au clavier, et pas de mouvement pour qui l'a demandé */
.stApp :focus-visible { outline: 2px solid var(--fv-brand) !important; outline-offset: 2px; }
/* un champ de saisie : c'est son cadre qui s'allume, pas un deuxième rectangle à l'intérieur */
.stApp :is(.stTextInput, .stNumberInput, .stTextArea, [data-testid="stChatInput"], .stMultiSelect, .stSelectbox, .stDateInput) :is(input, textarea):focus-visible { outline: none !important; }
@media (prefers-reduced-motion: reduce) { .stApp *, .stApp *::before, .stApp *::after { animation: none !important; transition: none !important; } }
/* ==== Étape 46 : rien ne glisse de côté sur téléphone =============================================================
   Un tableau devient une pile de fiches : le nom en titre, puis chaque valeur précédée du titre de sa colonne
   (data-label, theme.label_cells). Les petites tables à trois colonnes au plus restent des tableaux, elles tiennent. */
@media (max-width: 640px) {
  .fv-table-wrap { overflow-x: visible !important; }
  .fv-table td, .fv-table th { white-space: normal !important; }
  .fv-table:has(thead th:nth-child(4)) thead { display: none; }
  .fv-table:has(thead th:nth-child(4)) tbody tr { display: block; padding: .7rem .9rem; border-bottom: 1px solid var(--fv-line); }
  .fv-table:has(thead th:nth-child(4)) tbody tr:last-child { border-bottom: 0; }
  .fv-table:has(thead th:nth-child(4)) td { display: flex; align-items: baseline; justify-content: space-between; gap: .8rem;
    padding: .28rem 0 !important; border: 0 !important; text-align: right; background: none !important; }
  .fv-table:has(thead th:nth-child(4)) td::before { content: attr(data-label); flex: none; max-width: 48%; text-align: left;
    font-size: .8rem; font-weight: 500; color: var(--fv-muted); }
  .fv-table:has(thead th:nth-child(4)) td:first-child { display: block; padding: 0 0 .35rem !important; text-align: left;
    font-size: .98rem; font-weight: 600; }
  .fv-table:has(thead th:nth-child(4)) td:first-child::before { content: none; }
  .fv-table:has(thead th:nth-child(4)) td:not([data-label])::before { content: none; }
  /* le tableau de bord de l'économie : la valeur, sa courbe et son évolution sur une ligne, l'explication sous le nom */
  .fv-macro td .fv-mcell { display: inline-grid; grid-template-columns: auto auto; align-items: center; gap: .1rem .5rem;
    justify-items: end; }
  .fv-macro td .fv-mcell small { grid-column: 1 / -1; }
  .fv-macro td:first-child small { font-size: .8rem !important; }
  /* les tableaux de données de Streamlit (grille) : une hauteur raisonnable, la page ne s'élargit pas */
  [data-testid="stDataFrame"] { max-width: 100%; }
}
/* ==== Étape 63 : la 3D fait partie de la page =========================================================================
   Avant, chaque objet flottait dans un vide, à côté du texte. Maintenant le bloc entier est la scène : la toile couvre
   l'en-tête ou la carte (vitrines.js, data-fv-stage), le sol passe sous le titre, l'ombre s'y étend, la ville va
   jusqu'aux bords. Le fond du bloc est en CSS : un mur, un sol et une flaque de lumière là où l'objet est posé
   (--fv-px, --fv-py : donnés par le moteur). */
.fv-obj-canvas.is-stage { inset: auto; max-width: none; pointer-events: none; -webkit-mask-image: none; mask-image: none; }
.fv-hero.has-obj { --stage-wall: light-dark(#d9e5fd, #0d1630); --stage-floor: light-dark(#eef4ff, #142148); --stage-light: light-dark(#ffffff, #2c469c);
  position: relative; isolation: isolate; overflow: hidden; display: grid; grid-template-columns: minmax(0, 1.08fr) minmax(0, 1fr);
  grid-template-areas: "copy obj" "tiles obj"; grid-template-rows: 1fr auto; column-gap: 1rem; row-gap: 0; align-items: stretch;
  min-height: 24rem; margin: .4rem 0 1.6rem; padding: 0 !important; border: 1px solid var(--fv-line); border-radius: 20px;
  background: radial-gradient(46% 42% at var(--fv-px, 74%) var(--fv-py, 78%), var(--stage-light), transparent 100%),
    linear-gradient(180deg, var(--stage-wall) 0, var(--stage-floor) 62%, var(--stage-floor) 100%); }
.fv-hero.has-obj .fv-hero-copy { position: relative; z-index: 2; align-self: center; padding: 2.2rem 0 2.2rem 2.4rem; }
.fv-hero.has-obj .fv-hero-dek { max-width: 40ch; font-size: 1.05rem; }
.fv-hero.has-obj .fv-hero-obj { position: relative; z-index: 1; align-self: stretch; margin: 0; }
.fv-hero.has-obj .fv-obj-wrap { position: absolute; inset: 0; display: block; }
.fv-hero.has-obj .fv-obj { position: absolute; inset: .6rem .8rem .6rem 0; width: auto; height: auto; aspect-ratio: auto; }
.fv-hero.has-obj .fv-obj-wrap:has(figcaption) .fv-obj { bottom: 2.6rem; }
.fv-hero.has-obj figcaption { position: absolute; z-index: 2; left: 0; right: 1.4rem; bottom: .9rem; max-width: none; margin: 0;
  font-size: .78rem; line-height: 1.35; text-align: right; color: var(--fv-muted); }
/* les cours : une ligne de chiffres posée sur le sol, sans boîtes */
.fv-hero.has-obj .fv-hero-aside { position: relative; z-index: 2; align-self: end; display: grid; max-width: none; gap: 0; padding: 0 0 1.7rem 2.4rem;
  grid-template-columns: repeat(auto-fit, minmax(7.4rem, 1fr)); }
.stApp .fv-hero.has-obj .fv-float { padding: .1rem .9rem !important; border: 0 !important; border-left: 1px solid var(--fv-line-strong) !important; border-radius: 0 !important;
  background: none !important; box-shadow: none !important; }
.stApp .fv-hero.has-obj .fv-float:first-child { padding-left: 0 !important; border-left: 0 !important; }
.fv-hero.has-obj .fv-float > img { display: none; }
.fv-hero.has-obj:has(.fv-hero-aside) .fv-hero-copy { align-self: end; padding-bottom: 1.3rem; }

/* la ville d'une fiche : elle sort de la brume à droite du titre, jamais sous le texte */
.fv-hero.has-obj:has([data-obj="skyline"]) { background: linear-gradient(180deg, light-dark(#f1f6ff, #0b1228) 0, light-dark(#d6e3fb, #1c2b5c) 55%, light-dark(#e9effb, #0f1836) 100%); }
.fv-hero.has-obj:has([data-obj="skyline"]) .fv-obj { inset: 1rem 0 1.6rem 0; }
.fv-hero.has-obj [data-obj="skyline"] .fv-obj-canvas { -webkit-mask-image: linear-gradient(90deg, transparent 40%, #000 66%); mask-image: linear-gradient(90deg, transparent 40%, #000 66%); }
.fv-hero.has-obj .fv-obj-wrap:has([data-obj="skyline"]) figcaption { left: auto; right: 1rem; bottom: .8rem; padding: .3rem .6rem; border-radius: 6px;
  background: var(--fv-surface); color: var(--fv-text); }
/* l'accueil : la carte est une fenêtre sur la ville */
.fv-film { isolation: isolate; border-radius: 20px !important;
  background: linear-gradient(180deg, light-dark(#ffffff, #0a1126) 0, light-dark(#e9f1ff, #132047) 34%, light-dark(#d3e2fc, #22367a) 58%, light-dark(#e4ecfa, #0d1530) 80%) !important; }
.fv-film-head, .fv-film-cards, .fv-film-strip { position: relative; z-index: 2; }
.fv-film-obj { z-index: 1; min-height: 21rem; margin: 0; }
.fv-film-sub { text-wrap: balance; }
.stApp .fv-film ol.fv-film-strip { margin: .6rem .8rem .8rem !important; }
.fv-film .fv-obj-canvas.is-stage { -webkit-mask-image: linear-gradient(180deg, #000 calc(var(--fv-slot, 70%) - 7%), transparent calc(var(--fv-slot, 70%) + 5%)); mask-image: linear-gradient(180deg, #000 calc(var(--fv-slot, 70%) - 7%), transparent calc(var(--fv-slot, 70%) + 5%)); }
.fv-film .fv-film-scene { background: var(--fv-surface) !important; }
.fv-film .fv-film-strip button { background: var(--fv-surface) !important; }
@media (max-width: 640px) { .fv-film-obj { min-height: 17rem; } }
/* un panorama : la ville prend toute la largeur (celle du menu), les titres et les marchés suivent dessous */
@media (min-width: 901px) {
  .fv-home, .fv-home:not(.has-news) { grid-template-columns: minmax(0, 1fr); gap: 1.6rem; }
  .fv-film { margin-inline: calc(-1 * clamp(0px, (100vw - 1090px) / 2 - 2rem, 6.2rem)); border-radius: 24px !important; }
  .fv-film-head { position: absolute; inset: 0 0 auto; padding: 1.7rem 2rem 0; }
  .fv-film-title { font-size: clamp(2.1rem, 3.4vw, 3rem) !important; letter-spacing: -.035em !important; }
  .fv-film-kicker { margin-top: .5rem !important; font-size: 1rem !important; color: var(--fv-text) !important; }
  .fv-film-sub { max-width: 27rem; font-size: .92rem; }
  .fv-film-obj { min-height: 0; height: clamp(27rem, 62vh, 40rem); flex: none; }
  .fv-film-obj .fv-obj { inset: 1.2rem 0 6.6rem; }
  .fv-film-cards { position: absolute; left: 1.2rem; bottom: 1.2rem; width: 23rem; height: 6.1rem; margin: 0; }
  .stApp .fv-film ol.fv-film-strip { position: absolute; left: 25rem; right: 1.2rem; bottom: 1.2rem; height: 6.1rem; margin: 0 !important; }
  .fv-film-strip li, .stApp .fv-film-strip button { height: 100%; }
  .stApp .fv-film ol.fv-film-strip { grid-template-columns: none; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); }
  .stApp .fv-home-news .fv-home-head { -webkit-line-clamp: 3 !important; }
  .fv-film .fv-obj-canvas.is-stage { -webkit-mask-image: none; mask-image: none; }
  .fv-film-scene { grid-template-columns: minmax(0, 1fr) auto; row-gap: .1rem; }
  .fv-film-go { grid-column: 1 / -1; display: none; }
  .fv-home-news { display: grid; grid-template-columns: minmax(0, 1fr); padding: 0 !important; border: 0 !important; }
  .stApp .fv-home-news ul { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 0 1.6rem; margin: 0 0 1.5rem !important; }
  .stApp .fv-home-news li { padding: .9rem 0 0 !important; border: 0 !important; border-top: 1px solid var(--fv-line-strong) !important; }
  .fv-home-news .fv-home-head { font-size: 1.02rem; }
  .fv-home-mkts { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 0; border-block: 1px solid var(--fv-line); }
  .stApp .fv-home-mkts a { display: grid; grid-template-columns: auto auto; justify-content: start; gap: .1rem .6rem; padding: .8rem 1rem !important; border: 0 !important; border-left: 1px solid var(--fv-line) !important; }
  .stApp .fv-home-mkts a:first-child { border-left: 0 !important; padding-left: 0 !important; }
  .fv-home-mkts a > span:first-child { grid-column: 1 / -1; color: var(--fv-muted); font-size: .84rem; }
  .fv-home-mkts a > b { font-size: 1.15rem; }
  .fv-home-news > .fv-home-label:has(+ .fv-home-mkts) { display: none; }
  .fv-home-all { justify-self: start; margin-top: .9rem; }
}
@media (min-width: 901px) and (max-width: 1180px) { .fv-film-head { position: relative; } .fv-film-obj { height: 27rem; } .fv-film-obj .fv-obj { top: 0; } .fv-film-cards { width: 17rem; } .stApp .fv-film ol.fv-film-strip { left: 19rem; } .fv-chip-gap, .fv-film-strip img { display: none; } }
/* cinq tuiles de cours : une seule ligne de cinq, pas quatre et une orpheline */
@media (min-width: 1101px) { .stApp .fv-tiles:has(> :nth-child(5):last-child) { grid-template-columns: repeat(5, minmax(0, 1fr)) !important; }
  .stApp .fv-tiles:has(> :nth-child(5):last-child) .fv-tile { grid-template-columns: minmax(0, 1fr) 4rem; column-gap: .4rem; }
  .stApp .fv-tiles:has(> :nth-child(5):last-child) .fv-tile img { width: 100%; } }
/* la photo de l'objet : téléphone, pages vides, raccourcis, connexion */
.fv-hero-mini { display: none; }
/* « Tu débutes ? » : trois pas, montrés aux premières visites (installStart, dans engine.js) */
[data-testid="stElementContainer"]:has(> div .fv-start), [data-testid="stElementContainer"]:has(> .fv-start) { display: none; }
html[data-fv-start] [data-testid="stElementContainer"]:has(.fv-start) { display: block; }
.fv-start { margin: 1.4rem 0 .6rem; padding: 1.1rem 1.2rem 1.2rem; border: 1px solid var(--fv-line); border-radius: 18px; background: var(--fv-card); }
.fv-start header { display: flex; align-items: center; justify-content: space-between; gap: .4rem 1rem; margin-bottom: .8rem; }
.stApp .fv-start h2 { margin: 0; padding: 0; font-size: 1.15rem; font-weight: 600; letter-spacing: -.015em; }
.fv-start-hide { min-height: 36px; padding: 0 .7rem; border: 0; border-radius: 999px; background: none; color: var(--fv-muted); font: inherit; font-size: .85rem; cursor: pointer; white-space: nowrap; }
.fv-start-hide:hover { background: var(--fv-hover); color: var(--fv-text); }
.stApp .fv-start ol { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: .7rem; margin: 0; padding: 0; list-style: none; }
.stApp .fv-start li { margin: 0; padding: 0; }
.stApp .fv-start a { display: flex; align-items: center; gap: .9rem; height: 100%; padding: .7rem .8rem; border-radius: 12px; background: var(--fv-hover); color: var(--fv-text); text-decoration: none; }
.fv-start img { flex: none; width: 76px; height: 60px; object-fit: contain; transition: transform .25s cubic-bezier(.2,.7,.2,1); }
.fv-start a:hover img { transform: scale(1.06); }
.fv-start b { display: block; font-size: .98rem; font-weight: 600; letter-spacing: -.01em; }
.fv-start small { display: block; margin-top: .1rem; font-size: .83rem; line-height: 1.4; color: var(--fv-muted); }
@media (pointer: coarse) { .fv-start-hide { min-height: 44px; } }
@media (max-width: 900px) { .stApp .fv-start ol { grid-template-columns: minmax(0, 1fr); gap: .5rem; } .fv-start header { align-items: flex-start; } }
.fv-gos { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: .8rem; margin: .8rem 0 1.6rem; }
.stApp a.fv-go { display: flex; flex-direction: column; padding: 0 0 .9rem; overflow: hidden; border: 1px solid var(--fv-line); border-radius: 14px;
  background: var(--fv-surface); color: var(--fv-text) !important; text-decoration: none !important; transition: border-color .15s ease; }
.stApp a.fv-go:hover { border-color: var(--fv-line-strong); }
.fv-go-pic { display: grid; place-items: center; height: 7.6rem; margin-bottom: .8rem; padding: .9rem .8rem .5rem;
  background: radial-gradient(60% 46% at 50% 78%, light-dark(#ffffff, #2c469c), transparent 100%), linear-gradient(180deg, light-dark(#d9e5fd, #0d1630), light-dark(#eef4ff, #142148) 70%); }
.fv-go-pic img { max-width: 100%; max-height: 6.2rem; object-fit: contain; transition: transform .25s cubic-bezier(.2,.7,.2,1); }
.fv-go:hover .fv-go-pic img { transform: scale(1.06); }
.fv-go b { padding: 0 .9rem; font-weight: 600; font-size: .95rem; letter-spacing: -.01em; }
.fv-go small { padding: .15rem .9rem 0; font-size: .8rem; line-height: 1.4; color: var(--fv-muted); }
.fv-empty { display: grid; grid-template-columns: 13rem minmax(0, 1fr); align-items: center; gap: 1.8rem; margin: .6rem 0 1.2rem; padding: 1.4rem 1.8rem;
  border: 1px solid var(--fv-line); border-radius: 16px; background: radial-gradient(14rem 7rem at 8.3rem 78%, light-dark(#ffffff, #2c469c), transparent 100%),
    linear-gradient(180deg, light-dark(#d9e5fd, #0d1630), light-dark(#eef4ff, #142148) 70%); }
.fv-empty img { width: 100%; max-height: 10rem; object-fit: contain; }
.fv-empty h3 { margin: 0 !important; padding: 0 !important; font-size: 1.2rem !important; letter-spacing: -.015em; }
.fv-empty p { margin: .35rem 0 0; max-width: 52ch; color: var(--fv-muted); line-height: 1.5; }
@media (max-width: 1100px) {   /* tablette : les cours par deux */
  .fv-hero.has-obj .fv-hero-aside { grid-template-columns: repeat(2, minmax(0, 1fr)); row-gap: .8rem; }
  .stApp .fv-hero.has-obj .fv-float:nth-child(odd) { padding-left: 0 !important; border-left: 0 !important; }
}
@media (max-width: 1100px) { .fv-gos { grid-template-columns: repeat(4, minmax(0, 1fr)); } .fv-showcase { grid-template-columns: minmax(0, 1fr) 8rem; } }
@media (max-width: 640px) {
  .fv-gos { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: .6rem; }
  .fv-go-pic { height: 6.4rem; } .fv-go-pic img { max-height: 5rem; }
  .fv-empty { grid-template-columns: 5.5rem minmax(0, 1fr); gap: 1rem; padding: 1rem; }
  .fv-hero.has-obj { display: block !important; min-height: 0; margin: 0 0 .8rem; padding: 0 !important; border-radius: 16px;
    background: linear-gradient(180deg, var(--stage-wall), var(--stage-floor) 70%); }
  .fv-hero.has-obj .fv-hero-copy { padding: 1rem 1.1rem 1rem !important; }
  .fv-hero-mini { display: block; float: right; width: 6.6rem; max-height: 5.8rem; margin: 0 0 .3rem .7rem; object-fit: contain; object-position: right center; }
  .fv-hero.has-obj .fv-hero-aside { display: grid !important; grid-template-columns: repeat(2, minmax(0, 1fr)) !important; gap: .7rem 0; padding: 0 1.1rem 1rem !important; }
  .stApp .fv-hero.has-obj .fv-float:nth-child(odd) { padding-left: 0 !important; border-left: 0 !important; }
}
/* ==== Étape 65 : une vraie une, un fil en frise, des courbes qui remplissent leur carte ================================
   La une : une mosaïque de photos sur toute la largeur, les titres posés dessus (le voile sombre les garde lisibles). */
.st-key-fvmosaic { display: grid !important; grid-template-columns: repeat(6, minmax(0, 1fr)); grid-auto-rows: 15.5rem; gap: .8rem !important; }
.st-key-fvmosaic > * { grid-column: span 2; min-width: 0; width: auto !important; height: 100%; }
.st-key-fvmosaic > :first-child { grid-column: span 4; grid-row: span 2; }
.stApp .st-key-fvmosaic [class*="st-key-fvlead_"], .stApp .st-key-fvmosaic [class*="st-key-fvtile_"] { position: relative; height: 100%; padding: 0 !important;
  overflow: hidden; border-radius: 18px !important; }
.st-key-fvmosaic [data-testid="stElementContainer"], .st-key-fvmosaic [data-testid="stHtml"] { position: static !important; }
.stApp .st-key-fvmosaic .fv-item { position: absolute; inset: 0; padding: 0; display: flex; flex-direction: column; align-items: stretch; justify-content: flex-end; border: 0; }
.stApp .st-key-fvmosaic .fv-media { position: absolute; inset: 0; border-radius: 0; }
.stApp .st-key-fvmosaic .fv-media > img { width: 100%; height: 100%; aspect-ratio: auto; transition: transform .6s cubic-bezier(.2,.7,.2,1) !important; }
.stApp .st-key-fvmosaic .fv-item:hover .fv-media > img { transform: scale(1.03) !important; }
.st-key-fvmosaic .fv-item:not(.no-media)::after { content: ""; position: absolute; inset: 0; pointer-events: none;
  background: linear-gradient(180deg, rgba(4,6,14,.18) 0, rgba(4,6,14,.12) 22%, rgba(4,6,14,.72) 56%, rgba(4,6,14,.94) 100%); }
.stApp .st-key-fvmosaic .fv-item-text { position: relative; z-index: 1; padding: 1.1rem 1.2rem 1.15rem; pointer-events: none; }
.st-key-fvmosaic .fv-item-text a { pointer-events: auto; }
.st-key-fvmosaic .fv-kicker .fv-ago { display: none; }
.stApp .st-key-fvmosaic .fv-headline { min-height: 0; margin: .35rem 0 0 !important; font-size: 1.12rem !important; line-height: 1.26 !important; padding-bottom: .06em !important; }
.stApp .st-key-fvmosaic .fv-lead .fv-headline { max-width: 24ch; font-size: clamp(1.7rem, 3.1vw, 2.7rem) !important; line-height: 1.08 !important; letter-spacing: -.03em !important; }
.st-key-fvmosaic .fv-lead .fv-item-text { padding: 1.8rem 1.9rem !important; }
.st-key-fvmosaic .fv-lead .fv-dek { max-width: 62ch; margin-top: .7rem; font-size: 1.02rem; -webkit-line-clamp: 2; }
.stApp .st-key-fvmosaic .fv-item:not(.no-media) :is(.fv-headline a, .fv-cat, .fv-src) { color: #fff !important; }
.stApp .st-key-fvmosaic .fv-item:not(.no-media) :is(.fv-kicker, .fv-echo, .fv-dek, .fv-tile-src, .fv-time) { color: rgba(255,255,255,.82) !important; }
.stApp .st-key-fvmosaic .fv-item:not(.no-media) .fv-headline a:hover { color: #cfdcff !important; }
/* sans photo : la carte prend la couleur de sa rubrique, le titre devient l'image */
.stApp .st-key-fvmosaic .fv-item.no-media { padding: 0; border: 0 !important; background: linear-gradient(200deg, color-mix(in srgb, var(--c) 30%, var(--fv-surface)), var(--fv-surface) 78%); }
.stApp .st-key-fvmosaic .layout-tile.no-media .fv-headline { font-size: 1.3rem !important; -webkit-line-clamp: 5; }
.stApp .st-key-fvmosaic .layout-tile.no-media .fv-dek { display: none; }
.stApp .st-key-fvmosaic [class*="st-key-fvactions_"] { position: absolute; z-index: 2; top: .7rem; right: .7rem; width: auto !important; padding: 0; gap: .3rem !important; opacity: 0; transition: opacity .18s; }
.stApp .st-key-fvmosaic [class*="st-key-fvactions_"] :is(button, a) { min-height: 2.1rem; padding: .2rem .6rem !important; border-radius: 9px; background: rgba(8,10,18,.78) !important; color: #fff !important; }
.stApp .st-key-fvmosaic > :hover [class*="st-key-fvactions_"], .st-key-fvmosaic [class*="st-key-fvactions_"]:focus-within { opacity: 1; }
/* un résumé ouvert : la carte s'agrandit, le texte passe sous la photo */
.stApp .st-key-fvmosaic > :has([class*="st-key-fvactions_open_"]) { grid-column: 1 / -1; grid-row: auto; height: auto; }
.st-key-fvmosaic:has([class*="st-key-fvactions_open_"]) { grid-auto-rows: minmax(15.5rem, auto); }
.stApp .st-key-fvmosaic > :has([class*="st-key-fvactions_open_"]) .fv-item { position: relative; min-height: 20rem; }
.stApp .st-key-fvmosaic [class*="st-key-fvactions_open_"] { position: static; opacity: 1; padding: 0 1.2rem 1rem; }
.st-key-fvmosaic [class*="st-key-fvactions_open_"], .st-key-fvmosaic .fv-summary { margin-inline: 1.2rem; }

/* Le fil : l'heure à gauche, comme sur un télex ; les boutons viennent quand on en a besoin */
.stApp [class*="st-key-fvcard_"] { padding: 0 !important; gap: 0 !important; border: 0 !important; border-bottom: 1px solid var(--fv-line) !important; border-radius: 0 !important; background: none !important; }
.stApp [class*="st-key-fvcard_"]:hover { background: var(--fv-hover) !important; }
.st-key-fvpanel_feed > :last-child [class*="st-key-fvcard_"] { border-bottom: 0 !important; }
.fv-item.layout-row, .fv-item.layout-row.has-thumb { display: grid; grid-template-columns: 4.4rem minmax(0, 1fr); gap: 0 1.1rem; align-items: start; padding: 1.05rem 1.3rem 1rem; }
.fv-item.layout-row.has-thumb { grid-template-columns: 4.4rem minmax(0, 1fr) 132px; }
.fv-when { padding-top: .1rem; }
.fv-when .fv-time { display: block; font: 600 1.05rem/1.25 var(--fv-sans); letter-spacing: -.01em; font-variant-numeric: tabular-nums; color: var(--fv-text); }
.fv-when .fv-ago { display: block; margin-top: .1rem; font-size: .74rem; line-height: 1.3; color: var(--fv-muted); }
.layout-row .fv-item-text { display: flex; flex-direction: column; min-width: 0; }
.stApp .layout-row .fv-headline { order: 1; margin: 0 !important; font-size: 1.12rem !important; line-height: 1.32 !important; text-wrap: pretty; }
.layout-row .fv-dek { order: 2; margin-top: .3rem; -webkit-line-clamp: 1; }
.layout-row .fv-kicker { order: 3; margin-top: .45rem; min-height: 1.7rem; }
.layout-row .fv-thumb { margin: 0; } .layout-row .fv-thumb > img { width: 132px; }
.stApp [class*="st-key-fvcard_"] [class*="st-key-fvactions_"]:not([class*="st-key-fvactions_open_"]) { position: absolute; z-index: 1; right: 1.1rem; bottom: .85rem; width: auto !important; gap: .15rem !important;
  opacity: 0; transition: opacity .15s; background: var(--fv-hover); border-radius: 8px; }
.stApp [class*="st-key-fvcard_"]:has(.fv-thumb) [class*="st-key-fvactions_"]:not([class*="st-key-fvactions_open_"]) { right: calc(132px + 2.3rem); }
.stApp [class*="st-key-fvcard_"]:hover [class*="st-key-fvactions_"], .stApp [class*="st-key-fvcard_"] [class*="st-key-fvactions_"]:focus-within { opacity: 1; }
.stApp [class*="st-key-fvactions_open_"] { padding: 0 1.3rem .8rem 6.8rem; }
[class*="st-key-fvcard_"] :is(.fv-summary, .fv-note-block) { margin-inline: 6.8rem 1.3rem; }
@media (min-width: 641px) { .stApp [data-testid="stColumn"]:has(.fv-sources) { align-self: stretch; }
  .stApp [data-testid="stColumn"]:has(.fv-sources) > div { position: sticky; top: 5.6rem; height: auto !important; } }
@media (hover: none) { .stApp [class*="st-key-fvactions_"] { opacity: 1 !important; } }

/* Les tuiles : la courbe occupe tout le bas de la carte, d'un bord à l'autre */
.fv-tile-groups { display: grid; grid-template-columns: repeat(12, minmax(0, 1fr)); gap: 0 1.6rem; }
.fv-tile-groups > div { grid-column: 1 / -1; min-width: 0; }
.fv-tile-groups > div[style="--n:2"], .fv-tile-groups > div[style="--n:1"] { grid-column: span 6; }
.stApp .fv-tile { grid-template-columns: minmax(0, 1fr) auto; grid-template-areas: "label delta" "value sub"; align-items: baseline; gap: .15rem .6rem;
  padding: 1rem 1.1rem 5.4rem !important; border-radius: 16px !important; }
.stApp .fv-tile.is-up, .stApp .fv-tile.is-down { background: var(--fv-surface) !important; }
.stApp .fv-tile > img { display: block !important; position: absolute; inset: auto 0 0 0; width: 100%; height: 4.9rem; object-fit: fill; transition: height .3s cubic-bezier(.2,.7,.2,1); }
.stApp .fv-tile:hover > img { height: 5.6rem; }
.stApp .fv-tile:not(:has(> img)) { padding-bottom: 1rem !important; }
.fv-tile-label { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.stApp .fv-tile-delta { justify-self: end; font-size: .9rem; white-space: nowrap; }
.fv-tile-groups > div[style="--n:5"] .fv-tile-sub { display: none; }
.stApp .fv-tile-sub { justify-self: end; margin: 0; padding: 0; border: 0; white-space: nowrap; }

/* La fiche : le cours en grand dans l'en-tête, le graphique sur toute la largeur */
.stApp .fv-hero.has-obj .fv-hero-aside:has(> .fv-float:only-child) { display: block; }
.stApp .fv-hero.has-obj .fv-float:only-child { display: flex; flex-wrap: wrap; align-items: baseline; gap: 0 1rem; }
.stApp .fv-float:only-child .fv-float-name { display: none; }
.stApp .fv-float:only-child .fv-float-value { font-size: clamp(2.6rem, 6vw, 4.6rem) !important; line-height: 1 !important; letter-spacing: -.045em !important; }
.stApp .fv-float:only-child .fv-float-delta { font-size: 1.35rem; }
.fv-stats { display: grid; grid-template-columns: repeat(var(--k, 5), minmax(0, 1fr)); margin: .2rem 0 0; border: 1px solid var(--fv-line); border-radius: 16px; overflow: hidden; background: var(--fv-line); gap: 1px; }
.fv-stats > div { padding: 1rem 1.1rem .95rem; background: var(--fv-surface); cursor: help; }
.fv-stats dt { min-height: 2.3em; font-size: .82rem; line-height: 1.3; color: var(--fv-muted); }
.fv-stats dd { margin: .2rem 0 0; font-size: 1.4rem; font-weight: 600; letter-spacing: -.02em; font-variant-numeric: tabular-nums; }
@media (max-width: 1000px) { .fv-stats { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .st-key-fvmosaic { grid-auto-rows: 13rem; } .st-key-fvmosaic > * { grid-column: span 3; } .st-key-fvmosaic > :first-child { grid-column: 1 / -1; }
  .st-key-fvmosaic > :last-child:nth-child(even) { grid-column: 1 / -1; } }
@media (max-width: 640px) {
  .st-key-fvmosaic { grid-auto-rows: 12.5rem; gap: .6rem !important; } .st-key-fvmosaic > *, .fv-tile-groups > div { grid-column: 1 / -1 !important; }
  .st-key-fvmosaic .fv-lead .fv-item-text { padding: 1.1rem !important; } .st-key-fvmosaic .fv-lead .fv-dek { display: none; }
  .fv-item.layout-row, .fv-item.layout-row.has-thumb { grid-template-columns: minmax(0, 1fr); padding: .9rem 1rem .3rem; }
  .fv-item.layout-row.has-thumb { grid-template-columns: minmax(0, 1fr) 84px; gap: 0 .9rem; } .layout-row .fv-thumb { grid-column: 2; grid-row: 1 / span 2; } .layout-row .fv-thumb > img { width: 84px; aspect-ratio: 1; }
  .fv-when { display: flex; align-items: baseline; gap: .5rem; padding: 0 0 .25rem; } .fv-when .fv-time { font-size: .84rem; }
  .stApp [class*="st-key-fvcard_"] [class*="st-key-fvactions_"] { position: static !important; padding: 0 .6rem .4rem !important; background: none !important; }
  .layout-row .fv-dek { display: none; } [class*="st-key-fvcard_"] :is(.fv-summary, .fv-note-block) { margin-inline: 1rem; }
  .stApp .fv-tile { grid-template-columns: minmax(0, 1fr); grid-template-areas: "label" "value" "delta"; padding: .8rem .85rem 3.6rem !important; }
  .stApp .fv-tile > img { height: 3.2rem; } .stApp .fv-tile-delta { justify-self: start; } .stApp .fv-tile-sub { display: none; }
}
@media (prefers-reduced-motion: reduce) { .stApp .fv-tile > img, .stApp .st-key-fvmosaic .fv-media > img { transition: none !important; transform: none !important; } }
/* une photo que le site d'origine refuse de donner : motion.js retire son cadre */
.fv-thumb.is-broken { display: none !important; }
.fv-item.has-thumb:has(.fv-thumb.is-broken) { grid-template-columns: 4.4rem minmax(0, 1fr) !important; }
.fv-media.is-broken { background: linear-gradient(200deg, #1f3a7a, #0b1020 75%) !important; } .fv-media.is-broken > img { visibility: hidden; }
@media (max-width: 640px) { .fv-item.has-thumb:has(.fv-thumb.is-broken) { grid-template-columns: minmax(0, 1fr) !important; } }
/* ==== Étape 66 : le grand écran ==========================================================================================
   Sur ordinateur, tout le site prend la largeur de la barre du haut, et l'en-tête de chaque page devient une scène : l'objet
   3D remplit la place qu'on lui donne (le moteur le cadre dans .fv-obj), le titre est à son échelle. */
@media (min-width: 1200px) {
  .stApp [data-testid="stMainBlockContainer"] { max-width: 1580px; padding-inline: clamp(3rem, 5vw, 5.5rem); }
  .stApp .fv-film { margin-inline: 0; }
  /* la barre du haut s'aligne sur les bords du contenu, quelle que soit la largeur de l'écran */
  header[data-testid="stHeader"] { --edge: calc(max(0px, (100% - 1580px) / 2) + clamp(3rem, 5vw, 5.5rem)); left: var(--edge); right: var(--edge); }
  .st-key-fvaccount { right: calc(max(0px, (100% - 1580px) / 2) + clamp(3rem, 5vw, 5.5rem) + 3.3rem); }
  .stApp .fv-hero.has-obj { grid-template-columns: minmax(0, .92fr) minmax(0, 1.08fr); min-height: clamp(25rem, 52vh, 36rem); margin-bottom: 1.6rem; border-radius: 24px; }
  .stApp .fv-hero.has-obj .fv-hero-copy { padding: 2rem 0 2rem 3.2rem; }
  .stApp .fv-hero.has-obj:has(.fv-hero-aside) .fv-hero-copy { padding-bottom: 1.8rem; }
  .stApp .fv-hero.has-obj .fv-hero-title { font-size: clamp(3.4rem, 5.3vw, 6rem) !important; line-height: .98 !important; letter-spacing: -.052em !important; text-wrap: balance; }
  .stApp .fv-hero.has-obj .fv-hero-dek { max-width: 42ch; margin-top: 1.1rem; font-size: 1.12rem; line-height: 1.5; }
  .stApp .fv-hero.has-obj .fv-hero-aside { padding: 0 0 2rem 3.2rem; }
  .stApp .fv-hero.has-obj .fv-float-value { font-size: 1.6rem; }
  .stApp .fv-hero.has-obj .fv-float:only-child .fv-float-value { font-size: clamp(5rem, 8vw, 8rem) !important; }
  .stApp .fv-hero.has-obj .fv-float:only-child .fv-float-delta { font-size: 1.8rem; }
  .stApp .fv-hero.has-obj .fv-obj { inset: 0 0 0 -3rem; }
  .stApp .fv-hero.has-obj .fv-obj-wrap:has(figcaption) .fv-obj { bottom: 1.6rem; }
  /* une page-outil : l'outil doit être visible dès l'arrivée, l'en-tête reste plus bas */
  .stApp .fv-hero.has-obj:has(:is([data-obj="stairs"], [data-obj="quiz"], [data-obj="duel"], [data-obj="books"], [data-obj="orb"], [data-obj="bell"], [data-obj="member"], [data-obj="gear"], [data-obj="console"])) { min-height: clamp(19rem, 36vh, 26rem); }
  .st-key-fvmosaic { grid-auto-rows: 18.5rem; }
  .stApp .fv-section h2 { font-size: 2rem !important; }
  /* le quiz : la question et ses quatre cartes tiennent sur un écran de portable */
  .stApp .fv-hero.has-obj:has([data-obj="quiz"]) { min-height: 13rem; margin-bottom: 1rem; }
  .stApp .fv-hero.has-obj:has([data-obj="quiz"]) .fv-hero-copy { padding-block: 1rem; }
  .stApp .fv-hero.has-obj:has([data-obj="quiz"]) .fv-hero-title { font-size: 3.2rem !important; }
}
/* ==== Étape 67 : les objets photographiés (scene3d.photo, photos.js) ====================================================
   Une image posée sur le sol de l'en-tête ; une toile de la même taille la remplace pendant qu'elle pivote. */
.fv-photo { cursor: pointer; touch-action: pan-y; user-select: none; -webkit-user-select: none; }
.fv-photo.can-turn { cursor: grab; } .fv-photo.can-turn:active { cursor: grabbing; }
.fv-photo-img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: contain; object-position: 50% 100%; }
.fv-photo-canvas { position: absolute; pointer-events: none; }
.fv-hero.has-obj:has(.fv-photo) { --fv-px: 74%; --fv-py: 84%; }
kbd { display: inline-block; min-width: 1.5em; padding: .1em .4em; border: 1px solid var(--fv-line-strong); border-bottom-width: 2px; border-radius: 5px; background: var(--fv-surface);
  color: var(--fv-text); font: 600 .78em/1.4 "Inter", var(--fv-sans); text-align: center; }
/* Le bouton « Partager » : le même dessin que les liens d'action de Streamlit, à côté desquels il est posé */
.fv-share { display: inline-flex; align-items: center; gap: .45rem; min-height: 32px; margin: 0; padding: .25rem .5rem; border: 0; border-radius: 8px;
  background: none; color: var(--fv-text); font: 500 .875rem/1.4 "Inter", var(--fv-sans); cursor: pointer; }
.st-key-fvq_actions { align-items: center; }
.fv-share::before { content: ""; width: 1.05em; height: 1.05em; background: currentColor;
  mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23000' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M12 15V3M8 7l4-4 4 4M5 12v7a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-7'/%3E%3C/svg%3E") center / contain no-repeat; }
.fv-share:hover { background: var(--fv-hover, color-mix(in srgb, var(--fv-text) 7%, transparent)); }
.fv-share:focus-visible { outline: 2px solid var(--fv-brand); outline-offset: 2px; }
.fv-share.is-done { color: var(--fv-up); }
/* Sur téléphone, les chiffres clés vont deux par deux : la suite de la page arrive plus vite */
@media (max-width: 640px) { .stApp .fv-kpis.fv-kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: .6rem; }
  .stApp .sp-big .fv-kpis.fv-kpis { grid-template-columns: minmax(0, 1fr); gap: 0; }
  .stApp .fv-kpi { padding: .85rem .9rem; } .stApp .fv-kpis.fv-kpis .fv-kpi-value { font-size: clamp(1.05rem, 5.2vw, 1.4rem) !important; } }
/* La liste des cryptomonnaies sur téléphone : deux lignes par pièce (nom et cours, capitalisation et 24 h) ; le reste est sur sa fiche */
@media (max-width: 640px) {
  .stApp .fvcoin-rows .fv-table tbody tr { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: center; gap: 0 .8rem; padding: .55rem .95rem .7rem; }
  .stApp .fvcoin-rows .fv-table tbody td { display: block; padding: 0 !important; border: 0; text-align: right; }
  .stApp .fvcoin-rows .fv-table tbody td::before { content: none !important; }
  .stApp .fvcoin-rows .fv-table tbody td:first-child { text-align: left; }
  .stApp .fvcoin-rows .fv-table tbody td:nth-child(2) { font-weight: 600; }
  .stApp .fvcoin-rows .fv-table tbody td:nth-child(3) { grid-row: 2; grid-column: 2; }
  .stApp .fvcoin-rows .fv-table tbody td:nth-child(6) { grid-row: 2; grid-column: 1; text-align: left; font-weight: 400; color: var(--fv-muted); }
  .stApp .fvcoin-rows .fv-table tbody td:nth-child(n+4):not(:nth-child(6)) { display: none !important; } }
.stApp ul.fvq-crumbs { margin: 0 !important; padding: 0 !important; }
@media (max-width: 640px) { .stApp [data-testid="stHorizontalBlock"]:has(.fvq-crumbs, .fvcoin-crumb) { row-gap: .5rem !important; }
  .stApp :has(> .fvq-crumbs), .stApp :has(> .fvcoin-crumb) { min-height: 0; } }
.stApp .fv-hero-aside > .fv-float:only-child { max-width: none; overflow: visible; }  /* un seul cours : un grand nombre n'est jamais rogné */
/* Les définitions en bulle (engine.js, installTips) */
.fv-tip { position: fixed; z-index: 1000001; left: 0; top: 0; width: max-content; max-width: min(300px, calc(100vw - 24px)); padding: .7rem .85rem;
  border-radius: 12px; background: #0d1a3a; color: #fff; font: 450 .84rem/1.45 "Inter", var(--fv-sans); box-shadow: 0 10px 30px rgba(5, 12, 32, .28);
  pointer-events: none; visibility: hidden; opacity: 0; transition: opacity .12s; }
.fv-tip.is-on { visibility: visible; opacity: 1; }
@media (prefers-color-scheme: dark) { .fv-tip { border: 1px solid rgba(255, 255, 255, .16); } }
[data-tip] { cursor: help; }
/* Le repère « Depuis ta dernière visite » du fil (engine.js) */
.st-key-fvpanel_feed[data-fresh]::before { content: attr(data-fresh); display: block; box-sizing: border-box; width: 100%; padding: .7rem 1.1rem; border-bottom: 1px solid var(--fv-line);
  color: var(--fv-brand); font: 600 .86rem/1.4 "Inter", var(--fv-sans); }
.st-key-fvpanel_feed .stVerticalBlock.stVerticalBlock[data-known] { border-top: 2px solid var(--fv-brand) !important; }   /* sous ce trait bleu : déjà là à la visite d'avant */
.sp-keys { margin-left: .8rem; font-size: .86rem; color: var(--fv-muted); }
@media (hover: none), (max-width: 900px) { .sp-keys { display: none; } }
/* une place boursière : un point sur le globe, son nom et sa séance */
.fv-spot { position: absolute; left: 0; top: 0; z-index: 3; width: 0; height: 0; padding: 0; border: 0; background: none; cursor: pointer; transition: opacity .2s ease; --tone: var(--fv-muted); }
.fv-spot[data-tone="up"] { --tone: var(--fv-up); } .fv-spot[data-tone="down"] { --tone: var(--fv-down); }
.fv-spot.is-away { opacity: 0; pointer-events: none; }
.fv-spot i { position: absolute; left: -7px; top: -7px; width: 14px; height: 14px; border: 2.5px solid #fff; border-radius: 50%; background: var(--tone); box-shadow: 0 1px 4px rgb(0 0 0 / .4); transition: scale .15s ease; }
.fv-spot i::after { content: ""; position: absolute; inset: -13px; }   /* une cible assez large pour le doigt */
.fv-spot:hover i, .fv-spot:focus-visible i { scale: 1.3; }
.fv-spot span { position: absolute; left: 0; top: 0; transition: transform .25s cubic-bezier(.2,0,0,1), opacity .15s ease; padding: .22rem .55rem; border: 1px solid var(--fv-line); border-radius: 8px; white-space: nowrap;
  background: var(--fv-surface); color: var(--fv-text); font: 600 .8rem/1.25 "Inter", var(--fv-sans); box-shadow: 0 2px 10px rgb(0 0 0 / .16); }
.fv-spot em { font-style: normal; color: var(--tone); font-variant-numeric: tabular-nums; }
.fv-spot.is-quiet:not(:hover, :focus-visible) span { opacity: 0; }   /* pas de place libre : l'étiquette attend le survol */
.fv-spot:is(:hover, :focus-visible) { z-index: 4; } .fv-spot:is(:hover, :focus-visible) span { border-color: var(--tone); }
.fv-spot:focus-visible { outline: 0; } .fv-spot:focus-visible i { outline: 3px solid var(--fv-brand); outline-offset: 2px; }
/* un livre du glossaire : toute sa tranche se clique */
.fv-spot.is-zone { left: -1.6rem; top: -5.5rem; width: 3.2rem; height: 11rem; border-radius: 8px; }
.fv-spot.is-zone:focus-visible { outline: 3px solid var(--fv-brand); }
/* les pièces : une photo et, dessous, le nom, le cours et la variation */
.fv-coins3d { position: absolute; inset: 1rem 1.4rem 2.6rem 0; display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); align-items: end; }
.fv-coins3d[data-count="3"] { grid-template-columns: minmax(0, 1fr) minmax(0, 1.35fr) minmax(0, 1fr); }
.fv-coin3d { display: grid; grid-template-rows: minmax(0, 1fr) auto; height: 100%; min-width: 0; }
.stApp .fv-hero.has-obj .fv-coin3d .fv-obj { position: relative; inset: auto; width: 100%; height: 100%; margin: 0; }
.fv-coins3d[data-count="3"] .fv-coin3d:not(:first-child) .fv-photo { scale: .94; transform-origin: 50% 100%; }
.fv-coins3d[data-count="3"] .fv-coin3d:first-child { order: 2; } .fv-coins3d[data-count="3"] .fv-coin3d:nth-child(2) { order: 1; } .fv-coins3d[data-count="3"] .fv-coin3d:nth-child(3) { order: 3; }
.fv-coin3d p { display: grid; gap: .1rem; margin: .5rem 0 0 !important; text-align: center; line-height: 1.3; font-size: .95rem; color: var(--fv-text); }
.fv-coin3d p b { font-weight: 700; } .fv-coin3d p span, .fv-coin3d p em { font-style: normal; font-variant-numeric: tabular-nums; }
.fv-coin3d em.up { color: var(--fv-up); } .fv-coin3d em.down { color: var(--fv-down); } .fv-coin3d em { color: var(--fv-muted); font-weight: 600; }
/* ==== Étape 68 : les couleurs de la marque dans les surfaces, des panneaux au lieu de cases ==============================
   Le fond est un bleu nuit (sombre) ou un blanc bleuté (clair) : les cartes se détachent par leur teinte, plus par un
   contour. Une famille de chiffres partage un seul panneau, séparée par des filets. */
.fv-card, .fv-kpi, .fv-tile, .fv-table-wrap, .fv-start, .sp, .wd, [class*="st-key-fvpanel_"], [class*="st-key-fvbox_"], [class*="st-key-fvchart_"] {
  border-color: light-dark(transparent, #1a2443) !important; border-radius: 18px !important;
  box-shadow: 0 1px 2px light-dark(rgba(20, 42, 98, .06), transparent), 0 10px 30px -18px light-dark(rgba(20, 42, 98, .22), transparent) !important; }
.fv-start { background: var(--fv-surface); }
.fv-section { margin-top: 3.2rem; } .fv-section::after { content: none; }
[data-testid="stDialog"] [role="dialog"] { background: var(--fv-surface); border: 1px solid var(--fv-line); }
/* une famille d'instruments : un panneau, son nom en tête */
.fv-tile-groups { gap: 1rem; margin-top: .4rem; }
.fv-tile-groups > div { overflow: hidden; border-radius: 18px; border: 1px solid light-dark(transparent, #1a2443); background: var(--fv-surface);
  box-shadow: 0 1px 2px light-dark(rgba(20, 42, 98, .06), transparent), 0 10px 30px -18px light-dark(rgba(20, 42, 98, .22), transparent); }
.fv-tile-groups .fv-group { margin: 0; padding: .85rem 1.2rem .1rem; font-size: .95rem; color: var(--fv-text); }
.stApp .fv-tile-groups .fv-tiles { display: grid; grid-template-columns: repeat(var(--n), minmax(0, 1fr)) !important; gap: 0 !important; margin: 0; }
.stApp .fv-tile-groups .fv-tile { border: 0 !important; border-radius: 0 !important; box-shadow: inset 1px 0 0 var(--fv-line) !important; transform: none !important; }
.stApp .fv-tile-groups .fv-tile:first-child { box-shadow: none !important; }
.stApp .fv-tile-groups .fv-tile:hover { background: var(--fv-hover) !important; }
/* les variations par durée : une bande, une barre à la même échelle */
.fvq-perf { display: grid; grid-template-columns: repeat(var(--n), minmax(0, 1fr)); overflow: hidden; border: 1px solid light-dark(transparent, #1a2443); border-radius: 18px; background: var(--fv-surface); }
.fvq-perf > div { display: flex; flex-direction: column; gap: .3rem; padding: 1rem 1.1rem; font-size: 1.15rem; font-weight: 600; font-variant-numeric: tabular-nums; box-shadow: inset 1px 0 0 var(--fv-line); }
.fvq-perf > div:first-child { box-shadow: none; }
.fvq-perf small { font-size: .8rem; font-weight: 500; color: var(--fv-muted); }
.fvq-perf i { display: block; width: var(--w); height: 6px; margin-top: .3rem; border-radius: 3px; background: var(--c, var(--fv-faint)); }
/* la fiche */
.fvq-fresh { margin: 0; color: var(--fv-muted); font-size: .88rem; } .st-key-fvq_actions > :has(.fvq-fresh) { margin-right: auto; }
.stApp .fvq-targets dl { grid-template-columns: repeat(2, minmax(0, 1fr)); }
[class*="st-key-fvq_head_"] { padding: .3rem .3rem 0; } [class*="st-key-fvq_head_"] .fv-quote-big { margin: 0; }
.stApp [class*="st-key-fvq_head_"] .fv-quote-big b { font-size: 2.2rem !important; } [class*="st-key-fvq_head_"] small { font-size: .9rem; }
.stApp dl.fv-plain { padding: .4rem 1.5rem !important; border: 1px solid light-dark(transparent, #1a2443); border-radius: 18px; background: var(--fv-surface); }
.fv-plain div { grid-template-columns: minmax(9rem, .8fr) 2.4fr; padding: 1.05rem 0; } .fv-plain div:last-child { border-bottom: 0; }
[data-testid="stHtml"]:has(> .fv-card + .fv-card) { display: grid; gap: 1rem; }
.fv-range-bar { height: 10px; border-radius: 5px; } .fv-range-bar i { top: -5px; height: 20px; } .fv-range { font-size: .86rem; }
.fv-stats { border-color: light-dark(transparent, #1a2443); border-radius: 18px; } .fv-stats.is-facts dt { min-height: 0; } .fv-stats.is-facts > div { cursor: default; }
.st-key-fvbox_analysis { margin-top: .2rem; padding: 1.2rem 1.4rem !important; background: var(--fv-brand-soft) !important; }
/* le brief */
.fv-edition { display: flex; gap: 0; margin: 1.5rem 0 0; } .fv-edition > div { padding: 0 1.4rem; border-left: 1px solid var(--fv-line-strong); } .fv-edition > div:first-child { padding-left: 0; border: 0; }
.fv-edition dt { font-size: .82rem; color: var(--fv-muted); } .fv-edition dd { margin: .1rem 0 0; font-size: 1.3rem; font-weight: 600; letter-spacing: -.02em; }
.stApp .fv-topics li { grid-template-columns: 1.7rem minmax(6rem, 1fr) minmax(0, 1.5fr) 9.5rem; align-items: center; padding-block: .62rem; } .fv-topics small { text-align: right; font-size: .82rem; }
.fv-topic-bar { position: relative; height: 10px; border-radius: 5px; background: var(--fv-sunken); } .fv-topic-bar i { display: block; height: 100%; border-radius: 5px; background: var(--fv-brand); }
.fv-topic-bar u { position: absolute; top: -3px; width: 3px; height: 16px; margin-left: -1px; border-radius: 2px; background: var(--fv-text); box-shadow: 0 0 0 2px var(--fv-surface); }
.stApp a.fv-word.is-brand { position: relative; display: flex; flex-direction: column; min-height: 24.4rem; padding: 1.5rem 1.6rem; overflow: hidden; border: 0; border-radius: 18px; color: #fff; text-decoration: none;
  background: linear-gradient(165deg, #2a5cf0, #1537a8); }
.stApp .fv-word.is-brand :is(small, p, h3) { color: #fff !important; } .stApp .fv-word.is-brand small { font-size: .9rem; } .stApp .fv-word.is-brand h3 { font-size: 2rem !important; letter-spacing: -.03em; } .stApp .fv-word.is-brand p { font-size: 1.02rem; }
.fv-word.is-brand img { position: absolute; right: .6rem; bottom: -.4rem; width: 11.5rem; transition: transform .25s cubic-bezier(.2,.7,.2,1); } .fv-word.is-brand:hover img { transform: translateY(-5px); }
.fv-word.is-brand span { margin-top: auto; font-weight: 600; } .fv-word.is-brand:hover span { text-decoration: underline; text-underline-offset: .2em; }
/* le glossaire : la lettre à gauche, les définitions sur deux colonnes */
.stApp .fv-word.is-wide { position: relative; padding: 1.4rem 1.6rem; border: 0 !important; border-radius: 18px; background: linear-gradient(120deg, #2a5cf0, #1537a8); }
.fv-card.is-letter { display: grid; grid-template-columns: 4.5rem minmax(0, 1fr); padding: 1.5rem 1.6rem; }
.fv-card.is-letter .fv-letter { margin: 0; padding: 0; border: 0; font-size: 2.6rem; font-weight: 600; line-height: 1; letter-spacing: -.04em; }
.fv-gloss { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1.4rem 2.6rem; } .fv-gloss dt { margin: 0; font-size: 1.02rem; }
/* la carte des performances du monde : cinq colonnes, toute la largeur */
@media (min-width: 1001px) { .fv-heat:not(:has(.fv-heat-row > :nth-child(6))) .fv-heat-row { grid-template-columns: repeat(5, minmax(0, 1fr)); }
  .st-key-fvchart_coin { position: relative; } .st-key-fvchart_coin .st-key-coin_period { position: absolute; z-index: 2; top: 1.35rem; right: 1.2rem; width: auto !important; } }
.fv-cell { border-radius: 9px; } .stApp ol.sp-race { margin: 0 !important; padding: 0 !important; }
.stApp ul.fvcoin-pills { margin-left: 0 !important; padding-left: 0 !important; }
[data-testid="stProgressBarTrack"] { background-color: light-dark(#d5def0, #1e2947); }
/* l'accueil : la ligne des marchés en panneau ; la colonne de droite démarre à la hauteur de la liste */
@media (min-width: 901px) { .stApp .fv-home-mkts { overflow: hidden; border: 1px solid light-dark(transparent, #1a2443); border-radius: 18px; background: var(--fv-surface); }
  .stApp .fv-home-mkts a { padding: 1rem 1.3rem !important; } .stApp .fv-home-mkts a:first-child { padding-left: 1.3rem !important; } .stApp .fv-home-mkts a:hover { background: var(--fv-hover); }
  .stApp [data-testid="stColumn"]:has(.fv-sources) { padding-top: 7rem; } }
/* les réglages d'un simulateur */
.st-key-fvbox_inputs { margin: .4rem 0 .6rem; padding: 1.3rem 1.5rem 1.1rem !important; }
/* le pied de page : un bloc bleu nuit, le nom du site posé sur son bord */
.fv-footer { position: relative; margin-top: 4.5rem; padding: 2.6rem 2.8rem 1.8rem; overflow: hidden; border: 0; border-radius: 28px; color-scheme: dark; color: #f0f4ff;
  --fv-text: #f0f4ff; --fv-muted: #aebbdc; --fv-line: rgba(255, 255, 255, .14); --fv-brand: #8fb0ff; background: linear-gradient(180deg, #0f1c48, #0a1230); }
.stApp .fv-footer-giant { margin: 1.6rem 0 0; font-weight: 700; background: linear-gradient(180deg, #3b6cff, #15307f 92%); -webkit-background-clip: text; background-clip: text; }
.stApp .fv-footer .fv-wordmark em { color: #8fb0ff; background: none; -webkit-text-fill-color: currentColor; }
@media (max-width: 1000px) { .stApp .fv-tile-groups .fv-tiles { grid-template-columns: repeat(2, minmax(0, 1fr)) !important; } .stApp .fv-tile-groups .fv-tile { box-shadow: 0 0 0 .5px var(--fv-line) !important; }
  .fvq-perf { grid-template-columns: repeat(auto-fit, minmax(7.5rem, 1fr)); } .fvq-perf > div { box-shadow: 0 0 0 .5px var(--fv-line); } }
@media (max-width: 640px) { .fv-footer { padding: 1.6rem 1.2rem 1.3rem; border-radius: 20px; } .fv-section { margin-top: 2rem; }
  .stApp dl.fv-plain { padding: .2rem 1rem !important; } .fv-plain div { grid-template-columns: 1fr; padding: .9rem 0; } .fvq-perf { grid-template-columns: repeat(2, minmax(0, 1fr)); } .fvq-perf > div { padding: .8rem .9rem; } :is(.fvq-perf, .sp-strip) > div:last-child:nth-child(odd) { grid-column: 1 / -1; }
  .fv-edition { margin-top: 1rem; } .fv-edition > div { padding: 0 .9rem; } .fv-edition dd { font-size: 1.05rem; }
  .stApp .fv-topics li { grid-template-columns: 1.4rem minmax(0, 1fr) auto; } .fv-topic-bar { display: none; } .stApp a.fv-word.is-brand { min-height: 17rem; } .fv-word.is-brand p { margin-bottom: 6.2rem !important; } .fv-word.is-brand img { width: 8.5rem; }
  .fv-card.is-letter, .fv-gloss { grid-template-columns: minmax(0, 1fr); } .fv-card.is-letter { gap: .8rem; padding: 1.1rem 1rem; } .fv-gloss { gap: 1rem; } .stApp .fv-word.is-wide { min-height: 0; }
  .sp-board { padding: 1rem 1rem .3rem; border-radius: 16px; } .st-key-fvbox_inputs { padding: 1rem 1rem .8rem !important; } }
@media (prefers-reduced-motion: reduce) { .fv-word.is-brand img { transition: none; } .fv-word.is-brand:hover img { transform: none; } }
/* ==== Étape 71 : l'accueil raccourci sur téléphone ======================================================================
   Il faisait douze écrans, et la première dépêche n'arrivait qu'au bas du deuxième. Rien ne glisse de côté (étape 46) : on resserre,
   et ce qui est déjà dit ailleurs sur le même écran ne l'est plus deux fois. */
@media (max-width: 640px) {
  .stApp:has(.fv-film) .fv-tape { margin-bottom: 0; }
  /* la ville : plus basse, ses six entreprises sans courbe ; les marchés défilent déjà juste au-dessus */
  .stApp .fv-film-obj { min-height: 12.5rem; }
  .stApp .fv-film-head { padding: .85rem 1rem 0; }
  .stApp .fv-film-title { font-size: 1.35rem !important; }
  .stApp .fv-film-kicker { margin-top: .15rem !important; font-size: .82rem !important; }
  .stApp .fv-film-cards { height: 5rem; }
  .stApp .fv-film-scene { padding-block: .4rem; }
  .stApp .fv-film ol.fv-film-strip { gap: .35rem; margin: .45rem .8rem .8rem !important; }
  .fv-film-strip img, .fv-chip-gap { display: none !important; }
  .stApp .fv-film-strip button { gap: 0; padding: .3rem .5rem; align-content: center; }
  .stApp .fv-home-news:not(:has(li)) { display: none; }
  /* les outils : la recherche et les filtres sur une ligne, la langue et « Actualiser » sur l'autre */
  .stApp .st-key-fvplace { margin: -.5rem 0 -.3rem; }
  .stApp .st-key-fvtoolbar { row-gap: .3rem; }
  .stApp .st-key-fvtoolbar > div:first-child { flex: 1 1 11rem; }
  .stApp .st-key-fvtoolbar > :last-child { margin-left: auto; }
  .stApp .st-key-fvtoolbar > :last-child button { width: 44px; padding: 0; }
  .stApp .st-key-fvtoolbar > :last-child button p { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  .stApp .st-key-fvtrends { max-height: 44px !important; margin-top: -.3rem; overflow: hidden; }   /* les premières : ce qui tient sur une ligne */
  .stApp .st-key-fvtrends > :first-child { display: none; }
  .stApp:has(.st-key-fvmosaic) .fv-section { margin: .3rem 0 -.3rem !important; }
  /* la une : une grande photo, puis les autres titres en lignes */
  .stApp .st-key-fvmosaic { grid-auto-rows: auto; gap: .5rem !important; }
  .stApp .st-key-fvmosaic > :first-child { height: 17.5rem; }
  .stApp .st-key-fvmosaic > :first-child:has([class*="st-key-fvactions_open_"]) { height: auto; }
  .stApp .st-key-fvmosaic .layout-tile.layout-tile { position: relative; display: block; min-height: 6.6rem; padding: .75rem 7.4rem .75rem 1rem; background: var(--fv-surface); }
  .stApp .st-key-fvmosaic .layout-tile.layout-tile.no-media { padding-right: 1rem; }
  .stApp .st-key-fvmosaic .layout-tile.layout-tile::after { display: none; }
  .stApp .st-key-fvmosaic .layout-tile.layout-tile .fv-media { inset: 0 0 -8px auto; width: 6.6rem; }
  .stApp .st-key-fvmosaic .layout-tile.layout-tile .fv-item-text { padding: 0 !important; }
  .stApp .st-key-fvmosaic .layout-tile .fv-kicker { flex-wrap: wrap; gap: 0 .6rem; }
  .stApp .st-key-fvmosaic .layout-tile.layout-tile .fv-headline { margin: .15rem 0 .2rem !important; font-size: 1rem !important; line-height: 1.28 !important; -webkit-line-clamp: 4; }
  .stApp .st-key-fvmosaic .layout-tile.layout-tile:not(.no-media) .fv-headline a { color: var(--fv-text) !important; }
  .stApp .st-key-fvmosaic .layout-tile.layout-tile:not(.no-media) .fv-cat { color: var(--c) !important; }
  .stApp .st-key-fvmosaic .layout-tile.layout-tile:not(.no-media) :is(.fv-kicker, .fv-echo, .fv-tile-src, .fv-time) { color: var(--fv-muted) !important; }
  .stApp .st-key-fvmosaic [class*="st-key-fvactions_"] :is(button, a) { min-width: 44px; min-height: 44px; }
  /* la photo et le titre ouvrent l'article : il reste « Résumé » (et « Garder »), au coin de la photo */
  .stApp .st-key-fvmosaic [class*="st-key-fvtile_"] [class*="st-key-fvactions_"]:not([class*="st-key-fvactions_open_"]) { top: auto; right: .3rem; bottom: .3rem; gap: .2rem !important; }
  .stApp .st-key-fvmosaic [class*="st-key-fvtile_"] [class*="st-key-fvactions_"] > :first-child { display: none; }
  /* « Tu débutes ? » : trois cases côte à côte */
  .stApp .fv-start { margin: .4rem 0 0; padding: .7rem .8rem .8rem; }
  .fv-start header { align-items: center; margin-bottom: .4rem; }
  .stApp .fv-start h2 { font-size: 1rem; }
  .stApp .fv-start ol { grid-template-columns: repeat(3, minmax(0, 1fr)); gap: .4rem; }
  .stApp .fv-start a { flex-direction: column; gap: .3rem; padding: .6rem .3rem; text-align: center; }
  .fv-start img { width: 56px; height: 44px; }
  .fv-start b { font-size: .8rem; line-height: 1.25; }
  .fv-start small { display: none; }
  /* le fil : les boutons au bout de la ligne de la source, « Lire » en icône (le titre ouvre déjà l'article) */
  .stApp .layout-row .fv-headline { display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 4; overflow: hidden; font-size: 1.05rem !important; line-height: 1.3 !important; }
  .st-key-fvpanel_feed .fv-item.layout-row.layout-row { padding: .75rem 1rem .6rem; }
  .st-key-fvpanel_feed .fv-kicker { min-height: 2rem; padding-right: 8.6rem; row-gap: 0; }
  .st-key-fvpanel_feed .has-thumb .fv-kicker { padding-right: 1.4rem; column-gap: .5rem; }
  .st-key-fvpanel_feed [class*="st-key-fvcard_"]:not(:has([class*="st-key-fvactions_"] > :nth-child(3), [class*="st-key-fvactions_open_"])) .fv-thumb { margin-bottom: 2.3rem; }   /* la place des boutons, sous la photo */
  .stApp .st-key-fvpanel_feed [class*="st-key-fvactions_"]:not([class*="st-key-fvactions_open_"]):not(:has(> :nth-child(3))) {
    position: absolute !important; right: .5rem; bottom: .1rem; padding: 0 !important; gap: 0 !important; }
  .stApp .st-key-fvpanel_feed [class*="st-key-fvactions_"] :is(button, a) { padding-inline: .5rem !important; }
  .stApp .st-key-fvpanel_feed [class*="st-key-fvactions_"]:not([class*="st-key-fvactions_open_"]):not(:has(> :nth-child(3))) > :first-child p { display: none; }
  /* les chiffres du fil, les raccourcis, le pied de page */
  .stApp .fv-card:has(> .fv-sources) { display: none; }
  .fv-gos { grid-template-columns: repeat(3, minmax(0, 1fr)); gap: .5rem; margin: .5rem 0 1rem; }
  .fv-gos .fv-go small { display: none; }
  .fv-gos .fv-go-pic { height: 4.9rem; margin-bottom: .5rem; padding: .5rem; } .fv-gos .fv-go-pic img { max-height: 3.8rem; }
  .stApp .fv-gos a.fv-go { padding-bottom: .65rem; } .fv-gos .fv-go b { padding: 0 .3rem; font-size: .84rem; text-align: center; }
  .fv-footer { margin-top: 2rem; }
  .stApp .fv-footer-giant { display: none; }
  .fv-footer-top { gap: .8rem; }
  .fv-footer-links { grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 0 .6rem; }
  .fv-footer-legal { gap: 0 1.2rem; margin-top: 0; }
}
</style>

"""


# Streamlit ne donne le thème choisi (propriété color-scheme) qu'à .stApp et à la barre latérale. Les dialogues
# (« Rechercher ») et les menus déroulants sont rendus hors de .stApp, à la racine de la page, restée sans thème :
# light-dark() y prenait la couleur claire (la barre de recherche restait blanche en thème sombre). Ce script recopie
# le thème de .stApp sur <html>, dont ils héritent, et le suit quand le visiteur en change (menu ⋮ ou système) :
# Streamlit change alors la classe de .stApp, sans relancer le script Python.
THEME_SYNC_JS = """<script>(() => {
  const app = document.querySelector('.stApp');
  if (!app || app.dataset.fvThemeSync) return;
  app.dataset.fvThemeSync = '1';
  const sync = () => { document.documentElement.style.colorScheme = getComputedStyle(app).colorScheme; };
  sync();
  new MutationObserver(sync).observe(app, {attributes: true, attributeFilter: ['class']});
})();</script>"""

# L'infobulle des graphiques (Vega : « Date / Cours ») est posée à la racine de la page, en position fixe. À la souris,
# elle disparaît quand le pointeur quitte le graphique ; au doigt, rien ne la referme : après un appui, elle restait à
# l'écran en défilant et d'une page à l'autre. Elle se referme donc dès qu'on fait défiler la page ou qu'on touche
# ailleurs que sur un graphique (lien, menu, autre page…).
CHART_TIP_JS = """<script>(() => {
  if (window.fvChartTip) return;
  window.fvChartTip = 1;
  const hide = () => document.getElementById('vg-tooltip-element')?.classList.remove('visible');
  const opts = {capture: true, passive: true};
  addEventListener('scroll', hide, opts);
  addEventListener('pointerdown', (e) => {
    if (!e.target.closest?.('.vega-embed, [data-testid="stVegaLiteChart"]')) hide();
  }, opts);
  addEventListener('popstate', hide);
})();</script>"""


# La feuille de style est servie comme un fichier (static/fv-theme.css), que le navigateur garde : avant l'étape 45,
# ses 150 Ko repartaient du serveur à CHAQUE clic (177 Ko par clic mesurés sur téléphone). Le fichier est réécrit au
# démarrage s'il a changé ; « ?v= » change avec son contenu (jamais une copie périmée). Si le dossier n'est pas
# inscriptible, la feuille reste dans la page, comme avant. La page attend la feuille (au plus 2,5 s) avant de
# s'afficher : jamais de page sans style.
_CSS_BODY = CSS.strip().removeprefix("<style>").removesuffix("</style>")
# dans un fichier servi sous app/static/, les adresses des polices sont relatives à ce dossier
_CSS_FILE = (_CSS_BODY.replace('url("app/static/', 'url("').replace("url('app/static/", "url('")
             .replace("url(app/static/", "url("))
CSS_VERSION = __import__("hashlib").sha256(_CSS_FILE.encode()).hexdigest()[:12]


def _publish_css() -> bool:
    path = Path(__file__).resolve().parent / "static" / "fv-theme.css"
    try:
        if not path.is_file() or path.read_text(encoding="utf-8") != _CSS_FILE:
            path.write_text(_CSS_FILE, encoding="utf-8")
        return True
    except OSError:
        return False


CSS_LINKED = _publish_css()
# Streamlit retire les balises link de st.html : c'est le script qui pose la feuille dans l'en-tête de la page, une
# seule fois (une nouvelle version remplace l'ancienne une fois chargée). La page reste cachée jusqu'au chargement de
# la feuille (au plus 2,5 s) : jamais de page sans style.
CSS_LINK = (
    '<style>html:not(.fv-css-ok) [data-testid="stMain"] { visibility: hidden; }</style>'
    "<script>(() => {"
    "const root = document.documentElement, done = () => root.classList.add('fv-css-ok');"
    f"const href = 'app/static/fv-theme.css?v={CSS_VERSION}', old = document.getElementById('fv-theme-css');"
    "if (old && old.getAttribute('href') === href) { done(); return; }"
    "const link = Object.assign(document.createElement('link'), { id: 'fv-theme-css', rel: 'stylesheet', href });"
    "link.onload = () => { done(); if (old) old.remove(); }; link.onerror = done;"
    "if (old) old.id = ''; document.head.appendChild(link); setTimeout(done, 2500);"
    "})()</script>"
)


def inject_css() -> None:
    """Ajoute la feuille de style à la page (à appeler une fois par exécution, dans app.py), avec la barre de lecture et
    l'intro de la visite (guide 31). Cet élément reste en place d'une page à l'autre : l'intro ne se rejoue pas."""
    st.html((CSS_LINK if CSS_LINKED else CSS) + THEME_SYNC_JS + CHART_TIP_JS + '<span id="fv-top"></span><div class="fv-progress" aria-hidden="true"></div>'
            f'<div class="fv-intro" aria-hidden="true"><div class="fv-intro-inner"><img src="{LOGO_URI}" alt="">'
            '<span class="fv-intro-word">Fin<em>Veille</em></span><i class="fv-intro-line"></i>'
            f'<span class="fv-intro-by">{esc(SLOGAN)}</span></div></div>',
            unsafe_allow_javascript=True)


# --- Petites fonctions de mise en forme --------------------------------------------------------


def esc(text: str | None) -> str:
    """Protège un texte avant de l'insérer dans du HTML (sinon un titre contenant <script> serait exécuté)."""
    return html.escape(text or "", quote=True)


def md_code(text, limit: int = 40) -> str:
    """Un texte venu de l'adresse, rendu inoffensif dans du Markdown (st.warning…) : coupé, sans accent grave,
    entre accents graves (un `[lien](https://…)` s'affiche alors tel quel au lieu d'un lien)."""
    return "`" + str(text or "").replace("`", "")[:limit] + "`"


def safe_url(url: str | None) -> str:
    """N'accepte que les liens web : un lien « javascript:… » pourrait exécuter du code."""
    return esc(url) if url and url.startswith(("http://", "https://")) else "#"


def domain_of(url: str) -> str:
    """Le nom de domaine d'une adresse (sans « www. »), ou une chaîne vide."""
    url = url or ""
    return (urlparse(url if "//" in url else f"//{url}").hostname or "").removeprefix("www.").lower()


def fallback_icon(domain: str) -> str:
    """Petite icône neutre (la première lettre du domaine sur un fond gris doux), en `data:` : jamais d'adresse
    externe, donc aucune requête du navigateur quand le vrai logo n'a pas pu être récupéré."""
    letter = domain[:1].upper() if domain[:1].isalnum() else "?"
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" '
           'fill="#e2e7f0"/><text x="32" y="44" font-family="Arial,sans-serif" font-size="34" font-weight="600" '
           f'text-anchor="middle" fill="#566176">{letter}</text></svg>')
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def favicon_url(url: str, icons: Mapping[str, str] | None = None) -> str:
    """Logo (favicon) du site d'une adresse. `icons` : {domaine: image en `data:`} déjà récupérée par le serveur
    (ui.favicons) ; sans elle, ou pour un domaine absent, l'icône neutre. Jamais d'adresse externe : le navigateur
    du visiteur ne contacte aucun tiers (son adresse IP n'est pas envoyée à Google)."""
    domain = domain_of(url)
    return esc((icons or {}).get(domain) or fallback_icon(domain))


def fr_number(value: float, decimals: int = 2) -> str:
    """Nombre à la française : 8 012,34 (espace fine insécable pour les milliers, virgule décimale)."""
    text = f"{value:,.{decimals}f}"
    return text.replace(",", "\u202f").replace(".", ",").replace("-", "−")  # \u202f : espace fine insécable ; « − » : le vrai signe moins


def fr_date(moment: datetime) -> str:
    """« samedi 10 octobre 2026 ». (On évite locale.setlocale, qui dépend de la configuration du système.)"""
    return f"{_DAYS[moment.weekday()]} {moment.day} {_MONTHS[moment.month - 1]} {moment.year}"


def fr_day(moment) -> str:
    """« 9 octobre » (accepte une date ou un datetime)."""
    return f"{moment.day} {_MONTHS[moment.month - 1]}"


# Couleurs des séries des graphiques : ordre fixe, jamais recyclé (4 séries au plus, au-delà : « Autres »).
# Validées par le script de la méthode dataviz sur les deux fonds de carte (#ffffff et #0c111d) : séparation pour
# les daltoniens ΔE 8,4 (cible 8), vision normale ΔE 19,8 (plancher 15), contraste ≥ 3:1 sur les deux fonds.
SERIES_COLORS = ["#3987e5", "#d95926", "#199e70", "#c98500"]
REFERENCE = NEUTRAL  # la série de comparaison (CAC 40, sommes versées…) : en gris, elle ne vole pas la vedette


def clock(moment: datetime) -> str:
    """Heure locale (Paris) : « 14:32 » aujourd'hui, « 9 oct. 18:40 » sinon."""
    local = moment.astimezone(DISPLAY_TZ)
    if local.date() == datetime.now(DISPLAY_TZ).date():
        return local.strftime("%H:%M")
    return f"{local.day} {_MONTHS_SHORT[local.month - 1]} {local:%H:%M}"


def time_ago(published: datetime) -> str:
    """« il y a 5 min », « il y a 3 h », « il y a 2 j »."""
    minutes = int((datetime.now(timezone.utc) - published).total_seconds() // 60)
    if minutes < 60:
        return f"il y a {max(minutes, 0)} min"
    if minutes < 24 * 60:
        return f"il y a {minutes // 60} h"
    return f"il y a {minutes // (24 * 60)} j"


# un prix « temps réel » plus vieux que 10 minutes (marché fermé, source en panne) n'en est plus un
LIVE_MAX_AGE = 10 * 60


def quotes_note(us_live: bool = True) -> str:
    """La légende des tableaux de cours : ce qui est en temps réel et ce qui est différé. `us_live` : faux sans la clé
    Finnhub, les actions américaines sont alors différées comme les autres."""
    if us_live:
        return ("Cours : temps réel pour la crypto et les actions américaines, différés d'environ 15 min pour les "
                "autres places.")
    return "Cours : temps réel pour la crypto, différés d'environ 15 min pour les actions et les indices."


def share_button(title: str, text: str = "") -> str:
    """Le bouton « Partager » (étape 67) : la feuille de partage du téléphone, ou le lien copié sur ordinateur (engine.js)."""
    return (f'<button type="button" class="fv-share" data-share-title="{esc(title)}" data-share-text="{esc(text)}">'
            '<span aria-live="polite">Partager</span></button>')


def _span(quote) -> str:
    """La période de la variation affichée : la séance, ou 24 heures pour une cryptomonnaie (son marché ne ferme jamais)."""
    return "sur 24 h" if getattr(quote, "group", "") == "Crypto" else "sur la séance"


def freshness(quote, now: datetime | None = None) -> str:
    """La fraîcheur d'un cours (Quote ou Coin), en quelques mots :
    « temps réel » (source en temps réel, dernier prix de moins de 10 min), « à 15:42 » (heure du dernier cours connu,
    heure de Paris), « clôture du 9 déc. » (dernier cours d'un autre jour), « différé 15 min » (Yahoo, séance du jour,
    sans l'heure exacte du cours). `asof`, `live` et `history` sont lus avec getattr : un objet sans eux convient."""
    now = now or datetime.now(timezone.utc)
    today = now.astimezone(DISPLAY_TZ).date()
    asof = getattr(quote, "asof", None)
    if asof is None:
        if getattr(quote, "live", False):
            return "temps réel"
        history = getattr(quote, "history", None)
        if history is not None and len(history) and hasattr(history.index[-1], "date"):
            day = history.index[-1].date()
            if day < today:
                return f"clôture du {day.day} {_MONTHS_SHORT[day.month - 1]}"
        return "différé 15 min"
    if asof.tzinfo is None:
        asof = asof.replace(tzinfo=timezone.utc)
    if getattr(quote, "live", False) and (now - asof).total_seconds() <= LIVE_MAX_AGE:
        return "temps réel"
    local = asof.astimezone(DISPLAY_TZ)
    if local.date() == today:
        return f"à {local:%H:%M}"
    return f"clôture du {local.day} {_MONTHS_SHORT[local.month - 1]}"


def exchange_status(now: datetime) -> list[tuple[str, str, bool]]:
    """Pour chaque place boursière : (ville, heure locale, séance ouverte ?)."""
    rows = []
    for city, zone, opens, closes in EXCHANGES:
        local = now.astimezone(ZoneInfo(zone))
        is_open = local.weekday() < 5 and opens <= local.time() < closes  # lundi = 0 … vendredi = 4
        rows.append((city, local.strftime("%H:%M"), is_open))
    return rows


# --- Blocs d'interface ------------------------------------------------------------------------


def sessions_html(now: datetime, current: str | None = None) -> str:
    """Les places boursières : point vert = séance ouverte (le texte le dit aussi). L'heure et l'état sont ensuite
    tenus à jour dans le navigateur (static/fv3d/motion.js, attributs data-fv-…) : la page n'a pas à se redessiner.
    `current` : la ville de la place racontée, mise en avant (classe is-current)."""
    def classes(city: str, is_open: bool) -> str:
        return " ".join(filter(None, ["is-open" if is_open else "", "is-current" if city == current else ""]))

    items = "".join(
        f'<li class="{classes(city, is_open)}" data-fv-tz="{zone}" data-fv-open="{opens.hour * 60 + opens.minute}" '
        f'data-fv-close="{closes.hour * 60 + closes.minute}"><b>{city}</b> <time>{hour}</time> '
        f'<span class="fv-state">{"ouverte" if is_open else "fermée"}</span></li>'
        for (city, zone, opens, closes), (_, hour, is_open) in zip(EXCHANGES, exchange_status(now))
    )
    return f'<ul class="fv-sessions" aria-label="Places boursières">{items}</ul>'


def float_tile(quote, animate: bool = True) -> str:
    """Une tuile de cours « flottante » de l'en-tête : nom, cours, variation de la séance, courbe sur un mois."""
    month_change = quote.change_over(21)
    trend = direction(quote.change).removeprefix("fv-")
    summary = f"{quote.name} : {price(quote.last)}, {signed(quote.change, quote.unit)} {_span(quote)}"
    return (
        f'<a class="fv-float is-{trend}" href="{fiche_url(quote.symbol)}" target="_self" title="{esc(summary)}">'
        f'<span class="fv-float-name">{esc(quote.name)}</span>'
        f'<span class="fv-float-value">{price(quote.last)}</span>'
        f'<span class="fv-float-delta">{change(quote.change, quote.unit)}</span>'
        f'<img src="{sparkline_uri(quote.history.tail(22).tolist(), direction(month_change), 104, 36, animate)}" '
        f'alt="Un mois : {esc(signed(month_change, quote.unit))}"></a>'
    )


def title_html(title: str, accent: str = "", animate: bool = True) -> str:
    """Le grand titre d'un en-tête. Animé : chaque mot dans un cache (il monte à son tour), la fin d'un bloc.
    Les espaces restent du texte entre les mots : un lecteur d'écran lit la phrase normalement."""
    if not animate:
        return f'{esc(title)}{f" <em>{esc(accent)}</em>" if accent else ""}'
    words = esc(title).split()
    head = " ".join(f'<span class="fv-hw"><span style="--i:{i}">{word}</span></span>' for i, word in enumerate(words))
    return head + (f' <em class="fv-hw-em" style="--n:{len(words)}">{esc(accent)}</em>' if accent else "")


def hero_html(title: str, dek: str, eyebrow: str = "", accent: str = "", quotes=(), extra: str = "",
              classes: str = "", art_name: str | None = None, obj: str = "", mini: str | None = None) -> str:
    """L'en-tête « héros » d'une page (guide 29) : le décor (deux halos qui dérivent, la ligne de cours signature),
    le sur-titre, le grand titre (la fin `accent` en dégradé de marque), la phrase d'introduction et, à droite, des
    tuiles de cours flottantes (`quotes`) ou l'illustration de la page (`art_name`, voir art.py). Depuis l'étape 33,
    la droite revient à la maquette 3D de la page (`obj`, scene3d.page_object) et les tuiles passent sous le titre."""
    import art

    live = "is-live" in classes  # en-tête redessiné chaque minute : décor immobile
    aside = "".join(float_tile(quote, animate=not live) for quote in quotes)
    spot = "" if aside or not art_name else (f'<div class="fv-hero-spot" aria-hidden="true">'
                                              f'<img src="{art.spot(art_name)}" alt=""></div>')
    if obj:
        spot = ""
    classes = " ".join(filter(None, ["fv-hero", "has-aside" if aside or spot else "", "has-obj" if obj else "", classes]))
    scenery = ('<div class="fv-hero-art" aria-hidden="true"><i class="fv-aurora a1"></i><i class="fv-aurora a2"></i>'
               f'<img class="fv-hero-line" src="{art.signature_line(not live)}" alt=""></div>')
    return (
        f'<header class="{classes}"{" data-fv-stage" if obj else ""}>{scenery}<div class="fv-hero-copy">'
        + (f'<div class="fv-eyebrow{" is-live" if live else ""}">{esc(eyebrow)}</div>' if eyebrow else "")
        # sur téléphone, la photo de l'objet à côté du titre, à la place de la scène 3D (étape 63)
        + (f'<img class="fv-hero-mini" src="{esc(mini)}" alt="" loading="lazy">' if mini else "")
        + f'<h1 class="fv-hero-title">{title_html(title, accent, animate=not live)}</h1>'
        + f'<p class="fv-hero-dek">{dek}</p>{extra}</div>'
        + (f'<div class="fv-hero-aside" role="group" aria-label="Les marchés en un coup d\'œil">{aside}</div>'
           if aside else spot)
        + (f'<div class="fv-hero-obj">{obj}</div>' if obj else "")
        + "</header>"
    )


def credit_html() -> str:
    """Le badge de l'accueil : le site est l'œuvre d'un étudiant (lien vers la page « À propos »)."""
    initials = "".join(part[0] for part in AUTHOR.split()[:2])
    return (f'<a class="fv-credit" href="./about"><span class="fv-credit-avatar" aria-hidden="true">{esc(initials)}</span>'
            f'<span>Créé par un étudiant, <b>{esc(AUTHOR)}</b></span></a>')


def tidy(title: str) -> str:
    """Un titre dont la ponctuation double (« : », « ? », « % »…) ne passe jamais seule à la ligne, ni la fin d'un nombre (« 1 100 »)."""
    return re.sub(r"(?<=\d) (?=\d{3}\b)", "\u00a0", re.sub(r" ([%?!:;»€])", "\u00a0\\1", title))


def _plural(count: int, words: str) -> str:
    """« 1 valeur », « 3 valeurs » ; « 2 autres sources » : chaque mot prend la marque du pluriel."""
    return f"{count} {' '.join(w + 's' for w in words.split()) if count > 1 else words}"


# Ce que le récit de l'accueil dit de chaque place : (« Le … » devant le verbe, nom de l'indice dans les accroches,
# la ville dont l'horloge est mise en avant, l'accroche de l'actualité, la maquette pour les lecteurs d'écran)
STORY_PLACES = {
    "france": ("Le CAC 40", "du CAC 40", "Paris", "Ce qui fait l'actualité",
               "La maquette du CAC 40 : une tour par valeur, sa hauteur suit son poids dans l'indice, son toit est vert "
               "si elle monte, rouge si elle baisse."),
    "canada": ("Le S&P/TSX", "du S&P/TSX 60", "Toronto", "Ce qui fait l'actualité au Canada",
               "La maquette du S&P/TSX 60 : ses 40 plus grandes valeurs, une tour par valeur, sa hauteur suit la taille "
               "de l'entreprise, son toit est vert si elle monte, rouge si elle baisse."),
    "usa": ("Le Dow Jones", "à Wall Street", "New York", "Ce qui fait l'actualité dans le monde",
            "La maquette de Wall Street : les 30 valeurs du Dow Jones et cinq géants de la tech, une tour par valeur, "
            "sa hauteur suit la taille de l'entreprise, son toit est vert si elle monte, rouge si elle baisse."),
}
FUND_SYMBOLS = {"XIU.TO": "XIU"}  # l'indice de secours : un fonds, dont le cours n'est pas un niveau d'indice


def story_session(index, members, town: str, now: datetime) -> tuple[str, date | None]:
    """De quelle séance parlent les chiffres, et à quel temps le dire : (« live », « closed » ou « past », date).

    La date est le dernier jour de l'historique des cours. « live » : la séance du jour, pas encore close (présent,
    avec l'heure) ; « closed » : celle du jour, close ; « past » : une séance précédente (avant l'ouverture, le week-end,
    un jour férié). Avant, le récit datait toujours les chiffres du moment présent : à 8 h, il donnait la séance de la
    veille comme celle du jour. Historique sans dates, ou place inconnue : « live », comme avant."""
    session = None
    for quote in ([index] if index is not None else []) + list(members or []):
        stamps = quote.history.index
        if len(stamps) and hasattr(stamps[-1], "date"):
            session = stamps[-1].date()
            break
    exchange = next((e for e in EXCHANGES if e[0] == town), None)
    if session is None or exchange is None:
        return "live", session
    local = now.astimezone(ZoneInfo(exchange[1]))
    if session < local.date():
        return "past", session
    return ("closed" if local.time() >= exchange[3] else "live"), session


# --- L'affiche de l'accueil (guide 41) -------------------------------------------------------------------------------
# La première chose qu'on voit en arrivant : un grand aplat bleu, le nom du site en lettres géantes qui montent, et
# dessous la séance en chiffres (l'indice de la place choisie, Wall Street ou Paris, le bitcoin) avec la une du moment.
# Les nombres roulent jusqu'à leur valeur (motion.js, classe fv-odo) ; le reste ne bouge pas.
POSTER_OTHERS = {"monde": ("^GSPC", "^STOXX50E"), "afrique": ("^GSPC", "BTC-USD"), "usa": ("^STOXX50E", "BTC-USD"),
                 "canada": ("^GSPC", "BTC-USD"), "france": ("^GSPC", "BTC-USD")}


def poster_spark(values: list[float]) -> str:
    """La courbe d'un mois, en blanc sur le bleu de l'affiche (une image : st.html refuse le SVG intégré)."""
    values = [float(v) for v in values][-23:]
    if len(values) < 2:
        return ""
    low, high = min(values), max(values)
    span = (high - low) or 1
    w, h = 200, 56
    points = " ".join(f"{i * w / (len(values) - 1):.1f},{h - 6 - (v - low) / span * (h - 12):.1f}"
                      for i, v in enumerate(values))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" preserveAspectRatio="none">'
           f'<polyline points="{points}" fill="none" stroke="#fff" stroke-width="2.6" stroke-linejoin="round" '
           'stroke-linecap="round" vector-effect="non-scaling-stroke"/></svg>')
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def poster_html(index, members=(), others=(), lead=None, echoes: int = 0, now: datetime | None = None,
                place: str = "france") -> str:
    """L'affiche de l'accueil : `index` (l'indice de la place), `members` (ses valeurs, pour compter les hausses),
    `others` (deux autres cours mis en avant), `lead` (la une du moment) et `echoes` (le nombre d'autres sources)."""
    name, _, town, _, _ = STORY_PLACES.get(place, STORY_PLACES["france"])
    moment = now or datetime.now(timezone.utc)
    local = moment.astimezone(DISPLAY_TZ)
    day = fr_date(local).rsplit(" ", 1)[0].capitalize()
    state, session = story_session(index, members, town, moment)
    live = state == "live"
    when = (f"{day}, {local:%H} h {local:%M}" if live else f"{day}, à la clôture" if state == "closed"
            else f"Séance du {_DAYS[session.weekday()]} {fr_day(session)}")
    if index is not None:
        move = index.change
        verbs = ("progresse de", "recule de", "est stable, à") if live else ("a progressé de", "a reculé de",
                                                                              "est resté stable, à")
        verb = verbs[0 if move >= 0.05 else 1 if move <= -0.05 else 2]
        summary = f"{name} {verb} {fr_number(abs(move) if abs(move) >= 0.05 else move)} %."
    else:
        summary = "Les marchés, en direct."
    if members:
        rising = sum(1 for quote in members if quote.change > 0)
        summary += f" {_plural(rising, 'valeur')} en hausse, {len(members) - rising} en baisse."

    def cell(quote) -> str:
        trend = "up" if quote.change >= 0.005 else "down" if quote.change <= -0.005 else "flat"
        spark = poster_spark(list(quote.history))
        image = f'<img class="fv-poster-spark" src="{spark}" alt="">' if spark else ""
        label = "Le S&P/TSX 60" if FUND_SYMBOLS.get(quote.symbol) else quote.name
        return (f'<a class="fv-poster-cell" href="{fiche_url(quote.symbol)}" target="_self">'
                f'<span class="fv-poster-label">{esc(label)}</span>'
                f'<span class="fv-poster-value fv-odo">{price(quote.last)}</span>'
                f'<span class="fv-poster-chg is-{trend}">{signed(quote.change, quote.unit)}</span>{image}</a>')

    if lead is not None:
        more = f"<em>Reprise par {_plural(echoes, 'autre source')}.</em>" if echoes else ""
        first = (f'<a class="fv-poster-cell is-lead" href="#fv-fil" target="_self"><span class="fv-poster-label">'
                 f'Ce qui fait l\'actualité</span><strong>{esc(lead.title)}</strong>{more}</a>')
    else:
        first = '<div class="fv-poster-cell is-lead"><strong>Toute la finance qui compte, en un seul site.</strong></div>'
    cells = "".join(cell(quote) for quote in [index, *others] if quote is not None)
    return (f'<section class="fv-poster" data-place="{esc(place)}" aria-label="La séance en bref">'
            '<h1 class="fv-poster-mast" aria-label="FinVeille"><span aria-hidden="true">Fin</span>'
            '<span aria-hidden="true">Veille</span></h1>'
            f'<p class="fv-poster-sum"><b>{esc(when)}</b> {esc(summary)}</p>'
            f'<div class="fv-poster-row">{first}{cells}</div></section>')


FILM_ZONES = {"monde": ("Monde", "des géants mondiaux", "du monde"),
              "usa": ("États-Unis", "du Dow Jones", "des États-Unis"),
              "canada": ("Canada", "du S&P/TSX 60", "du S&P/TSX 60"), "france": ("France", "du CAC 40", "du CAC 40"),
              "afrique": ("Afrique", "des grandes valeurs africaines", "d'Afrique")}
FILM_SUBS = {"jour": "{n} entreprises {among} à suivre : les plus grosses, les plus fortes hausses et les plus fortes baisses.",
             "taille": "Les {n} plus grosses entreprises {among}, et leur séance.",
             "hausse": "Les {n} plus fortes hausses {among} sur la séance.",
             "baisse": "Les {n} plus fortes baisses {among} sur la séance."}
FILM_SORTS = {"jour": "Le mix du jour", "taille": "Les plus grosses", "hausse": "Les hausses", "baisse": "Les baisses"}


def film_members(place: str) -> dict[str, tuple[str, str]]:
    """Les entreprises d'une zone du film : symbole -> (nom, pays ou secteur)."""
    from core import market

    if place == "afrique":
        from core import africa

        return africa.members()
    rows = market.WORLD if place == "monde" else market.PLACES.get(place, market.PLACES["france"])[3]
    return {symbol: (name, extra) for symbol, name, extra in rows}


def film_stars(quotes, place: str = "monde", sort: str = "jour", count: int = 6) -> list[tuple[str, object, str]]:
    """Les entreprises du film, dans l'ordre des scènes. « jour » : les deux plus grosses, puis les deux plus fortes
    hausses et les deux plus fortes baisses (sans doublon) ; « taille », « hausse », « baisse » : les six premières de ce
    classement. Rend [(nom, cours, rôle)]."""
    import scene3d

    weights, default = scene3d.CITY_WEIGHTS.get(place, scene3d.CITY_WEIGHTS["monde"])
    members = film_members(place)
    known = [q for q in quotes or () if q is not None and q.symbol in members]
    of = FILM_ZONES.get(place, FILM_ZONES["monde"])[2]
    heavy = sorted(known, key=lambda q: -weights.get(q.symbol, default))
    ranked = sorted(known, key=lambda q: q.change, reverse=True)
    where = (lambda q: f", {members[q.symbol][1]}") if place in ("monde", "afrique") else (lambda q: "")
    nth = ["La plus grosse", "La 2ᵉ plus grosse", "La 3ᵉ", "La 4ᵉ", "La 5ᵉ", "La 6ᵉ"]
    if sort == "taille":
        picks = [(q, f"{nth[i]} capitalisation {of}{where(q)}") for i, q in enumerate(heavy[:count])]
    elif sort == "hausse":
        picks = [(q, f"Hausse n° {i + 1} {of}{where(q)}") for i, q in enumerate(ranked[:count])]
    elif sort == "baisse":
        picks = [(q, f"Baisse n° {i + 1} {of}{where(q)}") for i, q in enumerate(ranked[::-1][:count])]
    else:
        picks = [(q, f"{nth[i]} capitalisation {of}{where(q)}") for i, q in enumerate(heavy[:2])]
        picks += [(q, f"{'La plus forte' if i == 0 else 'La 2ᵉ plus forte'} hausse {of}{where(q)}")
                  for i, q in enumerate(ranked[:2]) if q.change > 0]
        picks += [(q, f"{'La plus forte' if i == 0 else 'La 2ᵉ plus forte'} baisse {of}{where(q)}")
                  for i, q in enumerate(ranked[::-1][:2]) if q.change < 0]
    seen, stars = set(), []
    for quote, role in picks:
        if quote.symbol not in seen:
            seen.add(quote.symbol)
            stars.append((members[quote.symbol][0], quote, role))
    return stars[:count]


def film_html(index, quotes=(), place: str = "monde", sort: str = "jour", now: datetime | None = None,
              headlines=(), markets=()) -> str:
    """Le haut de l'accueil (guide 41). À gauche, le film du jour : les entreprises du jour en immeubles (hauteur : la
    taille de l'entreprise, toit : sa séance) ; la caméra passe de l'une à l'autre (4 s chacune), un bandeau dit qui
    elle est. Tout se clique : un immeuble ou une pastille montre l'entreprise, le bandeau ouvre sa fiche
    (static/fv3d/motion.js, installFilm). À droite : les titres du moment et les grands marchés."""
    import scene3d

    zone, among, _ = FILM_ZONES.get(place, FILM_ZONES["monde"])
    town = STORY_PLACES.get(place, STORY_PLACES["france"])[2]
    now = now or datetime.now(timezone.utc)
    local = now.astimezone(DISPLAY_TZ)
    state, session = story_session(index, quotes, town, now)
    day = fr_date(local).rsplit(" ", 1)[0].capitalize() if state != "past" or session is None else \
        f"{_DAYS[session.weekday()].capitalize()} {fr_day(session)}"
    stars = film_stars(quotes, place, sort)
    if not stars:
        return ""
    weights, default = scene3d.CITY_WEIGHTS.get(place, scene3d.CITY_WEIGHTS["monde"])

    def month(quote) -> float:
        return quote.change_over(21) if len(quote.history) > 21 else 0.0

    cards, chips = [], []
    for i, (tower, quote, role) in enumerate(stars):
        tone = "up" if quote.change >= 0 else "down"
        # une seule séance connue (Lagos, BRVM, Casablanca) : pas de variation sur un mois, plutôt qu'un faux 0 %
        facts = [f'sur un mois : {change(month(quote), quote.unit)}'] if len(quote.history) > 21 else [esc(quote.group)]
        cards.append(
            f'<a class="fv-film-scene{" is-active" if i == 0 else ""}" data-pose="n:{esc(tower)}" href="{fiche_url(quote.symbol)}" '
            f'target="_self" aria-hidden="{"false" if i == 0 else "true"}"><span class="fv-film-who">'
            f'<span class="fv-film-role">{esc(role)}</span><span class="fv-film-name">{esc(tower)}</span>'
            f'<span class="fv-film-facts">{", ".join(facts)}</span></span><span class="fv-film-figs"><b>{price(quote.last)}</b>'
            f'<span class="fv-film-chg is-{tone}">{esc(signed(quote.change))}</span></span>'
            f'<span class="fv-film-go">Voir la fiche</span></a>')
        spark = sparkline_uri(quote.history.tail(22).tolist(), direction(month(quote)), 64, 22) if len(quote.history) > 21 else ""
        chips.append(
            f'<li><button type="button" data-scene="{i}"{" class=is-active" if i == 0 else ""} '
            f'aria-label="{esc(tower)}, {esc(signed(quote.change))}"><span class="fv-chip-name">{esc(tower)}</span>'
            + (f'<img src="{spark}" alt="">' if spark else '<span class="fv-chip-gap"></span>')
            + f'<span class="fv-chip-chg is-{tone}">{esc(signed(quote.change))}</span></button></li>')
    towers = [{"n": tower, "w": weights.get(quote.symbol, default), "c": round(quote.change, 2)} for tower, quote, _ in stars]
    members, chosen = film_members(place), {quote.symbol for _, quote, _ in stars}
    rest = sorted((q for q in quotes or () if q is not None and q.symbol in members and q.symbol not in chosen),
                  key=lambda q: -weights.get(q.symbol, default))[:2 * len(stars)]
    crowd = [{"n": members[q.symbol][0], "w": weights.get(q.symbol, default), "c": round(q.change, 2)} for q in rest]
    act = {"type": "film", "keyed": True, "hint": "Cliquer : la montrer", "hintAll": "Cliquer sur un immeuble"}
    model = scene3d.vitrine("skyline", {"towers": towers, "crowd": crowd, "act": act},
                            "Les entreprises du jour en immeubles : la hauteur suit leur taille, le toit est vert si "
                            "elles montent, rouge si elles baissent.", classes="fv-film-obj")
    badge = "En direct" if state == "live" else "Clôture"
    index_pill = ""
    if index is not None:
        index_pill = (f'<a class="fv-film-index" href="{fiche_url(index.symbol)}" target="_self">{esc(index.name)} '
                      f'<b>{price(index.last)}</b> {change(index.change, index.unit)}</a>')
    film = (f'<div class="fv-film" data-fv-stage data-place="{esc(place)}" aria-label="Les entreprises du jour : choisis-en une">'
            f'<div class="fv-film-head"><div><h1 class="fv-film-title">Les entreprises du jour</h1>'
            f'<p class="fv-film-kicker">{esc(zone)}, {esc(day[:1].lower() + day[1:])} ({badge.lower()})</p>'
            f'<p class="fv-film-sub">{esc(FILM_SUBS.get(sort, FILM_SUBS["jour"]).format(n=len(stars), among=among))}</p></div>'
            f'<div class="fv-film-tools">{index_pill}</div></div>'
            f'{model}<div class="fv-film-cards" aria-live="polite">{"".join(cards)}</div>'
            f'<ol class="fv-film-strip" aria-label="Choisir une entreprise">{"".join(chips)}</ol></div>')
    side = ""
    if headlines or markets:  # sous la ville : les titres côte à côte, puis les grands marchés sur une ligne
        items = "".join(
            f'<li><a href="{esc(a.url)}" target="_blank" rel="noopener"><span class="fv-home-meta">'
            f'{esc(a.source)}, {a.published.astimezone(DISPLAY_TZ):%H:%M}</span><span class="fv-home-head">{esc(a.title)}</span></a></li>'
            for a in headlines)
        rows = "".join(
            f'<a href="{fiche_url(q.symbol)}" target="_self"><span>{esc(q.name)}</span><b>{price(q.last)}</b>'
            f'<span class="fv-film-chg is-{"up" if q.change >= 0 else "down"}">{esc(signed(q.change, q.unit))}</span></a>'
            for q in markets)
        side = (f'<aside class="fv-home-news" aria-label="Les titres du moment et les marchés">'
                + (f'<h2 class="fv-home-label">À lire maintenant</h2><ul>{items}</ul>' if items else "")
                + (f'<h2 class="fv-home-label">Marchés</h2><div class="fv-home-mkts">{rows}</div>' if rows else "")
                + ('<a class="fv-home-all" href="#fv-fil">Toutes les dépêches</a>' if items else "") + "</aside>")
    return f'<section class="fv-home{" has-news" if side else ""}">{film}{side}</section><span id="fv-fil"></span>'


def story_html(index, cac40=(), lead=None, echoes: int = 0, now: datetime | None = None, city: dict | None = None,
               place: str = "france") -> str:
    """L'accueil raconte la séance, un chapitre par écran de défilement (guide 32) : l'indice de la place (le CAC 40
    par défaut, ou le Canada, les États-Unis), la plus forte hausse, la plus forte baisse, puis l'histoire du jour.
    La maquette de la place (`city`, scene3d.city_data) est posée à côté : sa caméra suit le chapitre
    (static/fv3d/motion.js, vitrines.js). `cac40` : les valeurs de la place, quelle qu'elle soit.

    Les chiffres sont ceux du moment ; sans les cours des valeurs, les chapitres hausse et baisse sont omis."""
    name, short, town, news_kicker, model_label = STORY_PLACES.get(place, STORY_PLACES["france"])
    local = (now or datetime.now(timezone.utc)).astimezone(DISPLAY_TZ)
    day = fr_date(local).rsplit(" ", 1)[0].capitalize()  # « Mardi 20 octobre »
    state, session = story_session(index, cac40, town, now or datetime.now(timezone.utc))
    live = state == "live"
    if live:
        when = f"{day}, {local:%H} h {local:%M}"
    elif state == "closed":
        when = f"{day}, à la clôture"
    else:  # « Séance du jeudi 5 novembre »
        when = f"Séance du {_DAYS[session.weekday()]} {fr_day(session)}"

    def chapter(kind: str, label: str, kicker: str, title: str, body: str, first: bool = False) -> tuple[str, str]:
        tag = "h1" if first else "h2"
        return label, (f'<article class="fv-ch{" is-active" if first else ""}" data-kind="{kind}" '
                       f'aria-hidden="{"false" if first else "true"}"><p class="fv-ch-kicker">{kicker}</p>'
                       f'<{tag} class="fv-story-title">{title}</{tag}>{body}</article>')

    chapters = []
    if index is not None:
        move = index.change
        verb = (("progresse de", "recule de", "est stable, à") if live else
                ("a progressé de", "a reculé de", "est resté stable, à"))[0 if move >= 0.05 else 1 if move <= -0.05 else 2]
        amount = (f'<span class="fv-odo">{fr_number(abs(move))}</span>\u202f%' if abs(move) >= 0.05
                  else f'<span class="fv-odo">{fr_number(move)}</span>\u202f%')
        fund = FUND_SYMBOLS.get(index.symbol)
        if fund:  # le fonds de secours suit le S&P/TSX 60 : on ne parle pas de points, son cours n'est pas un niveau
            name = "Le S&P/TSX\u00a060"
            trades = "s'échange" if live else "a terminé"
            text = f"D'après son fonds {fund}, qui {trades} à {price(index.last)}\u202f$."
        else:
            text = f"Il s'établit à {price(index.last)} points." if live else f"Il a terminé à {price(index.last)} points."
        title = f'{esc(name)} {verb} <span class="fv-move is-{"up" if move >= 0 else "down"}">{amount}</span>'
    else:
        title, text = "Les marchés, en direct.", ""
    if cac40:
        rising = sum(1 for quote in cac40 if quote.change > 0)
        text += f" {_plural(rising, 'valeur')} en hausse, {len(cac40) - rising} en baisse."
    chapters.append(chapter("overview", "La séance", when, title,
                            f'<p class="fv-ch-text">{esc(text.strip())}</p>'
                            f'{sessions_html(now or datetime.now(timezone.utc), town)}', first=True))
    ranked = sorted(cac40, key=lambda quote: quote.change, reverse=True)
    for kind, label, kicker, movers in (("up", "Hausse", f"La plus forte hausse {short}", ranked[:3]),
                                        ("down", "Baisse", f"La plus forte baisse {short}", ranked[::-1][:3])):
        if not movers:
            continue
        top, others = movers[0], movers[1:]
        title = (f'{esc(top.name)}, <span class="fv-move is-{"up" if top.change >= 0 else "down"}">'
                 f'<span class="fv-odo">{"+" if top.change > 0 else "−" if top.change < 0 else ""}'
                 f'{fr_number(abs(top.change))}</span>\u202f%</span>')
        follow = " et ".join(f"{esc(q.name)} ({signed(q.change)})" for q in others)
        body = f'<p class="fv-ch-text">{"Puis " if kind == "down" else "Derrière : "}{follow}.</p>' if follow else ""
        chapters.append(chapter(kind, label, esc(kicker), title, body))
    if lead is not None:
        echo = f"Reprise par {_plural(echoes, 'autre source')}. " if echoes else ""
        chapters.append(chapter("news", "L'actualité", news_kicker,
                                f'<span class="fv-story-headline">{esc(lead.title)}</span>',
                                f'<p class="fv-ch-text">{echo}Le détail, les autres dépêches et leurs sources sont '
                                'juste en dessous.</p><a class="fv-story-cta" href="#fv-fil">Lire les dépêches</a>'))
    rail = "".join(f'<li{" class=is-active" if i == 0 else ""}><button type="button">{esc(label)}</button><i></i></li>'
                   for i, (label, _) in enumerate(chapters))
    model = ""
    if city:
        import scene3d

        model = scene3d.vitrine("city", city, model_label, classes="fv-story-obj")
    return (f'<section class="fv-story{" has-obj" if model else ""}" data-place="{esc(place)}" '
            f'style="--chapters:{len(chapters)}" aria-label="La séance en bref">'
            f'<div class="fv-story-stage"><div class="fv-story-chapters">{"".join(html for _, html in chapters)}</div>'
            f'<ol class="fv-story-rail" aria-label="Chapitres">{rail}</ol>{model}{credit_html()}</div></section>'
            '<span id="fv-fil"></span>')


def feed_skeleton() -> str:
    """Le squelette du fil, affiché pendant la recherche des photos : la mise en page se devine au lieu d'un vide,
    et rien ne saute quand les articles arrivent."""
    def bar(width: str = "100%", kind: str = "") -> str:
        return f'<i class="fv-sk{kind}" style="width:{width}"></i>'
    lead = (f'<div class="fv-sk-lead">{bar(kind=" fv-sk-media")}<div class="fv-sk-stack">{bar("32%")}'
            f'{bar("92%", " fv-sk-title")}{bar("68%", " fv-sk-title")}{bar("96%")}{bar("84%")}{bar("60%")}</div></div>')
    tile = f'<div class="fv-sk-tile">{bar(kind=" fv-sk-media")}{bar("38%")}{bar("88%", " fv-sk-title")}{bar("55%")}</div>'
    return (f'<div class="fv-skeleton" role="status"><span class="fv-sr">Chargement du fil…</span>'
            f'<div class="fv-section"><h2>À la une</h2></div>{lead}<div class="fv-sk-tiles">{tile * 3}</div></div>')


def section(title: str, note: str = "") -> None:
    """Titre de section, avec une précision facultative en gris."""
    st.html(f'<div class="fv-section"><h2>{esc(title)}</h2>{f"<small>{esc(note)}</small>" if note else ""}</div>')


def page_header(title: str, dek: str, eyebrow: str = "", accent: str = "", quotes=(), art: str | None = None,
                scene: str | None = None, obj_data: dict | None = None, extra: str = "") -> None:
    """En-tête de page : rubrique du menu, grand titre (sa fin d'un seul tenant), phrase d'introduction, quelques
    cours en tuiles et, à droite, la maquette 3D de la page (scene3d.OBJECTS, d'après `scene`, sinon d'après le nom de
    l'illustration ; `obj_data` : ses données ; `extra` : du HTML sous la phrase). Sans WebGL, l'illustration de l'étape 29 la remplace."""
    import art as artwork
    import scene3d

    name = scene or art
    picture = scene3d.picture(name, obj_data)
    obj = scene3d.page_object(name, obj_data, fallback=picture or (artwork.spot(art) if art else None))
    # Un titre qui nomme la page, sans surtitre ni fin de phrase colorée (étape 42 : pas de tics de site généré).
    # Seul un complément entre parenthèses (le symbole d'une cryptomonnaie) est gardé.
    title = title.rstrip(" ,") + (f" {accent}" if accent.startswith("(") else "")
    st.html(hero_html(title, esc(dek), "", "", quotes, extra, art_name=art, obj=obj, mini=picture))
    scene3d.page(name)


# Les raccourcis illustrés : page de scene3d.OBJECTS, adresse, nom, ce qu'on y trouve
SHORTCUTS = [
    ("markets", "markets", "Marchés", "Les places du monde, les secteurs, les devises"),
    ("brief", "brief", "Le brief", "L'essentiel du jour en une minute"),
    ("assistant", "assistant", "Assistant IA", "Pose ta question, il cite ses sources"),
    ("crypto", "crypto", "Crypto", "Les 20 premières, en temps réel"),
    ("simulators", "simulators", "Simulateurs", "Épargne, crédit, investissement programmé"),
    ("economy", "economy", "Économie", "Taux, inflation, chômage, croissance"),
    ("portfolio", "portfolio", "Portefeuille", "Entraîne-toi sans risquer un euro"),
    ("quiz", "quiz", "Quiz", "Teste ton vocabulaire de la finance"),
    ("compare", "compare", "Comparer", "Jusqu'à quatre entreprises côte à côte"),
    ("alerts", "alerts", "Alertes", "Préviens-moi quand un cours bouge"),
    ("glossary", "glossary", "Glossaire", "Les mots de la finance, simplement"),
    ("stats", "stats", "En chiffres", "Ce que raconte le fil des 24 heures"),
]


def shortcuts_html(names=()) -> str:
    """Des raccourcis vers les pages, chacun avec la photo de son objet (`names` : lesquels, tous par défaut)."""
    import scene3d

    tiles = "".join(
        f'<a class="fv-go" href="./{path}" target="_self"><span class="fv-go-pic"><img src="{esc(picture)}" alt="" loading="lazy"></span>'
        f'<b>{esc(title)}</b><small>{esc(text)}</small></a>'
        for name, path, title, text in SHORTCUTS
        if (not names or name in names) and (picture := scene3d.picture(name)))
    return f'<nav class="fv-gos" aria-label="Les autres pages">{tiles}</nav>'


# Les trois premiers pas, dans l'ordre : lire, comprendre, essayer. Rien ne demande de compte.
FIRST_STEPS = [
    ("brief", "brief", "Lis le brief", "L'essentiel du jour en une minute."),
    ("glossary", "glossary", "Comprends les mots", "PER, dividende, inflation : tout est expliqué simplement."),
    ("simulators", "simulators", "Fais un essai", "Et si j'avais investi 1 000 € ? Le calcul avec les vrais cours."),
]


def first_steps_html() -> str:
    """« Tu débutes ? » sur l'accueil : caché au départ, le navigateur le montre aux premières visites (installStart)."""
    import scene3d

    steps = "".join(
        f'<li><a href="./{path}" target="_self"><img src="{esc(scene3d.picture(name) or "")}" alt="" loading="lazy">'
        f'<span><b>{i}. {esc(title)}</b><small>{esc(text)}</small></span></a></li>'
        for i, (name, path, title, text) in enumerate(FIRST_STEPS, 1))
    return ('<section class="fv-start" aria-label="Tu débutes ?"><header><h2>Tu débutes ? Trois pas pour commencer</h2>'
            f'<button type="button" class="fv-start-hide">Ne plus afficher</button></header><ol>{steps}</ol></section>')


def empty_state(name: str, title: str, text: str) -> None:
    """Une page encore vide : l'objet de la page posé sur le sol, ce qui manque et comment commencer."""
    import scene3d

    picture = scene3d.picture(name)
    st.html('<div class="fv-empty">' + (f'<img src="{esc(picture)}" alt="">' if picture else "")
            + f'<div><h3>{esc(title)}</h3><p>{esc(text)}</p></div></div>')


def card(body: str, title: str = "", note: str = "") -> str:
    """HTML d'une carte (fond blanc en clair, bleu nuit en sombre), avec un titre facultatif."""
    head = f'<h3 class="fv-card-title">{esc(title)}<small>{esc(note)}</small></h3>' if title else ""
    return f'<section class="fv-card">{head}{body}</section>'


def table(head: list[str], rows: str) -> str:
    """HTML d'un tableau dans sa carte ; défile horizontalement sur un petit écran."""
    header = "".join(f"<th>{cell}</th>" for cell in head)
    return (f'<div class="fv-table-wrap"><table class="fv-table"><thead><tr>{header}</tr></thead>'
            f'<tbody>{label_cells(rows, head)}</tbody></table></div>')


_TD = re.compile(r"<td(?=[\s>])")
_TR = re.compile(r"<tr\b[^>]*>.*?</tr>", re.S)
_TAGS = re.compile(r"<[^>]+>")


def label_cells(rows: str, head: list[str]) -> str:
    """Chaque case reçoit le titre de sa colonne (data-label) : sur téléphone, un tableau devient une pile de fiches,
    « titre : valeur », au lieu de glisser de côté (étape 46)."""
    labels = [esc(html.unescape(_TAGS.sub("", str(cell))).strip()) for cell in head]

    def one_row(match) -> str:
        count = iter(range(10_000))
        return _TD.sub(lambda m: (f'<td data-label="{labels[i]}"' if (i := next(count)) < len(labels) and labels[i]
                                  else "<td"), match.group(0))

    return _TR.sub(one_row, rows)


_ICONS = {  # pictogrammes au trait (24 × 24), dessinés en SVG : aucune image à télécharger
    "star": '<path d="M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8-4.3-4.1 5.9-.9z"/>',
    "wallet": '<rect x="3" y="6" width="18" height="13" rx="3"/><path d="M3 10h18M16 14.5h2"/>',
    "bell": '<path d="M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15zM10 20.5a2 2 0 0 0 4 0"/>',
    "mail": '<rect x="3" y="5.5" width="18" height="13" rx="2.5"/><path d="M3.5 7l8.5 6 8.5-6"/>',
    "spark": '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M18 6l-2.5 2.5M8.5 15.5 6 18"/>',
}


def svg_uri(svg: str) -> str:
    """Une image SVG en « data URI ». st.html retire les balises <svg> de la page (sécurité) : on passe donc par
    <img src="data:…"> ou par un fond CSS, qui ne peuvent pas exécuter de code."""
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def icon(name: str, color: str = "#1536b4") -> str:
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
           f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{_ICONS[name]}</svg>')
    return f'<img src="{svg_uri(svg)}" alt="">'


def showcase_html() -> str:
    """À côté du formulaire de connexion : ce que le compte apporte, et la carte de membre."""
    import scene3d

    features = [
        ("star", "Favoris et notes", "Garde les articles importants avec tes remarques."),
        ("wallet", "Portefeuille virtuel", "Entraîne-toi à investir, sans risquer un euro."),
        ("bell", "Alertes de cours", "Un e-mail dès qu'un seuil est franchi."),
        ("mail", "Le brief du matin", "L'essentiel de la veille dans ta boîte, chaque matin de Bourse."),
    ]
    rows = "".join(f'<li>{icon(name, "#6ee7a8")}<span><b>{esc(title)}</b>{esc(text)}</span></li>'
                   for name, title, text in features)
    return (
        '<div class="fv-showcase"><h3 class="fv-show-title">Ta veille financière, partout avec toi.</h3>'
        f'<img class="fv-show-pic" src="app/static/objects/member/poster.webp?v={scene3d.VERSION}" alt="" loading="lazy">'
        f'<ul class="fv-show-list">{rows}</ul>'
        f'<p class="fv-show-foot">Gratuit, sans publicité, tes données t\'appartiennent.</p></div>'
    )


def sources_html(sources: list[dict], title: str = "Sources", icons: Mapping[str, str] | None = None) -> str:
    """Les dépêches citées par l'IA, numérotées comme dans sa réponse, avec un lien vers chacune.
    `icons` : les logos des sites déjà récupérés (voir `favicon_url`)."""
    items = []
    for source in sources:
        try:
            when = clock(datetime.fromisoformat(source["published"]))
        except (KeyError, ValueError):
            when = ""
        items.append(
            f'<a class="fv-cite" href="{safe_url(source["url"])}" target="_blank" rel="noopener">'
            f'<span class="fv-cite-n">{int(source["n"])}</span>'
            f'<img src="{favicon_url(source["url"], icons)}" alt="" loading="lazy">'
            f'<span class="fv-cite-text"><b>{esc(source["title"])}</b>'
            f'<small>{esc(source["source"])}{", " + esc(when) if when else ""}</small></span></a>'
        )
    return (f'<div class="fv-cites"><p class="fv-cites-title">{esc(title)}</p>'
            f'<div class="fv-cites-grid">{"".join(items)}</div></div>')


def assistant_hero_html(engine: str | None, articles: int) -> str:
    """L'accueil de l'assistant, avant la première question."""
    status = (f'<span class="fv-ai-status is-on">IA active, {esc(engine)}</span>' if engine else
              '<span class="fv-ai-status">Mode sans IA : recherche dans les dépêches et le glossaire</span>')
    points = [
        ("spark", f"Il lit les {articles} dépêches du moment et les cours des marchés avant de répondre."),
        ("star", "Il cite ses sources : clique sur [1], [2]… pour vérifier dans l'article."),
        ("mail", "Il explique les termes difficiles, comme un professeur patient."),
    ]
    rows = "".join(f'<li>{icon(name, "#3b6cff")}<span>{esc(text)}</span></li>'
                   for name, text in points)
    # Le grand titre est dans l'en-tête de la page : la carte ne garde que l'état de l'IA et ses trois promesses
    return f'{status}<ul class="fv-promises">{rows}</ul>'


def category_tag(key: str, label: str) -> str:
    """HTML d'une étiquette de catégorie : une pastille de couleur + le nom (jamais la couleur seule)."""
    return f'<span class="fv-cat" style="--c:{CATEGORY_COLORS.get(key, NEUTRAL)}">{esc(label)}</span>'


# --- Données de marché ------------------------------------------------------------------------

TAPE_SECONDS = 110  # durée d'un tour complet du bandeau (doit correspondre au CSS)


def signed(value: float, unit: str = "%", decimals: int = 2) -> str:
    """« +0,95 % », « −1,20 % », « +3,0 pb » (vrai signe moins typographique)."""
    if unit == "pb":
        decimals = 1
    sign = "+" if value > 0 else "−" if value < 0 else ""
    return f"{sign}{fr_number(abs(value), decimals)} {unit}"


def direction(value: float, threshold: float = 0.005) -> str:
    """Classe CSS de direction : fv-up (▲ vert), fv-down (▼ rouge) ou fv-flat (■ gris)."""
    return "fv-up" if value > threshold else "fv-down" if value < -threshold else "fv-flat"


def change(value: float, unit: str = "%", decimals: int = 2) -> str:
    """HTML d'une variation colorée avec sa flèche : ▲ +1,20 %."""
    return f'<span class="{direction(value)}">{signed(value, unit, decimals)}</span>'


def move(value: float, unit: str = "pt", decimals: int = 1) -> str:
    """Évolution « neutre » (flèche grise) : la hausse de l'inflation ou des taux n'est ni bonne ni mauvaise en soi."""
    arrow = "▲" if value > 0.005 else "▼" if value < -0.005 else "■"
    return f'<span class="fv-move">{arrow} {signed(value, unit, decimals)}</span>'


def period_label(moment, frequency: str = "mois") -> str:
    """« 8 oct. 2026 » (jour), « sept. 2026 » (mois) ou « T1 2026 » (trimestre)."""
    if frequency == "jour":
        return f"{moment.day} {_MONTHS_SHORT[moment.month - 1]} {moment.year}"
    if frequency == "trimestre":
        return f"T{(moment.month - 1) // 3 + 1} {moment.year}"
    return f"{_MONTHS_SHORT[moment.month - 1]} {moment.year}"


def price(value: float) -> str:
    """Cours avec un nombre de décimales adapté à sa grandeur (4 pour une devise, 0 au-delà de 10 000)."""
    decimals = 4 if value < 10 else 2 if value < 10_000 else 0
    return fr_number(value, decimals)


# Les graphiques Altair (Vega-Lite) en français : virgule décimale, espace fine pour les milliers, noms des mois.
ALTAIR_LOCALE = {
    "number": {"decimal": ",", "thousands": "\u202f", "grouping": [3], "currency": ["", "\u202f€"]},
    "time": {
        "dateTime": "%A %e %B %Y à %X", "date": "%d/%m/%Y", "time": "%H:%M:%S",
        "periods": ["", ""],
        "days": [d.capitalize() for d in ["dimanche"] + _DAYS[:6]],
        "shortDays": ["dim.", "lun.", "mar.", "mer.", "jeu.", "ven.", "sam."],
        "months": _MONTHS,
        "shortMonths": _MONTHS_SHORT,
    },
}


def chart_mode() -> str:
    """« dark » ou « light » : le thème que le navigateur du visiteur a signalé (pour les couleurs des graphiques,
    où light-dark() n'existe pas). Clair par défaut."""
    try:
        return "dark" if st.context.theme.type == "dark" else "light"
    except Exception:  # hors d'une session Streamlit (tests)
        return "light"


def chart_ink(strong: bool = False) -> str:
    """Couleur du texte dans un graphique : un jeton de texte, jamais la couleur d'une série."""
    dark = chart_mode() == "dark"
    if strong:
        return "#f0f4ff" if dark else "#0c1836"
    return "#a3b0cf" if dark else "#55617d"


def chart_surface() -> str:
    """Le fond des cartes qui contiennent les graphiques : pour les anneaux et les espaces de 2 px entre les formes."""
    return "#0f1730" if chart_mode() == "dark" else "#ffffff"


def _rgba(color: str, alpha: float) -> str:
    red, green, blue = (int(color.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({red},{green},{blue},{alpha})"


def area_fill(color: str):
    """Le voile dégradé sous une courbe seule, comme les mini-courbes des tuiles : la couleur s'efface vers le bas."""
    import altair as alt

    return alt.Gradient(gradient="linear", x1=1, x2=1, y1=1, y2=0,
                        stops=[alt.GradientStop(color=_rgba(color, 0), offset=0),
                               alt.GradientStop(color=_rgba(color, 0.26), offset=1)])


def spread(values, gap: float) -> list[float]:
    """Des hauteurs rangées de bas en haut, écartées d'au moins `gap` : rien ne se chevauche au bout des courbes."""
    places: list[float] = []
    for value in values:
        places.append(max(value, places[-1] + gap) if places else value)
    return places


def end_labels(ends, x, value: str, series: str, color, fmt, span: float):
    """Étiquettes directes au bout des courbes : un point de la couleur de la série (cerclé du fond) et, à côté, le
    nom et la dernière valeur, à la couleur du texte. Deux étiquettes trop proches sont écartées l'une de l'autre
    (au moins 13 % de la hauteur) pour ne jamais se chevaucher ; le point, lui, reste sur sa courbe."""
    import altair as alt

    ends = ends.sort_values(value).reset_index(drop=True)
    ends = ends.assign(label_y=spread(ends[value], span * 0.13), label=[f"{name}  {fmt(v)}" for name, v in zip(ends[series], ends[value])])
    dots = alt.Chart(ends).mark_circle(size=70, opacity=1, stroke=chart_surface(), strokeWidth=2).encode(
        x=x, y=f"{value}:Q", color=color)
    # Étape 47 : l'étiquette est DANS le graphique, alignée à droite au-dessus du bout de la courbe (avant, 150 px
    # réservés à droite écrasaient la courbe sur téléphone) ; un détourage de la couleur du fond la garde lisible
    # quand elle passe sur une courbe
    def label(halo: bool):
        style = dict(align="right", baseline="bottom", dx=-2, dy=-9, fontSize=12, fontWeight=600)
        if halo:
            style.update(color=chart_surface(), stroke=chart_surface(), strokeWidth=4, strokeJoin="round")
        else:
            style.update(color=chart_ink(strong=True))
        return alt.Chart(ends).mark_text(**style).encode(x=x, y="label_y:Q", text="label:N")

    return dots + label(True) + label(False)


def hover_points(data, x, y, color, hover):
    """Au survol, un point sur chaque courbe à la date visée (il complète le réticule et la bulle d'aide)."""
    import altair as alt

    return alt.Chart(data).mark_circle(size=60, stroke=chart_surface(), strokeWidth=2).encode(
        x=x, y=y, color=color, opacity=alt.condition(hover, alt.value(1), alt.value(0)))


def french(chart):
    """Mise en forme française et style FinVeille d'un graphique Altair (à appeler juste avant st.altair_chart).

    Les couleurs du texte et des grilles restent celles du thème Streamlit (elles suivent le clair et le sombre) ;
    on ne règle ici que ce qui vaut pour les deux : la police du site, pas de cadre ni de traits d'axe, une grille
    en pointillés discrets, des légendes en pastilles rondes.
    """
    return (
        chart.configure(locale=ALTAIR_LOCALE, font="Inter")
        .configure_axis(domain=False, ticks=False, labelPadding=8, gridDash=[2, 4], labelFontSize=12,
                        titleFontSize=12, titleFontWeight=500, titlePadding=10)
        .configure_view(stroke=None)
        .configure_legend(symbolType="circle", symbolSize=80, labelFontSize=12, titleFontWeight=600)
    )


def area_uri(values: list[float], end_class: str) -> str:
    """La courbe d'une tuile (étape 65) : elle remplit toute la largeur de la carte, donc l'image s'étire (sans épaissir
    le trait) ; ni marge, ni point final."""
    values = [float(v) for v in values]
    low, span = min(values), (max(values) - min(values)) or 1
    path = " ".join(f"{i * 300 / max(len(values) - 1, 1):.1f},{74 - (v - low) / span * 66:.1f}" for i, v in enumerate(values))
    color = {"fv-up": UP, "fv-down": DOWN}.get(end_class, NEUTRAL)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 80" preserveAspectRatio="none">'
           f'<linearGradient id="g" x2="0" y2="1"><stop stop-color="{color}" stop-opacity=".34"/><stop offset="1" stop-color="{color}" stop-opacity=".02"/></linearGradient>'
           f'<polygon points="0,80 {path} 300,80" fill="url(#g)"/><polyline points="{path}" fill="none" stroke="{color}" stroke-width="2" '
           f'vector-effect="non-scaling-stroke" stroke-linejoin="round"/></svg>')
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def sparkline_uri(values: list[float], end_class: str, width: int = 84, height: int = 30,
                  animate: bool = False) -> str:
    """Mini-courbe en SVG, encodée comme une image (st.html n'accepte pas le SVG intégré).

    Courbe colorée selon la direction de la période, avec une aire très légère pour la lisibilité. Avec `animate`,
    la courbe se dessine de gauche à droite à l'ouverture (sauf si le visiteur préfère moins de mouvement).
    """
    values = [float(v) for v in values]
    low, high = min(values), max(values)
    span = (high - low) or 1
    step = (width - 8) / max(len(values) - 1, 1)
    points = [(4 + i * step, height - 4 - (v - low) / span * (height - 8)) for i, v in enumerate(values)]
    path = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    end_x, end_y = points[-1]
    color = {"fv-up": UP, "fv-down": DOWN}.get(end_class, NEUTRAL)
    area = f"4,{height} {path} {end_x:.1f},{height}"
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
        + (_SPARK_MOTION if animate else "")
        + f'<polygon class="a" points="{area}" fill="{color}" fill-opacity=".1"/>'
        f'<polyline class="l" pathLength="1" points="{path}" fill="none" stroke="{color}" stroke-width="1.6" '
        f'stroke-linejoin="round" stroke-linecap="round"/>'
        f'<circle class="a" cx="{end_x:.1f}" cy="{end_y:.1f}" r="2.6" fill="{color}"/></svg>'
    )
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


_SPARK_MOTION = (  # la mini-courbe se dessine, puis son aire et son point apparaissent
    "<style>.l{stroke-dasharray:1;stroke-dashoffset:1;animation:d 1.1s cubic-bezier(.2,.7,.2,1) .2s forwards}"
    ".a{opacity:0;animation:f .5s ease 1.1s forwards}@keyframes d{to{stroke-dashoffset:0}}@keyframes f{to{opacity:1}}"
    "@media (prefers-reduced-motion:reduce){.l{animation:none;stroke-dashoffset:0}.a{animation:none;opacity:1}}</style>"
)


# --- Les fiches : chaque valeur (action, indice, devise, matière première) et chaque cryptomonnaie a sa page ------------
# Ce sont des pages cachées du menu (app.py) ; un lien relatif marche quelle que soit la page d'où l'on vient.
_COINS = {"BTC": "bitcoin", "ETH": "ethereum", "XRP": "ripple", "BNB": "binancecoin", "SOL": "solana", "DOGE": "dogecoin", "ADA": "cardano",
          "TRX": "tron", "LINK": "chainlink", "LTC": "litecoin", "AVAX": "avalanche-2", "DOT": "polkadot", "USDT": "tether", "USDC": "usd-coin"}
CRYPTO_IDS = {f"{coin}-{money}": name for coin, name in _COINS.items() for money in ("USD", "EUR")}


def fiche_url(symbol: str) -> str:
    """Le lien vers la fiche d'une valeur, par son symbole Yahoo Finance (« MC.PA », « ^FCHI », « EURUSD=X »…)."""
    if symbol in CRYPTO_IDS:
        return coin_url(CRYPTO_IDS[symbol])
    if ":" in symbol:  # une valeur de Lagos, BRVM, Nairobi ou Casablanca (core/africa.py) : sa fiche africaine (étape 50)
        return f"fiche?s={url_quote(symbol, safe=':')}"
    return f"fiche?s={url_quote(symbol, safe='')}"


def coin_url(coin_id: str) -> str:
    """Le lien vers la fiche d'une cryptomonnaie, par son identifiant CoinGecko (« bitcoin », « solana »…)."""
    return f"fiche-crypto?c={url_quote(coin_id, safe='')}"


def quote_tile(quote) -> str:
    """Une tuile de cotation : nom, cours, variation de la séance, mini-courbe sur un mois. Un lien vers la fiche."""
    month = quote.history.tail(22)
    month_change = quote.change_over(21)
    summary = (
        f"{quote.name} : {price(quote.last)}, {signed(quote.change, quote.unit)} {_span(quote)}, "
        f"{signed(month_change, quote.unit)} sur un mois"
    )
    trend = direction(quote.change).removeprefix("fv-")  # « up », « down » ou « flat » : l'accent de la tuile
    if len(quote.history) < 10:  # une seule séance connue (Lagos, BRVM, Nairobi, Casablanca) : ni courbe ni variation
        return (f'<a class="fv-tile is-{trend}" href="{fiche_url(quote.symbol)}" target="_self" '
                f'title="{esc(quote.name)} : {price(quote.last)}, {signed(quote.change, quote.unit)} {_span(quote)}">'
                f'<div class="fv-tile-label">{esc(quote.name)}</div><div class="fv-tile-value">{price(quote.last)}</div>'
                f'<div class="fv-tile-delta">{change(quote.change, quote.unit)}</div>'
                f'<div class="fv-tile-sub">{esc(quote.group)}</div></a>')
    return (
        f'<a class="fv-tile is-{trend}" href="{fiche_url(quote.symbol)}" target="_self" title="{esc(summary)}">'
        f'<div class="fv-tile-label">{esc(quote.name)}</div>'
        f'<div class="fv-tile-value">{price(quote.last)}</div>'
        f'<img src="{area_uri(month.tolist(), direction(month_change))}" '
        f'alt="Un mois : {esc(signed(month_change, quote.unit))}">'
        f'<div class="fv-tile-delta">{change(quote.change, quote.unit)}</div>'
        f'<div class="fv-tile-sub">1 mois : {change(month_change, quote.unit)}</div>'
        f"</a>"
    )


def moves_html(rows: list[tuple[str, float | None]], unit: str = "%") -> str:
    """Les variations sur plusieurs durées, en une bande : le chiffre et une barre, à la même échelle pour toutes."""
    largest = max((abs(value) for _, value in rows if value is not None), default=0) or 1
    cells = "".join(
        f"<div><small>{esc(label)}</small>"
        + (f'{change(value, unit)}<i style="--c:var(--{direction(value)});--w:{max(abs(value) / largest, .03):.0%}"></i>'
           if value is not None else '<span class="fv-flat">—</span>') + "</div>"
        for label, value in rows)
    return f'<div class="fvq-perf" style="--n:{len(rows)}">{cells}</div>'


def ticker_tape(quotes) -> None:
    """Le bandeau défilant des cours, en haut de chaque page."""
    if not quotes:
        return
    def items(copy: bool = False) -> str:
        # Chaque cours mène à sa fiche. La copie (pour la boucle) est cachée des lecteurs d'écran et du clavier.
        extra = ' tabindex="-1" aria-hidden="true"' if copy else ""
        return "".join(
            f'<a class="fv-tick" href="{fiche_url(q.symbol)}" target="_self"{extra}>'
            f'<b>{esc(q.name)}</b>{price(q.last)} {change(q.change, q.unit)}</a>'
            for q in quotes
        )

    # Le contenu est répété deux fois : en décalant de 50 %, la boucle est invisible.
    # Le délai négatif, calé sur l'horloge, évite que le bandeau reparte du début à chaque rafraîchissement.
    delay = -(clock_module.time() % TAPE_SECONDS)
    st.html(
        f'<div class="fv-tape" role="marquee" aria-label="Cours des marchés"><span class="fv-tape-label">Marchés</span>'
        f'<div class="fv-tape-window"><div class="fv-tape-track" style="animation-delay:{delay:.1f}s">{items()}{items(True)}</div>'
        f"</div></div>"
    )


LOGO_URI = svg_uri((Path(__file__).parent / "assets" / "logo.svg").read_text())  # le symbole, pour le pied de page
FOOTER_LINKS = [("Le fil", ""), ("Le brief", "brief"), ("Assistant IA", "assistant"), ("Marchés", "markets"),
                ("Économie", "economy"), ("Crypto", "crypto"), ("Glossaire", "glossary"), ("À propos", "about")]
LEGAL_LINKS = [("Mentions légales", "mentions-legales"), ("Confidentialité", "confidentialite"),
               ("Cookies", "cookies"), ("Conditions d'utilisation", "conditions")]  # pages de views/legal.py
SLOGAN = "Les marchés, en clair."  # l'accroche de l'écran de chargement (guide 60)
AUTHOR = "Yassine Zouhair"  # l'auteur du site : pied de page et page « À propos »


def nav_active(index: int) -> None:
    """Souligne, dans le menu du haut, la rubrique de la page ouverte (Streamlit ne le signale pas lui-même).
    Les rubriques du menu sont rangées dans l'ordre de leur déclaration (style « order: N »)."""
    target = f'[data-testid="stToolbar"] div[style*="order: {int(index)};"] > [data-testid="stTopNavSection"]'
    st.html(f"<style>{target} {{ position: relative; background: var(--fv-brand-soft); }}"
            f"{target} p {{ color: var(--fv-brand); font-weight: 600; }}"
            f"{target}::after {{ content: ''; position: absolute; left: 22%; right: 22%; bottom: -9px; height: 2px;"
            "border-radius: 2px; background: linear-gradient(90deg, var(--fv-brand), var(--fv-brand-2)); }</style>")


def footer() -> None:
    """Le pied de page, sur toutes les pages : la marque et la signature de l'auteur, les rubriques, le nom du site en
    très grand (décoratif), les sources et l'avertissement."""
    links = "".join(f'<a href="./{path}" target="_self">{esc(label)}</a>' for label, path in FOOTER_LINKS)
    legal = "".join(f'<a href="./{path}" target="_self">{esc(label)}</a>' for label, path in LEGAL_LINKS)
    st.html(
        '<footer class="fv-footer"><div class="fv-footer-top">'
        f'<div class="fv-footer-brand"><span class="fv-footer-mark"><img src="{LOGO_URI}" alt="" width="28" height="28">'
        '<span class="fv-wordmark">Fin<em>Veille</em></span></span>'
        "<p>La veille financière et économique mondiale, mise à jour en continu.</p>"
        f'<p class="fv-footer-author">Un projet étudiant, conçu et développé par <strong>{esc(AUTHOR)}</strong></p></div>'
        f'<nav class="fv-footer-links" aria-label="Rubriques">{links}</nav></div>'
        '<p class="fv-footer-giant" aria-hidden="true">FinVeille</p>'
        '<div class="fv-footer-bottom"><p class="fv-footer-note">Sources : flux RSS des médias cités, Yahoo Finance '
        "(cours différés), BCE, Réserve fédérale, CoinGecko. Résumés et réponses de l'IA à vérifier dans les articles. "
        f"Informations pédagogiques : pas un conseil en investissement. © {datetime.now().year} {esc(AUTHOR)}.</p>"
        '<a class="fv-footer-top-link" href="#fv-top" target="_self">Haut de page ↑</a></div>'
        f'<nav class="fv-footer-legal" aria-label="Informations légales">{legal}</nav></footer>'
    )


CURRENCY_SIGNS = {"EUR": "€", "USD": "$", "GBP": "£", "JPY": "¥"}


def sign(currency: str) -> str:
    """Le signe d'une monnaie connue (« € »), sinon son code (« CHF ») ; les pence et les cents en toutes lettres."""
    return {"GBp": "pence", "ZAc": "cents"}.get(currency) or CURRENCY_SIGNS.get(currency, currency or "")


def compact_money(value: float, currency: str = "") -> str:
    """« 187,3 Md€ », « 4,9 Md$ » : montants en milliards ou millions, à la française."""
    symbol = CURRENCY_SIGNS.get(currency, f" {currency}" if currency else "")
    if abs(value) >= 1e9:
        return f"{fr_number(value / 1e9, 1)} Md{symbol}"
    if abs(value) >= 1e6:
        return f"{fr_number(value / 1e6, 1)} M{symbol}"
    return f"{fr_number(value, 0)}{symbol}"


def alert_banner(fired) -> None:
    """Bandeau affiché en haut de toutes les pages quand des alertes sont déclenchées."""
    from core.alerts import describe  # import local : theme.py reste indépendant de core/ pour le reste

    items = ", ".join(f"{esc(describe(alert))} (cours {price(quote.last)})" for alert, quote in fired)
    plural = "s" if len(fired) > 1 else ""
    st.html(
        f'<div class="fv-alert-banner" role="alert"><b>Alerte{plural}</b><span>{items}</span>'
        f'<a href="alerts" target="_self">Gérer mes alertes</a></div>'
    )
