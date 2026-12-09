"""Pages HTML statiques pour les moteurs de recherche : glossaire, bourses africaines, résumé du jour.

Streamlit fabrique ses pages en JavaScript, que Google ne voit pas. Ce module ne fait que du rendu : il reçoit des
données et rend du HTML (et du XML pour le plan du site). Aucun import de Streamlit, aucun réseau, aucune écriture :
c'est `public_pages.py` qui écrit les fichiers.
"""

from __future__ import annotations

import html
import json
import re
import unicodedata
from datetime import date
from urllib.parse import quote, urlparse

SITE = "https://finveille.com"
AUTHOR = "Yassine Zouhair"
CONTACT = "contact.finveille@gmail.com"

NNBSP = " "  # espace fine insécable : séparateur des milliers
NBSP = " "  # espace insécable : avant « % » et avant la devise
MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre",
          "décembre"]
WEEKDAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]

GLOSSARY_INDEX_PATH = "glossaire/index-des-termes.html"
AFRICA_HUB_PATH = "bourse/afrique.html"
LATEST_DAILY_PATH = "resume/aujourdhui.html"
ARCHIVES_PATH = "resume/archives.html"
OPEN_LABEL = "Ouvrir dans FinVeille"

# Les places suivies : (clé, nom, ville et pays, fonction qui reconnaît un symbole de cette place)
EXCHANGES = [
    ("johannesburg", "Bourse de Johannesburg (JSE)", "Johannesburg, Afrique du Sud", lambda s: s.endswith(".JO")),
    ("le-caire", "Bourse égyptienne (EGX)", "Le Caire, Égypte", lambda s: s.endswith(".CA") or s == "^CASE30"),
    ("lagos", "Bourse de Lagos (NGX)", "Lagos, Nigeria", lambda s: s.startswith("NGX:")),
    ("brvm", "BRVM, bourse régionale de l'Afrique de l'Ouest", "Abidjan, Côte d'Ivoire",
     lambda s: s.startswith("BRVM:")),
    ("nairobi", "Bourse de Nairobi (NSE)", "Nairobi, Kenya", lambda s: s.startswith("NSE:")),
    ("casablanca", "Bourse de Casablanca", "Casablanca, Maroc", lambda s: s.startswith("CSE:")),
]

# Les devises par pays : (code affiché, nom). Les pays de la BRVM partagent le franc CFA.
BRVM_COUNTRIES = ("Côte d'Ivoire", "Sénégal", "Burkina Faso", "Bénin", "Mali", "Togo", "Niger", "Guinée-Bissau")
CURRENCIES = {
    "Afrique du Sud": ("ZAR", "rand sud-africain"),
    "Égypte": ("EGP", "livre égyptienne"),
    "Nigeria": ("NGN", "naira"),
    "Kenya": ("KES", "shilling kényan"),
    "Maroc": ("MAD", "dirham marocain"),
    **{country: ("FCFA", "franc CFA") for country in BRVM_COUNTRIES},
}
# les indices dont le symbole n'a pas de « ^ » (BRVM, Nairobi, Casablanca)
INDEX_CODES = {"BRVM-C", "BRVM-30", "BRVM-PRES", "ASI", "N20", "N25", "MASI", "MSI20", "ESGI", "MASIMS"}

