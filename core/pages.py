"""Pages HTML statiques pour les moteurs de recherche : glossaire, bourses africaines, résumé du jour, simulateurs.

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

from core.simulators import (amortization, borrowing_capacity, doubling_time, future_value, loan_payment,
                             purchasing_power, savings_plan)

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
code{font:.92em ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;overflow-wrap:anywhere}
.formula{text-align:center}
.formula code{font-size:1.05rem}
.sim{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px 18px;margin:1em 0}
.sim .fields{display:grid;grid-template-columns:minmax(0,1fr);gap:12px}
.sim label{display:block;font-weight:600;font-size:.92rem;margin-bottom:4px}
.sim input{width:100%;font:inherit;padding:10px 12px;border:1px solid var(--line);border-radius:8px;
background:var(--bg);color:var(--fg)}
.sim input:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
.sim output.results{display:block;margin-top:16px;border-top:1px solid var(--line)}
.res{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:baseline;gap:2px 16px;padding:9px 0;
border-bottom:1px solid var(--line)}
.res:last-child{border-bottom:0}
.res strong{margin-left:auto;text-align:right}
.res.main strong{font-size:1.4rem;color:var(--accent)}
@media (min-width:640px){.sim .fields{grid-template-columns:repeat(2,minmax(0,1fr))}}
.chart.bars .paid{fill:var(--accent)}
.chart.bars .gain{fill:var(--up)}
.legend{font-size:.88rem;color:var(--muted);margin:.3em 0}
.sw{display:inline-block;width:.8em;height:.8em;border-radius:2px;margin:0 .4em 0 1em;vertical-align:-.05em}
.sw:first-child{margin-left:0}
.sw.paid{background:var(--accent)}
.sw.gain{background:var(--up)}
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
           og_type: str = "website", script: str = "") -> str:
    """Une page HTML5 complète : en-tête, fil d'Ariane, corps, pied de page, balises pour les moteurs et JSON-LD.

    `body_html` est du HTML déjà échappé. `breadcrumb` : [(nom, chemin)], l'accueil d'abord (chemin « »).
    `app_link` : l'adresse de la page interactive, proposée par un bouton « Ouvrir dans FinVeille ».
    `script` : du JavaScript écrit par nous (jamais de données saisies), inséré en fin de page dans un <script>."""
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
        '<a href="/simulateur/tous-les-simulateurs.html">Simulateurs</a>'
        '<a href="/glossaire/index-des-termes.html">Glossaire</a></nav></div></header>\n'
        f'<div class="wrap">{bar}\n<main>\n{body_html}\n</main>\n{NEWSLETTER_BOX}</div>\n'
        '<footer class="site"><div class="wrap">'
        f'<p>FinVeille, créé par <a href="/about">{AUTHOR}</a> · <a href="mailto:{CONTACT}">{CONTACT}</a></p>'
        '<p><a href="/mentions-legales">Mentions légales</a> · <a href="/confidentialite">Confidentialité</a></p>'
        "</div></footer>\n" + (f"<script>{script.replace('</', '<\\/')}</script>\n" if script else "")
        + "</body>\n</html>\n")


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


# --- Simulateurs -------------------------------------------------------------------------------------------------
# Une page par simulateur : un petit calculateur en JavaScript (écrit ici, sans bibliothèque) et, lisible sans
# JavaScript, l'explication, la formule, un exemple calculé à la génération par core/simulators.py et la FAQ.
SIMULATOR_HUB_PATH = "simulateur/tous-les-simulateurs.html"
SIMULATOR_NOTE = "Simulation indicative, hors frais de dossier et de garantie. Ce n'est pas un conseil financier."
SIMULATOR_TITLES = {
    "credit-immobilier": "Simulateur de crédit immobilier : mensualité et coût total",
    "capacite-emprunt": "Calculer sa capacité d'emprunt (règle des 35 %)",
    "interets-composes": "Calcul des intérêts composés : simulateur d'épargne",
    "inflation": "Calculer l'impact de l'inflation sur son pouvoir d'achat",
    "regle-de-72": "Règle de 72 : en combien de temps un placement double-t-il ?",
}
SIMULATOR_SUMMARIES = {  # la phrase de chaque simulateur sur la page qui les réunit
    "credit-immobilier": "la mensualité, le coût des intérêts et de l'assurance d'un prêt immobilier à taux fixe.",
    "capacite-emprunt": "la somme que vos revenus permettent d'emprunter sans dépasser 35 % d'endettement.",
    "interets-composes": "ce que devient une épargne avec un capital de départ, des versements et un rendement.",
    "inflation": "ce que vaudra une somme dans quelques années quand les prix augmentent.",
    "regle-de-72": "la durée qu'un placement met à doubler, par la règle de 72 et par le calcul exact.",
}


def simulator_path(name: str) -> str:
    return f"simulateur/{name}.html"


# Le JavaScript : des fonctions pures (testées avec node contre core/simulators.py), puis la liaison avec le formulaire.
# Les chiffres sont écrits avec textContent ; aucun texte saisi n'est jamais interprété comme du HTML ou du code.
_JS_BASE = r"""
var FR0 = new Intl.NumberFormat('fr-FR', {style: 'currency', currency: 'EUR', minimumFractionDigits: 0,
  maximumFractionDigits: 0});
