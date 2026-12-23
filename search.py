"""La recherche du site, ouverte depuis le bouton « Rechercher » de la barre du haut (app.py), sur toutes les pages.

Un dialogue (`st.dialog`) cherche une valeur (Yahoo Finance), une cryptomonnaie (CoinGecko), une page du site ou un
terme du glossaire, et mène à sa fiche. Les trois fonctions `page_hits`, `glossary_hits` et `results_html` sont pures :
on les teste sans Streamlit. Le raccourci clavier (touche « / » ou Ctrl+K) vit dans static/fv3d/engine.js.
"""

from __future__ import annotations

from urllib.parse import quote as url_quote

import streamlit as st

import coins
import theme
import ui
from core.crypto import CoinHit
from core.market import PLACES, WATCHLIST
from core.filters import matches_query, normalize
from core.glossary import GLOSSARY
from theme import esc, safe_url

MIN_CHARS = 2  # en dessous, des raccourcis plutôt que des résultats
MAX_VALUES, MAX_COINS, MAX_PAGES, MAX_TERMS, MAX_NEWS = 8, 5, 4, 4, 4
DEFINITION_CHARS = 90

# (titre, adresse, mots-clés) : les adresses sont relatives, comme celles des fiches (`theme.fiche_url`)
PAGES: list[tuple[str, str, str]] = [
    ("Le fil", "./", "actualité actualités news articles fil d'actualité accueil"),
    ("Le brief", "./brief", "résumé du jour synthèse matin"),
    ("Assistant IA", "./assistant", "question intelligence artificielle chat réponse"),
    ("En chiffres", "./stats", "statistiques sources catégories"),
    ("Marchés", "./markets", "bourse indices actions cours monde matières premières taux"),
    ("Marchés : France", "./markets?view=france", "paris cac 40 bourse"),
    ("Marchés : Canada", "./markets?view=canada", "toronto tsx bourse"),
    ("Marchés : États-Unis", "./markets?view=usa", "new york wall street dow jones s&p 500 nasdaq bourse"),
    ("Marchés : Devises", "./markets?view=devises", "change euro dollar monnaies"),
    ("Économie", "./economy", "inflation taux chômage croissance BCE Fed banque centrale pib"),
    ("Crypto", "./crypto", "cryptomonnaie bitcoin ether blockchain"),
    ("Comparer", "./compare", "comparaison performances valeurs"),
    ("Mes suivis", "./following", "liste de suivi valeurs suivies"),
    ("Portefeuille", "./portfolio", "positions investissements gains"),
    ("Alertes", "./alerts", "seuil prix notification"),
    ("Favoris", "./favorites", "articles gardés enregistrés"),
    ("Simulateurs", "./simulators",
     "calculatrice épargne crédit immobilier investissement inflation intérêts composés prêt retraite"),
    ("Quiz", "./quiz", "questions test connaissances"),
    ("Glossaire", "./glossary", "dictionnaire définitions vocabulaire mots termes"),
    ("Réglages", "./settings", "paramètres préférences sources thème"),
    ("Mon compte", "./account", "connexion profil mot de passe inscription"),
    ("À propos", "./about", "projet auteur contact"),
    ("Mentions légales", "./mentions-legales", "éditeur hébergeur contact directeur de la publication lcen légal"),
    ("Confidentialité", "./confidentialite",
     "politique de confidentialité rgpd données personnelles vie privée cnil droits"),
    ("Cookies", "./cookies", "politique des cookies traceurs consentement"),
    ("Conditions d'utilisation", "./conditions", "cgu conditions générales utilisation responsabilité"),
]

# Ce qu'on propose avant que le visiteur ait tapé : (libellé, symbole, place) ou (libellé, identifiant, symbole)
SHORTCUT_PLACES = [("S&P 500", "^GSPC", "New York"), ("Dow Jones", "^DJI", "New York"),
                   ("S&P/TSX 60 (fonds XIU)", "XIU.TO", "Toronto"), ("CAC 40", "^FCHI", "Paris")]
SHORTCUT_VALUES = [("Apple", "AAPL"), ("Nvidia", "NVDA"), ("LVMH", "MC.PA"), ("Shopify", "SHOP.TO"),
                   ("Royal Bank", "RY.TO"), ("TotalEnergies", "TTE.PA")]
SHORTCUT_COINS = [("Bitcoin", "bitcoin", "BTC"), ("Ether", "ethereum", "ETH")]