CSS = """
:root{--bg:#fff;--fg:#1d1d1f;--muted:#5b6677;--accent:#1f4ed8;--on-accent:#fff;--line:#e4e8ee;--card:#f5f7fb;
--up:#0a7d38;--down:#c62828}
@media (prefers-color-scheme:dark){:root{--bg:#111214;--fg:#f5f5f7;--muted:#a3abb8;--accent:#6f95ff;
--on-accent:#0b1020;--line:#2b2e34;--card:#1a1c20;--up:#4cd47f;--down:#ff7b7b}}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--fg);font:17px/1.6 Inter,system-ui,sans-serif}
a{color:var(--accent)}
.wrap{max-width:760px;margin:0 auto;padding:0 20px}
header.site{border-bottom:1px solid var(--line)}
header.site .wrap{display:flex;flex-wrap:wrap;align-items:center;gap:6px 22px;padding-top:14px;padding-bottom:14px}
.brand{font-weight:700;font-size:1.15rem;text-decoration:none;color:var(--fg)}
header.site nav{display:flex;flex-wrap:wrap;gap:4px 18px;font-size:.92rem}
header.site nav a{text-decoration:none}
.bar{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px 16px;margin:18px 0 4px}
.crumbs{font-size:.88rem;color:var(--muted)}
.crumbs a{color:var(--muted)}
.open{display:inline-block;background:var(--accent);color:var(--on-accent);font-weight:600;font-size:.95rem;
padding:8px 16px;border-radius:8px;text-decoration:none}
main{padding-bottom:36px;overflow-wrap:break-word}
h1{font-size:clamp(1.55rem,5.5vw,2.1rem);line-height:1.2;margin:.7em 0 .4em}
h2{font-size:1.3rem;line-height:1.3;margin:1.7em 0 .5em}
p{margin:.6em 0}
.lead{font-size:1.08rem}
.muted{color:var(--muted);font-size:.9rem}
.price{font-size:clamp(2rem,9vw,2.8rem);font-weight:700;line-height:1.15;margin:.2em 0 0}
.price small{font-size:.5em;font-weight:500;color:var(--muted)}
.change{font-size:1.15rem;font-weight:600;margin:.1em 0 .8em}
.up{color:var(--up)}
.down{color:var(--down)}
.table-wrap{overflow-x:auto;margin:.8em 0;border:1px solid var(--line);border-radius:8px}
table{border-collapse:collapse;width:100%;font-size:.95rem}
th,td{text-align:left;padding:9px 12px;border-bottom:1px solid var(--line);vertical-align:top}
tr:last-child th,tr:last-child td{border-bottom:0}
thead th{background:var(--card);font-weight:600;white-space:nowrap}
td.num,th.num{text-align:right;white-space:nowrap}
tbody th{font-weight:500}
.chart{display:block;width:100%;height:auto;margin:.6em 0 0}
.chart .line{fill:none;stroke-width:2.5;stroke-linejoin:round;stroke-linecap:round}
.chart.up .line{stroke:var(--up)}
.chart.down .line{stroke:var(--down)}
.chart .area{opacity:.12}
.chart.up .area{fill:var(--up)}
.chart.down .area{fill:var(--down)}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:4px 18px 10px;margin:1em 0}
ul.plain{list-style:none;padding:0;margin:.6em 0}
ul.plain li{padding:6px 0;border-bottom:1px solid var(--line)}
ul.plain li:last-child{border-bottom:0}
ul.cols{columns:2 220px;column-gap:28px;padding-left:1.1em}
.news{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 18px;margin:0 0 26px;
display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px 18px}
.news p{margin:0}
footer.site{border-top:1px solid var(--line);color:var(--muted);font-size:.88rem;padding:20px 0 34px}
footer.site a{color:var(--muted)}
"""


# --- Formats français --------------------------------------------------------------------------------------------
def slug(text: str) -> str:
    """« Taux directeur » → « taux-directeur » : minuscules, sans accent, tout le reste devient un tiret."""
    plain = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")


def fr_number(value: float | None, decimals: int | None = None, *, sign: bool = False) -> str:
    """« 1 234,56 » (espace fine insécable). 2 décimales, aucune au-delà de 10 000. `sign` ajoute « + » ou « - »."""
    if value is None or value != value:  # None ou NaN
        return "n.d."
    if decimals is None:
        decimals = 0 if abs(value) >= 10_000 else 2
    rounded = round(value, decimals)
    text = f"{abs(rounded):,.{decimals}f}".replace(",", NNBSP).replace(".", ",")
    if rounded < 0:
        return "-" + text
    return "+" + text if sign and rounded > 0 else text


def fr_pct(value: float | None, *, sign: bool = True) -> str:
    """« +1,25 % » (espace insécable avant le signe %)."""
    return f"{fr_number(value, 2, sign=sign)}{NBSP}%"


def fr_date(day: date, weekday: bool = False) -> str:
    """« 7 décembre 2026 » ; avec `weekday` : « lundi 7 décembre 2026 »."""
    number = "1er" if day.day == 1 else str(day.day)
    text = f"{number} {MONTHS[day.month - 1]} {day.year}"
    return f"{WEEKDAYS[day.weekday()]} {text}" if weekday else text