var FR2 = new Intl.NumberFormat('fr-FR', {style: 'currency', currency: 'EUR', minimumFractionDigits: 2,
  maximumFractionDigits: 2});
var FRN = new Intl.NumberFormat('fr-FR', {minimumFractionDigits: 2, maximumFractionDigits: 2});
var FRY = {format: function (x) { return FRN.format(x) + ' ans'; }};
var FRP = {format: function (x) { return FRN.format(x) + ' %'; }};
function fvNum(text) {
  var x = Number(String(text).replace(',', '.'));
  return String(text).trim() === '' || !isFinite(x) ? NaN : x;
}
"""

_JS_LOAN = r"""
function fvLoan(p, r, y) {
  var i = r / 1200, n = Math.round(y * 12);
  return i === 0 ? p / n : p * i / (1 - Math.pow(1 + i, -n));
}
"""

_JS_BIND = r"""
(function () {
  if (typeof document === 'undefined') return;
  var form = document.getElementById('sim'), out = form.querySelector('output');
  var fields = form.querySelectorAll('input'), cells = out.querySelectorAll('[data-r]');
  function run() {
    var v = {}, k, r;
    for (k = 0; k < fields.length; k++) v[fields[k].name] = fvNum(fields[k].value);
    r = fvCompute(v);
    for (k = 0; k < cells.length; k++) {
      var key = cells[k].getAttribute('data-r');
      cells[k].textContent = r && isFinite(r[key]) ? FORMATS[key].format(r[key]) : '—';
    }
  }
  form.addEventListener('input', run);
  form.addEventListener('submit', function (e) { e.preventDefault(); });
  run();
})();
"""

_JS_CREDIT = _JS_LOAN + r"""
function fvCompute(v) {
  var a = isNaN(v.assurance) ? 0 : v.assurance, n = Math.round(v.duree * 12);
  if (!(v.montant > 0 && v.taux >= 0 && n >= 1 && a >= 0)) return null;
  var m = fvLoan(v.montant, v.taux, v.duree), ins = v.montant * a / 1200;
  return {mensualite: m, avecAssurance: m + ins, interets: m * n - v.montant, assurance: ins * n,
    total: (m + ins) * n};
}
var FORMATS = {mensualite: FR2, avecAssurance: FR2, interets: FR0, assurance: FR0, total: FR0};
"""

_JS_CAPACITY = _JS_LOAN + r"""
function fvCapacity(revenus, charges, taux, duree, assurance) {
  var perEuro = fvLoan(1, taux, duree) + assurance / 1200;
  return (revenus * 0.35 - charges) / perEuro;
}
function fvCompute(v) {
  var c = isNaN(v.charges) ? 0 : v.charges, a = isNaN(v.assurance) ? 0 : v.assurance;
  var n = Math.round(v.duree * 12);
  if (!(v.revenus > 0 && c >= 0 && v.taux >= 0 && n >= 1 && a >= 0)) return null;
  var budget = v.revenus * 0.35 - c;
  if (!(budget > 0)) return null;
  var capacite = fvCapacity(v.revenus, c, v.taux, v.duree, a);
  return {budget: budget, capacite: capacite, interets: capacite * (fvLoan(1, v.taux, v.duree) * n - 1),
    assurance: capacite * a / 1200 * n};
}
var FORMATS = {budget: FR2, capacite: FR0, interets: FR0, assurance: FR0};
"""

_JS_COMPOUND = r"""
function fvFuture(c, m, a, y) {
  var i = Math.pow(1 + a / 100, 1 / 12) - 1, n = Math.round(y * 12), g = Math.pow(1 + i, n);
  return c * g + (i ? m * (g - 1) / i : m * n);
}
function fvCompute(v) {
  var n = Math.round(v.duree * 12);
  if (!(v.capital >= 0 && v.versement >= 0 && v.rendement > -100 && n >= 1)) return null;
  var fin = fvFuture(v.capital, v.versement, v.rendement, v.duree), paid = v.capital + v.versement * n;
  return {capitalFinal: fin, verse: paid, interets: fin - paid, part: fin ? (fin - paid) / fin * 100 : 0};
}
var FORMATS = {capitalFinal: FR0, verse: FR0, interets: FR0, part: FRP};
"""

_JS_INFLATION = r"""
function fvPower(m, infl, y) { return m / Math.pow(1 + infl / 100, y); }
function fvCompute(v) {
  if (!(v.montant >= 0 && v.inflation > -100 && v.annees >= 0)) return null;
  var p = fvPower(v.montant, v.inflation, v.annees);
  return {pouvoir: p, perte: v.montant - p, part: v.montant ? (v.montant - p) / v.montant * 100 : 0,
    necessaire: v.montant * Math.pow(1 + v.inflation / 100, v.annees)};
}
var FORMATS = {pouvoir: FR0, perte: FR0, part: FRP, necessaire: FR0};
"""

_JS_RULE72 = r"""
function fvDoubling(r) { return [72 / r, Math.log(2) / Math.log(1 + r / 100)]; }
function fvCompute(v) {
  if (!(v.rendement > 0)) return null;
  var d = fvDoubling(v.rendement);
  return {approx: d[0], exact: d[1], ecart: d[0] - d[1]};
}
var FORMATS = {approx: FRY, exact: FRY, ecart: FRY};
"""


def _eur(value: float, decimals: int = 0) -> str:
    return f"{fr_number(value, decimals)}{NBSP}€"


def _rate(value: float) -> str:
    """« 3 % », « 3,5 % » : le taux sans zéros inutiles."""
    return f"{fr_number(value, 2).rstrip('0').rstrip(',')}{NBSP}%"


def _years(value: float) -> str:
    return f"{fr_number(value, 2)}{NBSP}ans"


def _sim_form(fields: list[tuple[str, str, str]], results: list[tuple[str, str, str, bool]]) -> str:
    """Le formulaire et son résultat. `fields` : (nom, libellé, valeur par défaut) ; `results` : (clé, libellé, texte
    calculé d'avance, mis en avant). Sans JavaScript, le résultat montre l'exemple."""
    inputs = "".join(
        f'<div><label for="{n}">{_e(label)}</label><input id="{n}" name="{n}" type="number" inputmode="decimal" '
        f'step="any" value="{_e(default)}" autocomplete="off"></div>' for n, label, default in fields)
    rows = "".join(
        f'<span class="res{" main" if main else ""}"><span class="k">{_e(label)}</span>'
        f'<strong data-r="{key}">{_e(text)}</strong></span>' for key, label, text, main in results)
    names = " ".join(n for n, *_ in fields)
    return ('<noscript><p class="muted">Le calcul en direct demande JavaScript. Les chiffres ci-dessous sont ceux de '
            "l'exemple, calculé d'avance.</p></noscript>\n"
            f'<form id="sim" class="sim" aria-label="Simulateur" novalidate><div class="fields">{inputs}</div>'
            f'<output class="results" for="{names}" aria-live="polite">{rows}</output></form>')


def _sim_chart(rows: list[tuple[int, float, float]], label: str) -> str:
    """Un graphique SVG en barres empilées, une barre par année : (année, versé, intérêts) ; sans bibliothèque."""
    width, height, pad = 600, 200, 6
    top = max(paid + gain for _, paid, gain in rows) or 1.0
    slot = (width - 2 * pad) / len(rows)
    bar, base = slot * 0.72, height - pad
    scale = (height - 2 * pad) / top
    shapes = []
    for k, (_, paid, gain) in enumerate(rows):
        x = pad + k * slot + (slot - bar) / 2
        shapes.append(f'<rect class="paid" x="{x:.1f}" y="{base - paid * scale:.1f}" width="{bar:.1f}" '
                      f'height="{paid * scale:.1f}"/>')
        shapes.append(f'<rect class="gain" x="{x:.1f}" y="{base - (paid + gain) * scale:.1f}" width="{bar:.1f}" '
                      f'height="{gain * scale:.1f}"/>')
    return (f'<svg class="chart bars" viewBox="0 0 {width} {height}" role="img" aria-label="{_e(label)}">'
            f'{"".join(shapes)}</svg><p class="legend"><span class="sw paid"></span>Somme versée'
            '<span class="sw gain"></span>Intérêts gagnés</p>')


def _sim_faq(faq: list[tuple[str, str]]) -> str:
    return "<h2>Questions fréquentes</h2>" + "".join(f"<h3>{_e(q)}</h3><p>{_e(a)}</p>" for q, a in faq)


def _sim_others(current: str) -> str:
    links = "".join(f'<li><a href="{_e(_href(simulator_path(name)))}">{_e(title)}</a></li>'
                    for name, title in SIMULATOR_TITLES.items() if name != current)
    return (f'<h2>Les autres simulateurs</h2><ul class="plain">{links}</ul>'
            f'<p><a href="{_href(SIMULATOR_HUB_PATH)}">Tous les simulateurs</a></p>')


def _sim_page(name: str, description: str, lead: str, form: str, explain: str, example: str, faq: list[tuple[str, str]],
              script: str, *, chart: str = "") -> tuple[str, str]:
    """La page d'un simulateur : (chemin, html). `explain` et `example` sont du HTML déjà échappé."""
    path, title = simulator_path(name), SIMULATOR_TITLES[name]
    body = [f"<h1>{_e(title)}</h1>", f'<p class="lead">{_e(lead)}</p>', "<h2>Le simulateur</h2>", form,
            "<h2>Comment ça marche</h2>", explain, "<h2>Exemple chiffré</h2>", example, chart, _sim_faq(faq),
            _sim_others(name), f'<p class="muted">{_e(SIMULATOR_NOTE)}</p>']
    me = {"@id": f"{SITE}/#auteur"}
    ld = [{"@type": "WebApplication", "@id": f"{_url(path)}#application", "name": title, "url": _url(path),
           "description": description, "applicationCategory": "FinanceApplication", "operatingSystem": "Tous",
           "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"}, "inLanguage": "fr", "author": me},
          {"@type": "FAQPage", "@id": f"{_url(path)}#faq", "inLanguage": "fr", "mainEntity": [
              {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}]
    page = layout(title, description, path, "\n".join(part for part in body if part), json_ld=ld,
                  breadcrumb=[("Accueil", ""), ("Simulateurs", SIMULATOR_HUB_PATH), (title, path)],
                  app_link="/simulators", script=_JS_BASE + script + _JS_BIND)
    return path, page


def _formula(text: str, legend: str) -> str:
    return f'<div class="card formula"><p><code>{_e(text)}</code></p><p class="muted">{_e(legend)}</p></div>'


def simulator_credit() -> tuple[str, str]:
    """Le simulateur de crédit immobilier : mensualité, coût des intérêts et de l'assurance."""
    principal, rate, years, ins = 200_000, 3.5, 20, 0.30
    payment = loan_payment(principal, rate, years)
    schedule = amortization(principal, rate, years, ins)
    interest, insurance = float(schedule["intérêts"].sum()), float(schedule["assurance"].sum())
    monthly_ins = principal * ins / 100 / 12
    total = principal + interest + insurance
    first = schedule.iloc[0]
    sample = f"{_eur(principal)} à {_rate(rate)} sur {years} ans"
    form = _sim_form(
        [("montant", "Montant emprunté (€)", "200000"), ("taux", "Taux annuel (%)", "3.5"),
         ("duree", "Durée (années)", "20"), ("assurance", "Taux d'assurance (% par an, facultatif)", "0.3")],
        [("mensualite", "Mensualité hors assurance", _eur(payment, 2), True),
         ("avecAssurance", "Mensualité avec assurance", _eur(payment + monthly_ins, 2), False),
         ("interets", "Coût total des intérêts", _eur(interest), False),
         ("assurance", "Coût de l'assurance", _eur(insurance), False),
         ("total", "Total remboursé", _eur(total), False)])
    explain = (
        "<p>Pour un prêt à taux fixe, la mensualité est la même du premier au dernier mois. Le taux mensuel est le "
        "taux annuel divisé par 12, comme le font les banques françaises. Le simulateur applique la formule de "
        "l'annuité constante :</p>"
        + _formula("M = C × i ÷ (1 − (1 + i)^−n)",
                   "C : capital emprunté. i : taux mensuel (taux annuel ÷ 12). n : nombre de mensualités (durée en "
                   "années × 12).")
        + "<p>Le coût total des intérêts est M × n − C. L'assurance est calculée sur le capital emprunté : taux "
          "d'assurance × capital ÷ 12 chaque mois. Si le taux est de 0 %, la mensualité est simplement C ÷ n.</p>")
    rows = [["Mensualité hors assurance", _e(_eur(payment, 2))],
            [f"Assurance par mois ({_rate(ins)} par an)", _e(_eur(monthly_ins, 2))],
            ["Mensualité avec assurance", _e(_eur(payment + monthly_ins, 2))],
            ["Coût total des intérêts", _e(_eur(interest))], ["Coût de l'assurance", _e(_eur(insurance))],
            ["Total remboursé", _e(_eur(total))]]
    grid = [[f"{y} ans", *[_e(_eur(loan_payment(principal, r, y), 2)) for r in (3, 3.5, 4)]] for y in (15, 20, 25)]
    example = (f"<p>Un prêt de {_e(sample)}, avec une assurance à {_e(_rate(ins))} par an : la mensualité hors "
               f"assurance est de {_e(_eur(payment, 2))}. Au cours de la première année, "
               f"{_e(_eur(first['capital']))} de capital et {_e(_eur(first['intérêts']))} d'intérêts sont "
               "remboursés : au début, les intérêts pèsent lourd dans la mensualité.</p>"
               + _facts(rows) + f"<h3>Mensualité hors assurance pour {_e(_eur(principal))}</h3>"
               + _table([("Durée", False), *[(_rate(r), True) for r in (3, 3.5, 4)]], grid))
    long_, short = loan_payment(principal, rate, 25), loan_payment(principal, rate, 15)
    extra = (long_ * 25 * 12 - principal) - (short * 15 * 12 - principal)
    faq = [("Comment calcule-t-on la mensualité d'un crédit immobilier ?",
            "Avec la formule M = C × i ÷ (1 − (1 + i)^−n), où C est le capital emprunté, i le taux mensuel (le taux "
            f"annuel divisé par 12) et n le nombre de mensualités. Pour {sample}, la mensualité hors assurance est "
            f"de {_eur(payment, 2)}."),
           ("Quel est l'effet de la durée sur le coût du crédit ?",
            f"Une durée plus longue réduit la mensualité mais augmente le coût des intérêts. Pour {_eur(principal)} "
            f"à {_rate(rate)}, la mensualité passe de {_eur(short, 2)} sur 15 ans à {_eur(long_, 2)} sur 25 ans, "
            f"mais les intérêts augmentent de {_eur(extra)}."),
           ("Comment est calculée l'assurance emprunteur ici ?",
            "Le simulateur applique le taux d'assurance au capital emprunté, ce qui donne une assurance constante "
            "chaque mois. Certains contrats la calculent sur le capital restant dû : elle diminue alors avec le temps "
            "et coûte moins cher au total. Le taux effectif global (TAEG) d'une offre de prêt inclut aussi les frais "
            "de dossier et de garantie, que ce simulateur ne compte pas.")]
    return _sim_page("credit-immobilier",
                     f"Calculez la mensualité de votre crédit immobilier, le coût total des intérêts et de "
                     f"l'assurance. Exemple : {sample}, mensualité de {_eur(payment, 2)}.",
                     "Calculez la mensualité de votre prêt immobilier, le coût total des intérêts et celui de "
                     "l'assurance emprunteur. Le calcul se fait dans la page, sans inscription.",
                     form, explain, example, faq, _JS_CREDIT)


def simulator_capacity() -> tuple[str, str]:
    """Le simulateur de capacité d'emprunt, avec la règle des 35 % (même logique que `borrowing_capacity`)."""
    income, charges, rate, years, ins = 3_000, 0, 3.5, 20, 0.30
    capacity = borrowing_capacity(income, rate, years, ins)
    budget = income * 35 / 100
    interest = capacity * (loan_payment(1.0, rate, years) * years * 12 - 1)
    insurance = capacity * ins / 100 / 12 * years * 12
    with_charges = borrowing_capacity(income - 300 / 0.35, rate, years, ins)  # 300 € de crédits en cours
    longer = borrowing_capacity(income, rate, 25, ins)
    form = _sim_form(
        [("revenus", "Revenus nets mensuels (€)", "3000"), ("charges", "Charges de crédit en cours (€ par mois)", "0"),
         ("taux", "Taux annuel (%)", "3.5"), ("duree", "Durée (années)", "20"),
         ("assurance", "Taux d'assurance (% par an, facultatif)", "0.3")],
        [("budget", "Mensualité maximale, assurance comprise", _eur(budget - charges, 2), False),
         ("capacite", "Capacité d'emprunt", _eur(capacity), True),
         ("interets", "Coût total des intérêts", _eur(interest), False),
         ("assurance", "Coût de l'assurance", _eur(insurance), False)])
    explain = (
        "<p>Le Haut Conseil de stabilité financière (HCSF) demande aux banques de limiter le taux d'effort des "
        "emprunteurs à 35 % de leurs revenus, assurance comprise. La mensualité maximale est donc :</p>"
        + _formula("mensualité maximale = revenus × 35 % − crédits en cours",
                   "Capacité d'emprunt = mensualité maximale ÷ (mensualité pour 1 € emprunté + assurance mensuelle "
                   "pour 1 €).")
        + "<p>La mensualité pour 1 € emprunté vient de la formule du crédit à taux fixe (taux mensuel = taux annuel "
          "÷ 12). Le simulateur retourne la somme qui, remboursée sur la durée choisie, atteint exactement cette "
          "mensualité maximale.</p>")
    rows = [["Revenus nets mensuels", _e(_eur(income))], ["Mensualité maximale (35 %)", _e(_eur(budget, 2))],
            ["Capacité d'emprunt", _e(_eur(capacity))], ["Coût total des intérêts", _e(_eur(interest))],
            ["Coût de l'assurance", _e(_eur(insurance))]]
    grid = [[_e(_eur(i)), _e(_eur(i * 0.35, 2)), *[_e(_eur(borrowing_capacity(i, rate, y, ins))) for y in (20, 25)]]
            for i in (2_000, 2_500, 3_000, 4_000, 5_000)]
    example = (f"<p>Avec {_e(_eur(income))} de revenus nets par mois, un prêt sur {years} ans à {_e(_rate(rate))} et "
               f"une assurance à {_e(_rate(ins))}, la mensualité maximale est de {_e(_eur(budget, 2))} et la capacité "
               f"d'emprunt de {_e(_eur(capacity))}.</p>" + _facts(rows)
               + f"<h3>Capacité d'emprunt à {_e(_rate(rate))}, assurance à {_e(_rate(ins))}</h3>"
               + _table([("Revenus nets", True), ("Mensualité max.", True), ("Sur 20 ans", True),
                         ("Sur 25 ans", True)], grid))
    faq = [("Qu'est-ce que la règle des 35 % ?",
            "Le Haut Conseil de stabilité financière (HCSF) fixe aux banques un taux d'effort maximal de 35 % : "
            "les mensualités de crédit, assurance comprise, ne doivent pas dépasser 35 % des revenus de "
            "l'emprunteur. La durée du prêt est limitée à 25 ans (27 ans pour un logement neuf avec différé). Les "
            "banques disposent d'une petite marge de dérogation."),
           ("Les crédits en cours comptent-ils dans le calcul ?",
            "Oui. Les mensualités des crédits en cours (consommation, automobile, immobilier) s'ajoutent à la "
            f"nouvelle mensualité dans le taux d'effort. Avec 300 € de crédits en cours pour {_eur(income)} de "
            f"revenus, la capacité d'emprunt tombe de {_eur(capacity)} à {_eur(with_charges)}."),
           ("Comment augmenter sa capacité d'emprunt ?",
            "En allongeant la durée (dans la limite de 25 ans), en obtenant un taux plus bas, en soldant les crédits "
            f"en cours ou en augmentant les revenus pris en compte. Passer de 20 à 25 ans porte ici la capacité de "
            f"{_eur(capacity)} à {_eur(longer)}. Un apport n'augmente pas la capacité d'emprunt, mais le budget "
            "total d'achat.")]
    return _sim_page("capacite-emprunt",
                     f"Calculez la somme que vous pouvez emprunter avec la règle des 35 % : avec {_eur(income)} de "
                     f"revenus nets par mois, la capacité d'emprunt est de {_eur(capacity)} sur {years} ans.",
                     "Combien pouvez-vous emprunter ? Indiquez vos revenus, vos crédits, le taux et la durée : le "
                     "simulateur applique la limite de 35 % d'endettement.",
                     form, explain, example, faq, _JS_CAPACITY)


def simulator_compound() -> tuple[str, str]:
    """Le simulateur d'intérêts composés (épargne avec versements mensuels), avec un graphique de l'exemple."""
    initial, monthly, rate, years = 1_000, 100, 5, 20
    plan = savings_plan(initial, monthly, rate, years)
    final = future_value(initial, monthly, rate, years)
    paid = initial + monthly * years * 12
    gain = final - paid
    share = gain / final * 100
    form = _sim_form(
        [("capital", "Capital initial (€)", "1000"), ("versement", "Versement mensuel (€)", "100"),
         ("rendement", "Rendement annuel (%)", "5"), ("duree", "Durée (années)", "20")],
        [("capitalFinal", "Capital final", _eur(final), True), ("verse", "Total versé", _eur(paid), False),
         ("interets", "Intérêts gagnés", _eur(gain), False), ("part", "Part des intérêts dans le capital final",
                                                              fr_pct(share, sign=False), False)])
    explain = (
        "<p>Avec des intérêts composés, les intérêts gagnés produisent eux-mêmes des intérêts. Le rendement annuel "
        "est converti en taux mensuel équivalent, de sorte que 12 mois donnent exactement le rendement annuel. Les "
        "versements sont faits en fin de mois :</p>"
        + _formula("VF = C × (1 + i)^n + V × ((1 + i)^n − 1) ÷ i",
                   "VF : capital final. C : capital initial. V : versement mensuel. i : taux mensuel équivalent, "
                   "(1 + rendement annuel)^(1/12) − 1. n : nombre de mois.")
        + "<p>Le résultat est brut : il ne tient compte ni des frais, ni de la fiscalité, ni des variations d'un "
          "rendement réel, qui n'est jamais garanti.</p>")
    rows = [["Capital initial", _e(_eur(initial))], ["Versement mensuel", _e(_eur(monthly))],
            ["Rendement annuel", _e(_rate(rate))], ["Durée", _e(f"{years} ans")],
            ["Capital final", _e(_eur(final))], ["Total versé", _e(_eur(paid))], ["Intérêts gagnés", _e(_eur(gain))]]
    durations, yields = (10, 20, 30), (3, 5, 7)
    grid = [[f"{y} ans", *[_e(_eur(future_value(initial, monthly, r, y))) for r in yields]] for y in durations]
    bars = [(int(row["année"]), float(row["versé"]), float(row["intérêts"])) for _, row in plan.iterrows()
            if row["année"] > 0]
    sample = f"{_eur(initial)} puis {_eur(monthly)} par mois à {_rate(rate)} pendant {years} ans"
    chart = ("<h3>Versé et intérêts, année par année</h3>"
             + _sim_chart(bars, f"Capital année par année pour {sample} : la part des intérêts grandit chaque année")
             + f'<p class="muted">Graphique de l\'exemple : après {years} ans, {_e(_eur(paid))} versés et '
               f"{_e(_eur(gain))} d'intérêts.</p>")
    example = (f"<p>{_e(sample[0].upper() + sample[1:])} : le capital final est de {_e(_eur(final))}, dont "
               f"{_e(_eur(paid))} versés et {_e(_eur(gain))} d'intérêts.</p>" + _facts(rows)
               + f"<h3>Capital final pour {_e(_eur(initial))} puis {_e(_eur(monthly))} par mois</h3>"
               + _table([("Durée", False), *[(f"à {_rate(r)}", True) for r in yields]], grid))
    first = plan.iloc[1]
    year_one, year_two = initial * (1 + rate / 100), initial * (1 + rate / 100) ** 2
    compounded = year_two - year_one - initial * rate / 100
    faq = [("Qu'est-ce que les intérêts composés ?",
            "Les intérêts composés sont des intérêts calculés sur le capital de départ et sur les intérêts déjà "
            f"gagnés. Avec {_eur(initial)} à {_rate(rate)}, on obtient {_eur(year_one, 2)} au bout d'un an, "
            f"puis {_eur(year_two, 2)} au bout de deux ans : {_eur(compounded, 2)} de cette somme sont des intérêts "
            "sur les intérêts de la première année."),
           ("Comment le capital final est-il calculé ?",
            "Le rendement annuel est converti en taux mensuel équivalent, i = (1 + rendement)^(1/12) − 1. Le capital "
            "final vaut C × (1 + i)^n + V × ((1 + i)^n − 1) ÷ i, avec n le nombre de mois et V le versement mensuel, "
            "versé en fin de mois. Les frais et la fiscalité ne sont pas déduits."),
           ("Pourquoi la durée compte-t-elle autant ?",
            f"Parce que les intérêts s'ajoutent les uns aux autres. Dans l'exemple, les intérêts de la première "
            f"année sont de {_eur(first['intérêts'], 2)}, alors qu'après {years} ans ils représentent "
            f"{fr_number(share, 0)}{NBSP}% du capital final ({_eur(gain)} sur {_eur(final)}).")]
    return _sim_page("interets-composes",
                     f"Calculez le capital final, le total versé et les intérêts gagnés d'une épargne. Exemple : "
                     f"{sample}, soit {_eur(final)}.",
                     "Un capital de départ, des versements chaque mois, un rendement annuel : le simulateur calcule "
                     "ce que devient votre épargne grâce aux intérêts composés.",
                     form, explain, example, faq, _JS_COMPOUND, chart=chart)


def simulator_inflation() -> tuple[str, str]:
    """Le simulateur d'inflation : ce que vaudra une somme, en euros d'aujourd'hui."""
    amount, inflation, years = 10_000, 2, 10
    power = float(purchasing_power(amount, inflation, years)["pouvoir d'achat"].iloc[-1])
    loss = amount - power
    needed = amount * (1 + inflation / 100) ** years
    form = _sim_form(
        [("montant", "Montant (€)", "10000"), ("inflation", "Inflation annuelle (%)", "2"),
         ("annees", "Durée (années)", "10")],
        [("pouvoir", "Pouvoir d'achat dans l'avenir (en euros d'aujourd'hui)", _eur(power), True),
         ("perte", "Perte de pouvoir d'achat", _eur(loss), False),
         ("part", "Part du pouvoir d'achat perdue", fr_pct(loss / amount * 100, sign=False), False),
         ("necessaire", "Somme nécessaire pour garder le même pouvoir d'achat", _eur(needed), False)])
    explain = (
        "<p>Quand les prix montent de l'inflation par an, la même somme achète un peu moins chaque année. Son "
        "pouvoir d'achat, exprimé en euros d'aujourd'hui, est :</p>"
        + _formula("pouvoir d'achat = montant ÷ (1 + inflation)^années",
                   "L'inflation est exprimée par an, en fraction (2 % = 0,02). Pour conserver le même pouvoir d'achat, "
                   "il faut montant × (1 + inflation)^années.")
        + "<p>Le simulateur suppose une inflation constante, ce qui n'arrive jamais exactement : c'est un ordre de "
          "grandeur.</p>")
    rows = [["Somme de départ", _e(_eur(amount))], ["Inflation annuelle", _e(_rate(inflation))],
            ["Durée", _e(f"{years} ans")], ["Pouvoir d'achat en euros d'aujourd'hui", _e(_eur(power))],
            ["Perte de pouvoir d'achat", _e(_eur(loss))], ["Somme nécessaire pour compenser", _e(_eur(needed))]]
    spans = (10, 20, 30)
    grid = [[_rate(i), *[_e(_eur(amount / (1 + i / 100) ** y)) for y in spans]] for i in (1, 2, 3, 5)]
    example = (f"<p>{_e(_eur(amount))} laissés de côté pendant {years} ans avec une inflation de "
               f"{_e(_rate(inflation))} par an ne valent plus que {_e(_eur(power))} en euros d'aujourd'hui : "
               f"{_e(_eur(loss))} de pouvoir d'achat disparaissent.</p>" + _facts(rows)
               + f"<h3>Ce que valent {_e(_eur(amount))} dans le futur, en euros d'aujourd'hui</h3>"
               + _table([("Inflation", False), *[(f"dans {y} ans", True) for y in spans]], grid))
    real = ((1 + 0.03) / (1 + inflation / 100) - 1) * 100
    faq = [("Comment calculer l'impact de l'inflation sur une somme ?",
            "On divise la somme par (1 + inflation)^années. Avec une inflation de "
            f"{_rate(inflation)} par an, {_eur(amount)} ne valent plus que {_eur(power)} en euros d'aujourd'hui "
            f"après {years} ans."),
           ("Pourquoi une épargne perd-elle de la valeur si son rendement est inférieur à l'inflation ?",
            "Parce que ses intérêts ne compensent pas la hausse des prix : son rendement réel est négatif. Le "
            "rendement réel vaut (1 + rendement) ÷ (1 + inflation) − 1, soit à peu près le rendement moins "
            f"l'inflation. Un placement à 3 % avec une inflation de {_rate(inflation)} gagne {fr_pct(real, sign=False)}"
            " en pouvoir d'achat par an ; à 1 %, il en perd."),
           ("Quelle somme faut-il pour garder le même pouvoir d'achat ?",
            f"Il faut multiplier la somme par (1 + inflation)^années. Avec {_rate(inflation)} d'inflation par an, "
            f"il faut {_eur(needed)} dans {years} ans pour acheter ce que {_eur(amount)} achètent aujourd'hui.")]
    return _sim_page("inflation",
                     f"Calculez ce que vaudra une somme dans le futur quand les prix augmentent. Exemple : "
                     f"{_eur(amount)} avec {_rate(inflation)} d'inflation pendant {years} ans valent {_eur(power)}.",
                     "L'inflation réduit ce que l'on peut acheter avec la même somme. Indiquez un montant, une "
                     "inflation annuelle et une durée : le simulateur calcule le pouvoir d'achat restant.",
                     form, explain, example, faq, _JS_INFLATION)


def simulator_rule72() -> tuple[str, str]:
    """Le simulateur de la règle de 72 : durée de doublement d'un placement."""
    rate = 6
    approx, exact = doubling_time(rate)
    form = _sim_form([("rendement", "Rendement annuel (%)", "6")],
                     [("approx", "Règle de 72 (72 ÷ rendement)", _years(approx), False),
                      ("exact", "Durée exacte", _years(exact), True),
                      ("ecart", "Écart de la règle de 72", _years(approx - exact), False)])
    explain = (
        "<p>Pour savoir en combien d'années un capital double, on divise 72 par le rendement annuel en pourcentage. "
        "C'est une approximation facile à faire de tête. La durée exacte vient de l'intérêt composé :</p>"
        + _formula("durée exacte = ln 2 ÷ ln(1 + rendement)",
                   "Règle de 72 : durée ≈ 72 ÷ rendement (en %). Le rendement est exprimé par an, en fraction "
                   "pour le calcul exact (6 % = 0,06).")
        + "<p>La règle de 72 est la plus précise pour des rendements de 6 % à 10 %. Elle sert aussi à l'inflation : "
          "à 3 % par an, les prix doublent en 24 ans environ.</p>")
    rows = []
    for r in range(1, 11):
        near, true = doubling_time(r)
        rows.append([_rate(r), *[_e(_years(x)) for x in (near, true, near - true)]])
    example = (f"<p>À {_e(_rate(rate))} par an, la règle de 72 donne {_e(_years(approx))} (72 ÷ 6) pour doubler un "
               f"capital ; le calcul exact donne {_e(_years(exact))}. L'écart est de {_e(_years(approx - exact))}.</p>"
               "<h3>Durée de doublement de 1 % à 10 %</h3>"
               + _table([("Rendement", False), ("72 ÷ rendement", True), ("Durée exacte", True), ("Écart", True)],
                        rows))
    low = doubling_time(1)
    mid = doubling_time(3)
    faq = [("Comment fonctionne la règle de 72 ?",
            f"On divise 72 par le rendement annuel en pourcentage. À {_rate(rate)}, 72 ÷ 6 donne 12 ans pour doubler "
            f"un capital ; le calcul exact donne {_years(exact)}."),
           ("La règle de 72 est-elle exacte ?",
            "Non, c'est une approximation. La durée exacte est ln 2 ÷ ln(1 + rendement). L'écart est faible entre "
            f"6 % et 10 %, plus grand pour les petits rendements : à 1 %, la règle donne {_years(low[0])} contre "
            f"{_years(low[1])} en réalité."),
           ("Peut-on utiliser la règle de 72 pour l'inflation ?",
            f"Oui : les prix doublent en 72 ÷ inflation années. Avec 3 % d'inflation par an, c'est environ "
            f"{fr_number(mid[0], 0)} ans, contre {_years(mid[1])} avec le calcul exact. Le pouvoir d'achat d'une "
            "somme est alors divisé par deux.")]
    return _sim_page("regle-de-72",
                     f"En combien d'années un placement double-t-il ? La règle de 72 et le calcul exact : à "
                     f"{_rate(rate)} par an, {_years(approx)} contre {_years(exact)}.",
                     "Divisez 72 par le rendement annuel pour estimer la durée de doublement d'un capital. Le "
                     "simulateur compare la règle de 72 et la durée exacte.",
                     form, explain, example, faq, _JS_RULE72)


def simulator_hub() -> tuple[str, str]:
    """La page qui réunit les simulateurs : (chemin, html). Pas de « index.html » : le serveur le redirigerait."""
    title = "Simulateurs financiers gratuits : crédit, épargne, inflation"
    description = ("Cinq simulateurs gratuits en français : crédit immobilier, capacité d'emprunt, intérêts "
                   "composés, inflation et règle de 72. Les calculs se font dans la page.")
    items = "".join(f'<li><a href="{_e(_href(simulator_path(name)))}">{_e(SIMULATOR_TITLES[name])}</a> — '
                    f"{_e(text[0].upper() + text[1:])}</li>" for name, text in SIMULATOR_SUMMARIES.items())
    body = [f"<h1>{_e(title)}</h1>",
            '<p class="lead">Des calculateurs simples, qui fonctionnent dans la page, sans inscription. '
            "Chacun explique sa formule et donne un exemple chiffré.</p>", f'<ul class="plain">{items}</ul>',
            f'<p class="muted">{_e(SIMULATOR_NOTE)}</p>']
    ld = [{"@type": "CollectionPage", "@id": _url(SIMULATOR_HUB_PATH), "url": _url(SIMULATOR_HUB_PATH), "name": title,
           "description": description, "inLanguage": "fr",
           "mainEntity": {"@type": "ItemList", "itemListElement": [
               {"@type": "ListItem", "position": i, "name": SIMULATOR_TITLES[name], "url": _url(simulator_path(name))}
               for i, name in enumerate(SIMULATOR_TITLES, 1)]}}]
    page = layout(title, description, SIMULATOR_HUB_PATH, "\n".join(body), json_ld=ld,
                  breadcrumb=[("Accueil", ""), ("Simulateurs", SIMULATOR_HUB_PATH)], app_link="/simulators")
    return SIMULATOR_HUB_PATH, page


def simulator_pages() -> list[tuple[str, str]]:
    """Les cinq simulateurs puis la page qui les réunit : [(chemin, html)]."""
    return [simulator_credit(), simulator_capacity(), simulator_compound(), simulator_inflation(), simulator_rule72(),
            simulator_hub()]


# --- Plan du site ------------------------------------------------------------------------------------------------
def sitemap(entries: list[tuple[str, str | None]]) -> str:
    """Le plan du site (XML) : [(chemin relatif ou « », date de dernière modification ISO ou None)]."""
    urls = []
    for path, lastmod in entries:
        mod = f"<lastmod>{_e(lastmod)}</lastmod>" if lastmod else ""
        urls.append(f"<url><loc>{_e(_url(path))}</loc>{mod}</url>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            + "".join(urls) + "</urlset>\n")