CSS = """<style>
/* Le bouton de la barre du haut : une pilule assortie au lien « Se connecter » */
.st-key-fvaccount .st-key-fvsearch_open button { min-height: 0; padding: .3rem .7rem;
  border: 1px solid var(--fv-line-strong); border-radius: 999px; background: var(--fv-surface); }
.st-key-fvaccount .st-key-fvsearch_open button:hover { border-color: var(--fv-brand); }
.st-key-fvaccount .st-key-fvsearch_open button p { font-size: .85rem; font-weight: 500; }
@media (max-width: 640px) {  /* téléphone : l'icône seule, le texte reste lu par les lecteurs d'écran */
  .st-key-fvaccount .st-key-fvsearch_open button { gap: 0; }  /* sa taille : celle du compte (theme.py) */
  .st-key-fvaccount .st-key-fvsearch_open button p { position: absolute; width: 1px; height: 1px; overflow: hidden;
    clip-path: inset(50%); }
}
.st-key-fvsearch_q { margin-bottom: 0; }
.fvs-note { margin: -.4rem 0 .6rem; font-size: .76rem; color: var(--fv-muted); }
.fvs-group { margin: .9rem 0 0; }
.fvs-title { margin: 0 0 .35rem; font-size: .8rem; font-weight: 600; color: var(--fv-muted); }
.fvs-list { display: flex; flex-direction: column; gap: .3rem; }
a.fvs-hit { display: flex; align-items: center; justify-content: space-between; gap: .8rem; min-height: 44px;
  padding: .45rem .8rem; border: 1px solid var(--fv-line); border-radius: 10px; background: var(--fv-surface);
  color: var(--fv-text) !important; font-size: .9rem; text-decoration: none !important;
  transition: border-color .15s, background-color .15s; }
a.fvs-hit:hover, a.fvs-hit:focus-visible { border-color: var(--fv-brand); background: var(--fv-sunken); }
a.fvs-hit:focus-visible { outline: 2px solid var(--fv-brand); outline-offset: 2px; }
.fvs-main { display: flex; align-items: center; gap: .55rem; min-width: 0; }
.fvs-main img { width: 22px; height: 22px; flex: none; border-radius: 50%; }
.fvs-text { display: flex; flex-direction: column; min-width: 0; }
.fvs-text b { font-weight: 600; overflow-wrap: anywhere; }
.fvs-text small { font-size: .76rem; color: var(--fv-muted); }
.fvs-tag { flex: none; font-family: var(--fv-mono); font-size: .72rem; color: var(--fv-muted); white-space: nowrap; }
.fvs-empty { margin: 1rem 0 0; font-size: .9rem; color: var(--fv-muted); }
.fvs-off { margin: .8rem 0 0; font-size: .76rem; color: var(--fv-muted); }
</style>"""


# --- Chercher (fonctions pures) --------------------------------------------------------------------------


def page_hits(query: str) -> list[tuple[str, str]]:
    """Les pages du site qui correspondent : (titre, adresse). Chaque mot tapé doit se trouver dans le titre ou les
    mots-clés, sans tenir compte des accents ni des majuscules ; les titres qui correspondent passent en premier."""
    words = normalize(query).split()
    if not words:
        return []
    found = []
    for title, address, keywords in PAGES:
        in_title = normalize(title)
        text = f"{in_title} {normalize(keywords)}"
        if all(word in text for word in words):
            found.append((not all(word in in_title for word in words), len(found), title, address))
    return [(title, address) for _, _, title, address in sorted(found)[:MAX_PAGES]]


# Les valeurs que le site connaît : celles des places (CAC 40, S&P/TSX 60, Wall Street) et les cours du bandeau
CITIES = {"usa": "New York", "canada": "Toronto", "france": "Paris"}
KNOWN = ([{"symbol": symbol, "name": name, "exchange": CITIES[key]}
          for key, (_, _, _, members) in PLACES.items() for symbol, name, _ in members]
         + [{"symbol": symbol, "name": name, "exchange": group} for symbol, name, group, _ in WATCHLIST])


def local_values(query: str, limit: int = 4) -> list[dict]:
    """Les valeurs connues du site dont un mot du nom commence par la recherche (ou dont le symbole commence par elle).
    Yahoo répond en anglais, d'abord pour les États-Unis : « total » y donne des fonds Vanguard, pas TotalEnergies."""
    wanted = normalize(query).strip()
    if not wanted:
        return []
    found, seen = [], set()
    for value in KNOWN:
        if value["symbol"] in seen:
            continue
        if f" {wanted}" in f" {normalize(value['name'])}" or normalize(value["symbol"]).startswith(wanted):
            found.append(value)
            seen.add(value["symbol"])
    return found[:limit]


def merge_values(known: list[dict], yahoo: list[dict]) -> list[dict]:
    """Les valeurs connues du site d'abord, puis celles de Yahoo, sans doublon de symbole."""
    seen = {value["symbol"] for value in known}
    return (known + [value for value in yahoo if value["symbol"] not in seen])[:MAX_VALUES]


def glossary_hits(query: str) -> list[tuple[str, str]]:
    """Les termes du glossaire dont le nom contient la recherche : (terme, définition). Ceux qui commencent par elle
    d'abord, puis l'ordre alphabétique."""
    wanted = normalize(query).strip()
    if not wanted:
        return []
    names = sorted((term for term in GLOSSARY if wanted in normalize(term)),
                   key=lambda term: (not normalize(term).startswith(wanted), normalize(term)))
    return [(term, GLOSSARY[term][1]) for term in names[:MAX_TERMS]]


def shorten(text: str, limit: int = DEFINITION_CHARS) -> str:
    """Un texte coupé à la fin d'un mot, avec des points de suspension s'il a fallu le couper."""
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(" ,;:.") + "…"


# --- Le rendu --------------------------------------------------------------------------------------------