def _trim(text: str, limit: int = 155) -> str:
    """Coupe au mot près pour tenir dans `limit` caractères, avec « … » à la fin quand on a coupé."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    cut = text[:limit - 1].rsplit(" ", 1)[0].rstrip(" ,;:.-—")
    return (cut or text[:limit - 1]) + "…"


# --- Briques HTML ------------------------------------------------------------------------------------------------
def _e(text) -> str:
    return html.escape(str(text), quote=True)


def _url(path: str) -> str:
    """L'adresse complète d'un chemin du site (« » = l'accueil)."""
    return f"{SITE}/{path.lstrip('/')}"


def _href(path: str) -> str:
    """Le lien interne d'un chemin du site : « bourse/x.html » → « /bourse/x.html »."""
    return "/" + path.lstrip("/")


def _safe_url(url: str | None) -> str | None:
    """L'adresse si c'est du http(s), sinon None : jamais de lien « javascript: »."""
    try:
        parts = urlparse((url or "").strip())
    except ValueError:
        return None
    return url.strip() if parts.scheme in ("http", "https") and parts.netloc else None


def _json(data: dict) -> str:
    """Du JSON à mettre dans une balise script : « </ » fermerait la balise, on l'écrit autrement."""
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/").replace("<!--", "<\\!--")


def _table(head: list[tuple[str, bool]], rows: list[list[str]]) -> str:
    """Un tableau dans un cadre qui défile en largeur (téléphone). `head` : (titre, aligné à droite) ; les cellules
    des lignes sont du HTML déjà échappé."""
    cols = "".join(f'<th scope="col"{" class=num" if right else ""}>{_e(name)}</th>' for name, right in head)
    body = "".join("<tr>" + "".join(
        f'<td{" class=num" if head[i][1] else ""}>{cell}</td>' for i, cell in enumerate(row)) + "</tr>" for row in rows)
    return f'<div class="table-wrap"><table><thead><tr>{cols}</tr></thead><tbody>{body}</tbody></table></div>'


def _facts(rows: list[tuple[str, str]]) -> str:
    """Un tableau « libellé / valeur » ; les valeurs sont du HTML déjà échappé."""
    body = "".join(f'<tr><th scope="row">{_e(label)}</th><td>{value}</td></tr>' for label, value in rows)
    return f'<div class="table-wrap"><table><tbody>{body}</tbody></table></div>'


def _sign_class(change: float) -> str:
    return "up" if change > 0.005 else "down" if change < -0.005 else ""


def _change_html(change: float) -> str:
    return f'<span class="{_sign_class(change)}">{_e(fr_pct(change))}</span>'


# L'encart avant le pied de page : un simple lien vers le formulaire de l'application (ces pages sont statiques)
NEWSLETTER_BOX = ('<aside class="news" aria-label="Le brief par e-mail">'
                  '<p><strong>Recevoir le résumé chaque matin</strong>'
                  '<br><span class="muted">Gratuit, un e-mail par jour de Bourse.</span></p>'
                  '<a class="open" href="/brief#newsletter">Je m\'abonne →</a></aside>\n')


def layout(title: str, description: str, path: str, body_html: str, *, json_ld: list[dict] | None = None,
           breadcrumb: list[tuple[str, str]] | None = None, app_link: str | None = None,
           og_type: str = "website") -> str:
    """Une page HTML5 complète : en-tête, fil d'Ariane, corps, pied de page, balises pour les moteurs et JSON-LD.

    `body_html` est du HTML déjà échappé. `breadcrumb` : [(nom, chemin)], l'accueil d'abord (chemin « »).
    `app_link` : l'adresse de la page interactive, proposée par un bouton « Ouvrir dans FinVeille »."""
    full_title = f"{title} · FinVeille"
    canonical = _url(path)
    graph = list(json_ld or [])
    if breadcrumb:
        graph.append({"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i, "name": name, "item": _url(where)}
            for i, (name, where) in enumerate(breadcrumb, 1)]})
    graph.append({"@type": "Person", "@id": f"{SITE}/#auteur", "name": AUTHOR, "url": f"{SITE}/about"})
    ld = _json({"@context": "https://schema.org", "@graph": graph})
    metas = [("name", "description", description), ("name", "author", AUTHOR), ("name", "robots", "index, follow"),
             ("property", "og:title", full_title), ("property", "og:description", description),
             ("property", "og:url", canonical), ("property", "og:type", og_type),
             ("property", "og:site_name", "FinVeille"),
             ("property", "og:locale", "fr_FR"), ("property", "og:image", f"{SITE}/app/static/og.png"),
             ("name", "twitter:card", "summary_large_image")]
    meta_tags = "\n".join(f'<meta {kind}="{key}" content="{_e(value)}">' for kind, key, value in metas)

    crumbs = ""
    if breadcrumb:
        parts = [f'<a href="{_e(_href(where))}">{_e(name)}</a>' for name, where in breadcrumb[:-1]]
        parts.append(f'<span aria-current="page">{_e(breadcrumb[-1][0])}</span>')
        crumbs = f'<nav class="crumbs" aria-label="Fil d\'Ariane">{" › ".join(parts)}</nav>'
    button = f'<a class="open" href="{_e(app_link)}">{OPEN_LABEL} →</a>' if app_link else ""
    bar = f'<div class="bar">{crumbs}{button}</div>' if crumbs or button else ""
    return (
        '<!doctype html>\n<html lang="fr">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{_e(full_title)}</title>\n{meta_tags}\n"
        f'<link rel="canonical" href="{_e(canonical)}">\n'
        '<link rel="icon" type="image/png" href="/app/static/favicon.png">\n'
        f"<style>{CSS}</style>\n"
        f'<script type="application/ld+json">{ld}</script>\n</head>\n<body>\n'
        '<header class="site"><div class="wrap"><a class="brand" href="/">FinVeille</a>'
        '<nav aria-label="Navigation principale"><a href="/bourse/afrique.html">Bourses africaines</a>'
        '<a href="/resume/aujourdhui.html">Résumé du jour</a>'
        '<a href="/glossaire/index-des-termes.html">Glossaire</a></nav></div></header>\n'
        f'<div class="wrap">{bar}\n<main>\n{body_html}\n</main>\n{NEWSLETTER_BOX}</div>\n'
        '<footer class="site"><div class="wrap">'
        f'<p>FinVeille, créé par <a href="/about">{AUTHOR}</a> · <a href="mailto:{CONTACT}">{CONTACT}</a></p>'
        '<p><a href="/mentions-legales">Mentions légales</a> · <a href="/confidentialite">Confidentialité</a></p>'
        "</div></footer>\n</body>\n</html>\n")


# --- Glossaire ---------------------------------------------------------------------------------------------------
def glossary_path(term: str) -> str:
    return f"glossaire/{slug(term) or 'terme'}.html"


def glossary_page(term: str, section: str, definition: str, related: list[str]) -> tuple[str, str]:
    """La page d'un terme du glossaire : (chemin, html)."""
    path = glossary_path(term)
    neighbours = [name for name in related if name != term]
    body = [f"<h1>{_e(term)} : définition</h1>",
            f'<p class="lead">{_e(definition)}</p>',
            f'<p class="muted">Rubrique : {_e(section)}. Définition rédigée par {AUTHOR} pour FinVeille.</p>']
    if neighbours:
        links = "".join(f'<li><a href="{_e(_href(glossary_path(name)))}">{_e(name)}</a></li>' for name in neighbours)
        body.append(f'<h2>Termes voisins</h2><ul class="cols">{links}</ul>')
    body.append(f'<p><a href="{_href(GLOSSARY_INDEX_PATH)}">Tous les termes du glossaire</a></p>')
    ld = [{"@type": "DefinedTerm", "@id": f"{_url(path)}#terme", "name": term, "description": definition,
           "url": _url(path), "inLanguage": "fr",
           "inDefinedTermSet": _url(GLOSSARY_INDEX_PATH)}]
    crumbs = [("Accueil", ""), ("Glossaire", GLOSSARY_INDEX_PATH), (term, path)]
    page = layout(f"{term} : définition", _trim(definition), path, "\n".join(body), json_ld=ld, breadcrumb=crumbs,
                  app_link="/glossary")
    return path, page


def glossary_index(glossary: dict[str, tuple[str, str]], sections: list[str]) -> tuple[str, str]:
    """La page qui liste tous les termes, par rubrique : (chemin, html)."""
    names = [*sections, *[s for s in dict.fromkeys(sec for sec, _ in glossary.values()) if s not in sections]]
    body = ["<h1>Glossaire de la finance et de l'économie</h1>",
            f'<p class="lead">{len(glossary)} termes de la finance, de la Bourse et de l\'économie, expliqués en '
            "quelques lignes.</p>"]
    entries = []
    for section in names:
        terms = sorted((t for t, (sec, _) in glossary.items() if sec == section), key=lambda t: slug(t))
        if not terms:
            continue
        links = "".join(f'<li><a href="{_e(_href(glossary_path(t)))}">{_e(t)}</a></li>' for t in terms)
        body.append(f"<h2>{_e(section)}</h2><ul class=\"cols\">{links}</ul>")
        entries += [{"@type": "DefinedTerm", "name": t, "url": _url(glossary_path(t))} for t in terms]
    ld = [{"@type": "DefinedTermSet", "@id": _url(GLOSSARY_INDEX_PATH), "name": "Glossaire FinVeille",
           "url": _url(GLOSSARY_INDEX_PATH), "inLanguage": "fr", "hasDefinedTerm": entries}]
    page = layout("Glossaire de la finance et de l'économie : tous les termes",
                  "Définitions simples des termes de la finance, de la Bourse et de l'économie : action, obligation, "
                  "taux directeur, inflation, dividende, volatilité…", GLOSSARY_INDEX_PATH, "\n".join(body),
                  json_ld=ld, breadcrumb=[("Accueil", ""), ("Glossaire", GLOSSARY_INDEX_PATH)], app_link="/glossary")
    return GLOSSARY_INDEX_PATH, page


# --- Bourses africaines ------------------------------------------------------------------------------------------
def exchange_of(symbol: str):
    """La place (clé, nom, ville et pays, filtre) d'un symbole, ou None."""
    return next((ex for ex in EXCHANGES if ex[3](symbol)), None)


def exchange_by_key(key: str):
    return next((ex for ex in EXCHANGES if ex[0] == key), None)


def _short_place(ex) -> str:
    """Le nom court d'une place : « BRVM » ou « Bourse de Johannesburg (JSE) »."""
    return ex[1].split(",")[0]


def _place_phrase(ex) -> str:
    """« sur la BRVM », « sur la bourse de Johannesburg (JSE) »."""
    name = _short_place(ex)
    return "sur la " + (name[0].lower() + name[1:] if name.startswith("Bourse") else name)


def is_index(q) -> bool:
    """Un indice : symbole Yahoo en « ^ », ou code d'indice d'une place (« BRVM:BRVM-C », « NSE:ASI », « CSE:MASI »)."""
    symbol = q.symbol
    return symbol.startswith("^") or symbol.split(":", 1)[-1] in INDEX_CODES


def currency_of(q) -> tuple[str, str] | None:
    """(code, nom) de la devise d'une valeur, déduite de sa place puis de son pays ; None si inconnue."""
    by_place = {"johannesburg": "Afrique du Sud", "le-caire": "Égypte", "lagos": "Nigeria", "nairobi": "Kenya",
                "casablanca": "Maroc", "brvm": "Sénégal"}
    ex = exchange_of(q.symbol)
    return CURRENCIES.get(q.group) or (CURRENCIES.get(by_place.get(ex[0], "")) if ex else None)