def news_hits(query: str) -> list:
    """Les dernières dépêches du fil qui contiennent la recherche (déjà en mémoire : aucun appel de plus)."""
    try:
        articles, _, _ = ui.load_articles(ui.api_keys())
    except Exception:  # le fil en panne ne prive pas de la recherche
        return []
    return [article for article in articles if matches_query(article, query)][:MAX_NEWS]


def _news_row(article) -> str:
    return (f'<a class="fvs-hit" href="{esc(safe_url(article.url))}" target="_blank" rel="noopener"><span class="fvs-main">'
            f'<span class="fvs-text"><b>{esc(theme.tidy(article.title))}</b><small>{esc(article.source)}, {theme.time_ago(article.published)}</small>'
            "</span></span></a>")


def _row(href: str, name: str, tag: str = "", sub: str = "", thumb: str = "") -> str:
    """Une ligne cliquable : le nom en gras (avec une précision en petit dessous), à droite le symbole ou la place."""
    image = f'<img src="{safe_url(thumb)}" alt="" loading="lazy">' if safe_url(thumb) != "#" else ""
    detail = f"<small>{esc(sub)}</small>" if sub else ""
    label = f'<span class="fvs-tag">{esc(tag)}</span>' if tag else ""
    return (f'<a class="fvs-hit" href="{esc(href)}" target="_self"><span class="fvs-main">{image}'
            f'<span class="fvs-text"><b>{esc(name)}</b>{detail}</span></span>{label}</a>')


def _group(title: str, rows: list[str]) -> str:
    if not rows:
        return ""
    return (f'<div class="fvs-group" role="group" aria-label="{esc(title)}"><p class="fvs-title" aria-hidden="true">'
            f'{esc(title)}</p><div class="fvs-list">{"".join(rows)}</div></div>')


def results_html(values: list[dict], coin_hits: list[CoinHit], pages: list[tuple[str, str]],
                 terms: list[tuple[str, str]], news: tuple | list = (), query: str = "") -> str:
    """Les résultats en groupes (valeurs, cryptomonnaies, dépêches, pages, glossaire) ; un groupe vide n'apparaît pas.
    Une recherche qui est un mot du glossaire (« inflation ») commence par sa définition."""
    glossary = _group("Glossaire", [_row(f"./glossary?q={url_quote(term, safe='')}", term, sub=shorten(definition))
                                    for term, definition in terms[:MAX_TERMS]])
    exact = normalize(query) in {normalize(term) for term, _ in terms}
    return "".join([
        glossary if exact else "",
        _group("Valeurs", [_row(theme.fiche_url(v["symbol"]), v["name"], v["symbol"], v.get("exchange", ""))
                           for v in values[:MAX_VALUES]]),
        _group("Cryptomonnaies", [_row(theme.coin_url(c.id), c.name, c.symbol, thumb=c.thumb)
                                  for c in coin_hits[:MAX_COINS]]),
        _group("Dépêches", [_news_row(article) for article in news]),
        _group("Pages du site", [_row(address, title) for title, address in pages[:MAX_PAGES]]),
        "" if exact else glossary,
    ])


def shortcuts_html() -> str:
    """Avant toute saisie : les places, quelques valeurs et deux cryptomonnaies."""
    return "".join([
        _group("Places", [_row(theme.fiche_url(symbol), name, place) for name, symbol, place in SHORTCUT_PLACES]),
        _group("Valeurs", [_row(theme.fiche_url(symbol), name, symbol) for name, symbol in SHORTCUT_VALUES]),
        _group("Cryptomonnaies",
               [_row(theme.coin_url(coin_id), name, symbol) for name, coin_id, symbol in SHORTCUT_COINS]),
    ])


# --- Le dialogue -----------------------------------------------------------------------------------------


@st.dialog("Rechercher", width="medium")
def open_dialog() -> None:
    """Le champ de recherche et ses résultats ; un clic sur un résultat ouvre la fiche (le dialogue se ferme avec la
    page). Appelé par le bouton de la barre du haut (app.py)."""
    query = st.text_input("Chercher", key="fvsearch_q", label_visibility="collapsed", icon=":material/search:",
                          placeholder="Action, indice, crypto, dépêche, page…").strip()[:60]
    st.html('<p class="fvs-note">Entrée pour chercher<span class="sp-keys"><kbd>↓</kbd> <kbd>↑</kbd> pour parcourir</span></p>')
    if len(query) < MIN_CHARS:
        st.html(shortcuts_html())
        return
    values = merge_values(local_values(query), ui.search_companies(query) or [])
    found_coins = coins.search_coins(query)
    page_found, terms = page_hits(query), glossary_hits(query)
    body = results_html(values, found_coins or [], page_found, terms, news_hits(query), query)
    if body:
        st.html(body)
    else:
        st.html(f'<p class="fvs-empty">Rien trouvé pour « {esc(query)} ». Essaie le nom anglais ou le symbole '
                "boursier (MC.PA, AAPL).</p>")
    if found_coins is None:
        st.html('<p class="fvs-off">La recherche des cryptos est indisponible pour le moment.</p>')