def stock_path(q) -> str:
    """Le chemin de la page d'une valeur : « bourse/brvm-sonatel.html »."""
    ex = exchange_of(q.symbol)
    return f"bourse/{ex[0] if ex else 'afrique'}-{slug(q.name) or slug(q.symbol) or 'valeur'}.html"


def _stock_link(q) -> str:
    return f'<a href="{_e(_href(stock_path(q)))}">{_e(q.name)}</a>'


def _cours(q, *, with_currency: bool = True) -> str:
    """Le dernier cours en français, avec la devise pour une action (« 12 345 FCFA »)."""
    text = fr_number(q.last)
    cur = currency_of(q)
    return f"{text}{NBSP}{cur[0]}" if with_currency and cur and not is_index(q) else text


def _series(q, closes) -> list[tuple[str, float]]:
    """Les clôtures à tracer : celles de l'historique du cours, ou `closes` (de la base) si elles sont plus longues."""
    points = []
    history = getattr(q, "history", None)
    if history is not None:
        for stamp, value in history.dropna().items():
            label = stamp.date().isoformat() if hasattr(stamp, "date") else str(stamp)
            points.append((label, float(value)))
    other = [(str(day), float(value)) for day, value in closes or []]
    return (other if len(other) > len(points) else points)[-120:]


def _day_label(label: str) -> str:
    try:
        return fr_date(date.fromisoformat(label[:10]))
    except ValueError:
        return label


def _chart(points: list[tuple[str, float]], name: str) -> str:
    """Un petit graphique SVG (une ligne), sans bibliothèque ; au moins 3 points, sinon une phrase d'attente."""
    if len(points) < 3:
        return ('<p class="muted">Le graphique n\'est pas encore disponible : l\'historique se construit jour après '
                "jour, une séance après l'autre.</p>")
    width, height, pad = 600, 160, 8
    values = [value for _, value in points]
    low, high = min(values), max(values)
    span = (high - low) or 1.0
    step = (width - 2 * pad) / (len(points) - 1)
    coords = [(pad + i * step, pad + (height - 2 * pad) * (1 - (value - low) / span) if high != low else height / 2)
              for i, value in enumerate(values)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in coords)
    area = f"{coords[0][0]:.1f},{height - pad} {line} {coords[-1][0]:.1f},{height - pad}"
    trend = "up" if values[-1] >= values[0] else "down"
    first, last = _day_label(points[0][0]), _day_label(points[-1][0])
    label = f"Évolution de {name} du {first} au {last}"
    return (f'<svg class="chart {trend}" viewBox="0 0 {width} {height}" role="img" aria-label="{_e(label)}">'
            f'<polygon class="area" points="{area}"/><polyline class="line" points="{line}"/></svg>'
            f'<p class="muted">Clôtures du {_e(first)} au {_e(last)} · plus bas {_e(fr_number(low))} · '
            f"plus haut {_e(fr_number(high))}</p>")


def _movement(change: float) -> str:
    """« a progressé de 1,25 % », « a reculé de 0,40 % » ou « a terminé stable »."""
    if abs(change) < 0.05:
        return "a terminé stable"
    return f"a {'progressé' if change > 0 else 'reculé'} de {fr_pct(abs(change), sign=False)}"


def stock_page(q, peers: list, day: date, closes: list[tuple[str, float]] | None = None, *,
               index: bool | None = None) -> tuple[str, str]:
    """La page d'une valeur ou d'un indice africain : (chemin, html). `peers` : les autres valeurs du même pays."""
    ex = exchange_of(q.symbol)
    indice = is_index(q) if index is None else index
    path = stock_path(q)
    cur = currency_of(q)
    unit = "points" if indice else (cur[0] if cur else "")
    price = f"{fr_number(q.last)}{NBSP}{unit}".strip()
    change = q.change
    when = fr_date(day)
    title = f"{q.name} : cours {'' if indice else "de l'action "}aujourd'hui"
    where = f"{_short_place(ex)}, {q.group}" if ex else q.group
    description = (f"Cours de {q.name} ({where}) le {when} : {price}, {fr_pct(change)} sur la séance. "
                   f"Clôture précédente, graphique et autres valeurs de {q.group}.")

    arrow = "▲" if change > 0.005 else "▼" if change < -0.005 else "■"
    series = _series(q, closes)
    facts = [("Cours", _e(price)), ("Clôture précédente", _e(f"{fr_number(q.previous)}{NBSP}{unit}".strip())),
             ("Variation", _change_html(change)), ("Date de séance", _e(when))]
    if ex:
        facts.append(("Place", f'<a href="{_e(_href(f"bourse/{ex[0]}.html"))}">{_e(ex[1])}</a>'))
    facts.append(("Pays", _e(q.group)))
    if cur and not indice:
        facts.append(("Devise", _e(f"{cur[0]} ({cur[1]})")))
    subject = f"L'indice {q.name}" if indice else f"Le titre {q.name}"
    text = f"{subject} {_movement(change)} à {price} lors de la séance du {when}"
    text += f" {_place_phrase(ex)}." if ex else "."
    if len(series) >= 3:
        first, last = series[0][1], series[-1][1]
        if first:
            text += (f" Depuis le {_day_label(series[0][0])}, le cours est passé de {fr_number(first)} à "
                     f"{fr_number(last)} ({fr_pct((last / first - 1) * 100)}).")
    body = [f"<h1>{_e(title)}</h1>",
            f'<p class="price">{_e(fr_number(q.last))} <small>{_e(unit)}</small></p>',
            f'<p class="change {_sign_class(change)}">{arrow} {_e(fr_pct(change))} sur la séance du {_e(when)}</p>',
            _chart(series, q.name), "<h2>Les chiffres de la séance</h2>", _facts(facts),
            f"<h2>{_e(q.name)} en bref</h2>", f"<p>{_e(text)}</p>",
            '<p class="muted">Cours fournis à titre indicatif, parfois différés. Ce n\'est pas un conseil en '
            "investissement.</p>"]
    others = [p for p in peers if p.symbol != q.symbol][:12]
    if others:
        rows = [[_stock_link(p), _e(_cours(p)), _change_html(p.change)] for p in others]
        body += [f"<h2>Autres valeurs de {_e(q.group)}</h2>",
                 _table([("Valeur", False), ("Cours", True), ("Variation", True)], rows)]
    about = {"@type": "Thing" if indice else "Corporation", "name": q.name, "tickerSymbol": q.symbol}
    ld = [{"@type": "WebPage", "@id": _url(path), "url": _url(path), "name": title, "description": description,
           "inLanguage": "fr", "about": about, "dateModified": day.isoformat()}]
    crumbs = [("Accueil", ""), ("Bourses africaines", AFRICA_HUB_PATH)]
    if ex:
        crumbs.append((ex[1], f"bourse/{ex[0]}.html"))
    crumbs.append((q.name, path))
    page = layout(title, description, path, "\n".join(body), json_ld=ld, breadcrumb=crumbs,
                  app_link=f"/fiche?s={quote(q.symbol, safe=':')}")
    return path, page


def _quotes_rows(quotes: list, *, country: bool = False) -> list[list[str]]:
    # le pays sous le nom plutôt qu'en colonne : la variation reste visible sur un téléphone
    return [[_stock_link(q) + (f'<br><span class="muted">{_e(q.group)}</span>' if country else ""), _e(_cours(q)),
             _change_html(q.change)] for q in quotes]


def _quotes_head(country: bool = False) -> list[tuple[str, bool]]:
    return [("Valeur", False), ("Cours", True), ("Variation", True)]


def _synthesis(stocks: list) -> str:
    """« 8 valeurs suivies : 5 en hausse, 2 en baisse, 1 stable. Plus forte hausse : … »"""
    ups = sum(q.change > 0.005 for q in stocks)
    downs = sum(q.change < -0.005 for q in stocks)
    flat = len(stocks) - ups - downs
    text = (f"{len(stocks)} valeur{'s' if len(stocks) > 1 else ''} suivie{'s' if len(stocks) > 1 else ''} : "
            f"{ups} en hausse, {downs} en baisse, {flat} stable{'s' if flat > 1 else ''}.")
    best = max(stocks, key=lambda q: q.change)
    worst = min(stocks, key=lambda q: q.change)
    if best.change > 0.005:
        text += f" Plus forte hausse : {best.name} ({fr_pct(best.change)})."
    if worst.change < -0.005:
        text += f" Plus forte baisse : {worst.name} ({fr_pct(worst.change)})."
    return text


def exchange_page(key: str, indices: list, stocks: list, day: date) -> tuple[str, str]:
    """La page d'une place (indices puis actions triées par variation) : (chemin, html)."""
    ex = exchange_by_key(key)
    if ex is None:
        raise KeyError(key)
    path = f"bourse/{key}.html"
    mine_indices = [q for q in indices if ex[3](q.symbol)]
    mine = sorted((q for q in stocks if ex[3](q.symbol)), key=lambda q: q.change, reverse=True)
    title = f"{ex[1]} aujourd'hui : cours et indices"
    when = fr_date(day)
    summary = _synthesis(mine) if mine else "Les cours de cette place ne sont pas disponibles pour le moment."
    intro = f"Séance du {when} à {ex[2]}. {summary}"
    multi = len({q.group for q in [*mine_indices, *mine]}) > 1
    body = [f"<h1>{_e(title)}</h1>", f'<p class="lead">{_e(intro)}</p>']
    if mine_indices:
        body += ["<h2>Indices</h2>", _table(_quotes_head(multi), _quotes_rows(mine_indices, country=multi))]
    if mine:
        body += ["<h2>Actions, de la plus forte hausse à la plus forte baisse</h2>",
                 _table(_quotes_head(multi), _quotes_rows(mine, country=multi))]
    body.append('<p class="muted">Cours fournis à titre indicatif, parfois différés. Ce n\'est pas un conseil en '
                "investissement.</p>")
    description = _trim(f"{ex[1]} le {when} : {summary} Indices et cours de toutes les valeurs suivies.", 200)
    ld = [{"@type": "WebPage", "@id": _url(path), "url": _url(path), "name": title, "description": description,
           "inLanguage": "fr", "dateModified": day.isoformat()}]
    page = layout(title, description, path, "\n".join(body), json_ld=ld,
                  breadcrumb=[("Accueil", ""), ("Bourses africaines", AFRICA_HUB_PATH), (ex[1], path)],
                  app_link="/markets?view=afrique")
    return path, page


def africa_hub(indices: list, stocks: list, day: date) -> tuple[str, str]:
    """La page d'accueil des bourses africaines : (chemin, html)."""
    title = "Bourses africaines aujourd'hui : Johannesburg, Le Caire, Lagos, BRVM, Nairobi, Casablanca"
    when = fr_date(day)
    body = [f"<h1>{_e(title)}</h1>",
            f'<p class="lead">Les cours des grandes places financières d\'Afrique le {_e(when)} : la bourse de '
            "Johannesburg (JSE), la bourse égyptienne du Caire (EGX), celle de Lagos (NGX), la BRVM qui réunit huit "
            "pays d'Afrique de l'Ouest, la bourse de Nairobi (NSE) et celle de Casablanca. Chaque place a sa page, chaque "
            "valeur aussi.</p>"]
    present = []
    for ex in EXCHANGES:
        its = [q for q in indices if ex[3](q.symbol)]
        sts = [q for q in stocks if ex[3](q.symbol)]
        if not its and not sts:
            continue
        present.append((ex, its, sts))
        line = f'<h2><a href="{_e(_href(f"bourse/{ex[0]}.html"))}">{_e(ex[1])}</a></h2>'
        if its:
            main = its[0]
            line += (f"<p>{_stock_link(main)} : {_e(_cours(main))} {_change_html(main.change)}. "
                     f"{len(sts)} valeur{'s' if len(sts) > 1 else ''} suivie{'s' if len(sts) > 1 else ''}.</p>")
        else:
            line += f"<p>{len(sts)} valeur{'s' if len(sts) > 1 else ''} suivie{'s' if len(sts) > 1 else ''}.</p>"
        body.append(line)
    risers = sorted((q for q in stocks if q.change > 0.005), key=lambda q: q.change, reverse=True)[:5]
    fallers = sorted((q for q in stocks if q.change < -0.005), key=lambda q: q.change)[:5]
    if risers:
        body += ["<h2>Plus fortes hausses</h2>", _table(_quotes_head(True), _quotes_rows(risers, country=True))]
    if fallers:
        body += ["<h2>Plus fortes baisses</h2>", _table(_quotes_head(True), _quotes_rows(fallers, country=True))]
    if present:
        body.append("<h2>Toutes les valeurs</h2>")
        for ex, its, sts in present:
            links = "".join(f"<li>{_stock_link(q)}</li>" for q in [*its, *sts])
            body.append(f"<h3>{_e(_short_place(ex))}</h3><ul class=\"cols\">{links}</ul>")
    else:
        body.append('<p class="muted">Les cours ne sont pas disponibles pour le moment.</p>')
    body.append('<p class="muted">Cours fournis à titre indicatif, parfois différés. Ce n\'est pas un conseil en '
                "investissement.</p>")
    description = (f"Les bourses africaines le {when} : Johannesburg, Le Caire, Lagos, BRVM, Nairobi et Casablanca. "
                   "Indices, plus fortes hausses et baisses, cours de chaque valeur.")
    ld = [{"@type": "CollectionPage", "@id": _url(AFRICA_HUB_PATH), "url": _url(AFRICA_HUB_PATH), "name": title,
           "description": description, "inLanguage": "fr", "dateModified": day.isoformat()}]
    page = layout(title, description, AFRICA_HUB_PATH, "\n".join(body), json_ld=ld,
                  breadcrumb=[("Accueil", ""), ("Bourses africaines", AFRICA_HUB_PATH)],
                  app_link="/markets?view=afrique")
    return AFRICA_HUB_PATH, page


# --- Résumé du jour ----------------------------------------------------------------------------------------------
def daily_path(day: date) -> str:
    return f"resume/{day.isoformat()}.html"


def daily_page(day: date, market_sentence: str, headlines: list[tuple[str, str, str, str]], africa_movers: list,
               word: tuple[str, str], archive: list[date]) -> tuple[str, str]:
    """Le résumé économique et financier d'un jour : (chemin, html). `africa_movers` : des Quote déjà triés."""
    path = daily_path(day)
    when = fr_date(day)
    title = f"Résumé économique et financier du {when}"
    titles = " ; ".join(h[1] for h in headlines[:3])
    pieces = [piece for piece in (market_sentence.strip(), f"À la une : {titles}." if titles else "") if piece]
    description = _trim(" ".join(pieces) or f"Les marchés et l'actualité économique du {when}.")
    body = [f"<h1>{_e(title)}</h1>",
            f'<p class="muted">{_e(fr_date(day, weekday=True))} · par {AUTHOR}</p>']
    if market_sentence.strip():
        body.append(f'<p class="lead">{_e(market_sentence.strip())}</p>')
    if headlines:
        items = []
        for rubric, headline, source, url in headlines:
            safe = _safe_url(url)
            link = (f'<a href="{_e(safe)}" rel="nofollow noopener">{_e(headline)}</a>' if safe else _e(headline))
            items.append(f"<li><strong>{_e(rubric)}</strong> : {link} — {_e(source)}</li>")
        body.append(f'<h2>À la une</h2><ul class="plain">{"".join(items)}</ul>')
    if africa_movers:
        body += ["<h2>Bourses africaines</h2>", _table(_quotes_head(), _quotes_rows(africa_movers)),
                 f'<p><a href="{_href(AFRICA_HUB_PATH)}">Toutes les bourses africaines</a></p>']
    if word and word[0]:
        body.append(f'<h2>Le mot du jour</h2><div class="card"><h3><a href="{_e(_href(glossary_path(word[0])))}">'
                    f"{_e(word[0])}</a></h3><p>{_e(word[1])}</p></div>")
    previous = [d for d in sorted(set(archive), reverse=True) if d < day][:14]
    if previous:
        links = "".join(f'<li><a href="{_e(_href(daily_path(d)))}">{_e(fr_date(d, weekday=True))}</a></li>'
                        for d in previous)
        body.append(f'<h2>Jours précédents</h2><ul class="cols">{links}</ul>'
                    f'<p><a href="{_href(ARCHIVES_PATH)}">Toutes les archives</a></p>')
    body.append('<p class="muted">Résumé rédigé automatiquement par FinVeille à partir de sources publiques. Ce n\'est '
                "pas un conseil en investissement.</p>")
    me = {"@id": f"{SITE}/#auteur"}
    ld = [{"@type": "NewsArticle", "@id": f"{_url(path)}#article", "headline": _trim(title, 110),
           "description": description, "datePublished": day.isoformat(), "dateModified": day.isoformat(),
           "inLanguage": "fr", "author": me, "publisher": me,
           "mainEntityOfPage": {"@type": "WebPage", "@id": _url(path)}}]
    page = layout(title, description, path, "\n".join(body), json_ld=ld, og_type="article",
                  breadcrumb=[("Accueil", ""), ("Résumé du jour", LATEST_DAILY_PATH), (when, path)], app_link="/brief")
    return path, page


def daily_latest(daily_html: str) -> str:
    """Le même html pour `resume/aujourdhui.html`, avec le canonical (et og:url) sur la page datée : les moteurs ne
    voient pas deux fois le même contenu."""
    match = re.search(rf'<link rel="canonical" href="({re.escape(SITE)}/resume/\d{{4}}-\d{{2}}-\d{{2}}\.html)">',
                      daily_html)
    if not match:
        return daily_html
    dated = match.group(1)
    page = daily_html.replace(match.group(0), f'<link rel="canonical" href="{dated}">', 1)
    return re.sub(r'(<meta property="og:url" content=")[^"]*(")', lambda m: m.group(1) + dated + m.group(2), page,
                  count=1)


def archive_page(days: list[date]) -> tuple[str, str]:
    """La liste de tous les résumés, du plus récent au plus ancien : (chemin, html)."""
    ordered = sorted(set(days), reverse=True)
    title = "Archives des résumés économiques et financiers"
    links = "".join(f'<li><a href="{_e(_href(daily_path(d)))}">Résumé du {_e(fr_date(d, weekday=True))}</a></li>'
                    for d in ordered)
    body = [f"<h1>{_e(title)}</h1>",
            f'<p class="lead">Chaque jour, FinVeille résume les marchés et l\'actualité économique. '
            f'<a href="{_href(LATEST_DAILY_PATH)}">Lire le résumé du jour</a>.</p>',
            f'<ul class="plain">{links}</ul>' if links else '<p class="muted">Aucun résumé pour le moment.</p>']
    page = layout(title, "Tous les résumés quotidiens de l'actualité économique et des marchés, jour après jour.",
                  ARCHIVES_PATH, "\n".join(body),
                  breadcrumb=[("Accueil", ""), ("Résumé du jour", LATEST_DAILY_PATH), ("Archives", ARCHIVES_PATH)],
                  app_link="/brief")
    return ARCHIVES_PATH, page


# --- Plan du site ------------------------------------------------------------------------------------------------
def sitemap(entries: list[tuple[str, str | None]]) -> str:
    """Le plan du site (XML) : [(chemin relatif ou « », date de dernière modification ISO ou None)]."""
    urls = []
    for path, lastmod in entries:
        mod = f"<lastmod>{_e(lastmod)}</lastmod>" if lastmod else ""
        urls.append(f"<url><loc>{_e(_url(path))}</loc>{mod}</url>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            + "".join(urls) + "</urlset>\n")
