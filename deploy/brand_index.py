"""La page de départ de Streamlit aux couleurs de FinVeille (guide 25), réécrite une fois à la construction de l'image
Docker (Dockerfile).

Streamlit envoie d'abord une page HTML à lui, que l'appli ne complète qu'une fois démarrée : pendant quelques
secondes, l'onglet affichait « Streamlit » et son logo. Et un lien partagé (LinkedIn, WhatsApp, Messenger…) montrait
« Streamlit », sans description ni image : ces sites lisent cette page sans lancer l'appli. Ce script y met le titre,
la langue, la description, l'aperçu des liens (Open Graph : static/og.png) et l'icône de l'onglet (static/favicon.png,
toutes deux produites par docs/branding/render.py).

    python deploy/brand_index.py          # depuis finveille/ ; sans effet si la page est déjà réécrite
"""

from __future__ import annotations

import os
import re
import shutil
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # le dossier finveille/
SITE = os.environ.get("SITE_URL", "https://finveille.com").rstrip("/")
TITLE = "FinVeille"
SHARE_TITLE = "FinVeille · Toute la finance qui compte, en un seul site"
DESCRIPTION = ("L'actualité de plus de 40 sources internationales, les marchés mondiaux, l'économie, la crypto et un "
               "assistant IA qui cite ses sources. Gratuit, sans publicité. Créé par Yassine Zouhair.")
MARK = 'property="og:title"'  # présent : la page est déjà réécrite
AUTHOR = "Yassine Zouhair"
CONTACT = "contact.finveille@gmail.com"
# Les profils de l'auteur (LinkedIn, GitHub…), séparés par des virgules : relient le site à lui dans les moteurs
AUTHOR_LINKS = [u.strip() for u in os.environ.get("AUTHOR_LINKS", "").split(",") if u.strip().startswith("https://")]
# Les pages publiques (étape 51) : (adresse, nom, ce qu'on y trouve) ; elles forment le plan du site et le texte lu par
# les moteurs de recherche avant que l'application ne démarre
GOOGLE_VERIFICATION = "googlef8609b20654f5055.html"  # Google Search Console

PAGES = [
    ("", "Le fil", "l'actualité financière de plus de 40 sources, triée et dédoublonnée, avec les entreprises du jour"),
    ("brief", "Le brief du jour", "l'essentiel de la journée, rédigé à partir du fil"),
    ("markets", "Marchés", "indices, places de New York, Toronto, Paris, devises, matières premières"),
    ("terminal", "Terminal", "le poste de marché : indices, Afrique, crypto, devises et le cosmos des marchés en 3D"),
    ("markets?view=afrique", "Bourses africaines",
     "Johannesburg, Le Caire, Lagos, la BRVM (Abidjan, Dakar), Nairobi et Casablanca"),
    ("economy", "Économie", "inflation, taux directeurs, chômage et croissance (BCE, Réserve fédérale)"),
    ("crypto", "Crypto", "les 20 premières cryptomonnaies en euros"),
    ("compare", "Comparer", "jusqu'à quatre entreprises côte à côte"),
    ("assistant", "Assistant IA", "des questions en français, des réponses qui citent leurs sources"),
    ("stats", "Le fil en chiffres", "ce que raconte l'actualité des dernières 24 heures"),
    ("simulators", "Simulateurs", "épargne, investissement programmé, crédit immobilier, inflation"),
    ("glossary", "Glossaire", "les termes de la finance et de l'économie, expliqués"),
    ("quiz", "Quiz", "tester son vocabulaire de la finance"),
    ("about", "À propos", f"le projet et son auteur, {AUTHOR}"),
    ("mentions-legales", "Mentions légales", ""), ("confidentialite", "Confidentialité", ""),
    ("cookies", "Cookies", ""), ("conditions", "Conditions d'utilisation", ""),
]


def head_tags(site: str = SITE) -> str:
    """Les balises ajoutées dans <head>, après le titre."""
    tags = [
        ("name", "description", DESCRIPTION),
        ("property", "og:type", "website"),
        ("property", "og:site_name", TITLE),
        ("property", "og:locale", "fr_FR"),
        ("property", "og:title", SHARE_TITLE),
        ("property", "og:description", DESCRIPTION),
        ("property", "og:image", f"{site}/app/static/og.png"),
        ("property", "og:image:width", "1280"),
        ("property", "og:image:height", "640"),
        ("property", "og:image:alt", "FinVeille : la veille financière mondiale, triée et expliquée"),
        ("name", "twitter:card", "summary_large_image"),
    ]
    tags += [("name", "author", AUTHOR), ("name", "robots", "index, follow"), ("property", "og:url", f"{site}/")]
    lines = [f'<meta {kind}="{key}" content="{escape(value)}" />' for kind, key, value in tags]
    lines.append('<link rel="apple-touch-icon" href="./app/static/favicon.png" />')
    lines.append(f'<link rel="canonical" href="{escape(site)}/" />')
    lines.append(f'<script type="application/ld+json">{structured_data(site)}</script>')
    return "\n    ".join(lines)


def structured_data(site: str = SITE) -> str:
    """La fiche d'identité lue par les moteurs (schema.org) : le site, son auteur et comment le joindre (étape 51)."""
    import json

    person = {"@type": "Person", "name": AUTHOR, "url": f"{site}/about", "email": f"mailto:{CONTACT}",
              "jobTitle": "Créateur de FinVeille"}
    if AUTHOR_LINKS:
        person["sameAs"] = AUTHOR_LINKS
    data = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "@id": f"{site}/#site", "name": TITLE, "url": f"{site}/", "inLanguage": "fr",
         "description": DESCRIPTION, **{role: {"@id": f"{site}/#auteur"} for role in ("author", "creator", "publisher", "copyrightHolder")},
         "copyrightYear": 2026},
        # FinVeille comme projet : fondé par son auteur
        {"@type": "Organization", "@id": f"{site}/#finveille", "name": TITLE, "url": f"{site}/",
         "logo": f"{site}/app/static/favicon.png", "email": CONTACT, "founder": {"@id": f"{site}/#auteur"}},
        {**person, "@id": f"{site}/#auteur", "description": f"Créateur et fondateur de FinVeille ({site})."},
    ]}
    # « </ » fermerait la balise script : on l'écrit autrement
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/")


def crawler_text(site: str = SITE) -> str:
    """Le contenu de la page tant que l'application n'a pas démarré : ce que voit un moteur de recherche ou un aperçu
    de lien, qui ne lancent pas l'application. Il s'efface dès que les premiers éléments de l'application s'affichent."""
    items = "".join(f'<li><a href="{escape(site)}/{escape(path)}">{escape(name)}</a>{f" : {escape(what)}" if what else ""}</li>'
                    for path, name, what in PAGES if what)
    legal = " · ".join(f'<a href="{escape(site)}/{escape(path)}">{escape(name)}</a>' for path, name, what in PAGES if not what)
    return (
        '<style>#fv-seo{max-width:760px;margin:0 auto;padding:48px 20px;font:16px/1.6 system-ui,sans-serif;color:#1d1d1f}'
        '#fv-seo h1{font-size:34px;margin:0 0 8px}#fv-seo a{color:#1f4ed8}'
        'body:has([data-testid="stMainBlockContainer"] [data-testid="stElementContainer"]) #fv-seo{display:none}'
        '@media (prefers-color-scheme:dark){#fv-seo{color:#f5f5f7}#fv-seo a{color:#6f95ff}}</style>'
        '<main id="fv-seo"><h1>FinVeille</h1>'
        f'<p>{escape(DESCRIPTION)}</p>'
        '<p>La veille économique, financière et des marchés mondiaux, en français : actualité, marchés, bourses '
        'africaines, économie, cryptomonnaies, simulateurs et un assistant qui cite ses sources.</p>'
        f'<h2>Les rubriques</h2><ul>{items}</ul>'
        f'<p>Pages à lire sans application : '
        f'<a href="{escape(site)}/bourse/afrique.html">Bourses africaines aujourd\'hui</a>'
        f' · <a href="{escape(site)}/resume/aujourdhui.html">Résumé économique du jour</a>'
        f' · <a href="{escape(site)}/glossaire/index-des-termes.html">Glossaire de la finance</a>'
        f' · <a href="{escape(site)}/simulateur/tous-les-simulateurs.html">Simulateurs financiers</a>.</p>'
        f'<h2>Qui fait FinVeille ?</h2><p>FinVeille est un projet étudiant créé par <a href="{escape(site)}/about">'
        f'{escape(AUTHOR)}</a>. Contact : <a href="mailto:{CONTACT}">{CONTACT}</a>.</p>'
        f'<p>{legal}</p></main>'
    )


def sitemap(site: str = SITE) -> str:
    """Le plan du site pour les moteurs de recherche (sitemap.xml)."""
    urls = "".join(f"<url><loc>{escape(site)}/{escape(path)}</loc></url>" for path, _, _ in PAGES)
    return f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n'


def robots(site: str = SITE) -> str:
    """robots.txt : tout le site est ouvert aux moteurs, sauf les pages personnelles et techniques."""
    return ("User-agent: *\nAllow: /\nDisallow: /setup\nDisallow: /account\nDisallow: /settings\n"
            f"Disallow: /_stcore/\n\nSitemap: {site}/sitemap.xml\n")


def brand(page: str, site: str = SITE) -> str:
    """La page de départ réécrite : langue, titre, description, aperçu des liens. Une page déjà réécrite est rendue
    telle quelle ; une page sans <title> (Streamlit a changé) fait échouer la construction plutôt que de passer."""
    if MARK in page:
        return page
    page = page.replace('<html lang="en">', '<html lang="fr">', 1)
    page, found = re.subn(r"<title>.*?</title>", f"<title>{TITLE}</title>\n    {head_tags(site)}", page, count=1,
                          flags=re.S)
    if not found:
        raise SystemExit("deploy/brand_index.py : pas de <title> dans la page de départ de Streamlit")
    # étape 51 : un vrai contenu en français pour les moteurs, avant l'application (et à la place du message de
    # Streamlit pour les navigateurs sans JavaScript)
    page = re.sub(r"<noscript>.*?</noscript>", "<noscript><p>FinVeille a besoin de JavaScript pour afficher ses pages "
                  "interactives.</p></noscript>", page, count=1, flags=re.S)
    page = re.sub(r"(<body[^>]*>)", lambda m: m.group(1) + crawler_text(site), page, count=1)
    return page


def give_to_runtime_user(paths: list[Path], user: str = "finveille") -> None:
    """Donne ces dossiers (et leur contenu) et fichiers à l'utilisateur qui fait tourner le site : le site réécrit les
    pages publiques pendant qu'il tourne, alors que cette construction s'exécute en « root ». Sans effet si
    l'utilisateur n'existe pas (ordinateur de développement)."""
    try:
        import pwd

        account = pwd.getpwnam(user)
    except (ImportError, KeyError):
        return
    for path in paths:
        for item in [path, *(path.rglob("*") if path.is_dir() else [])]:
            os.chown(item, account.pw_uid, account.pw_gid)


def main() -> None:
    import streamlit

    static = Path(streamlit.__file__).resolve().parent / "static"
    index = static / "index.html"
    index.write_text(brand(index.read_text(encoding="utf-8")), encoding="utf-8")
    shutil.copyfile(ROOT / "static" / "favicon.png", static / "favicon.png")  # l'icône avant le démarrage de l'appli
    # robots.txt et sitemap.xml à la racine du site : Streamlit sert son dossier static/ à l'adresse /
    (static / "robots.txt").write_text(robots(), encoding="utf-8")
    (static / "sitemap.xml").write_text(sitemap(), encoding="utf-8")
    # Google Search Console : fichier de validation de propriété (ne pas supprimer, sinon la propriété est perdue)
    (static / GOOGLE_VERIFICATION).write_text(f"google-site-verification: {GOOGLE_VERIFICATION}", encoding="utf-8")
    # étape 52 : les pages HTML statiques (bourses africaines, glossaire, simulateurs, résumés du jour) que Streamlit
    # sert à la racine du site ; le glossaire et les simulateurs sont écrits dès la construction, le reste pendant
    # que le site tourne (public_pages.py)
    sys.path.insert(0, str(ROOT))  # lancé par « python deploy/brand_index.py » : le dossier finveille/ n'y est pas
    import public_pages

    public_pages.OUT_DIR = static
    folders = [static / name for name in public_pages.GENERATED]
    for folder in folders:
        folder.mkdir(exist_ok=True)
    public_pages.publish_glossary()
    public_pages.publish_simulators()
    public_pages.write_sitemap()
    give_to_runtime_user([*folders, static / "sitemap.xml"])
    print(f"Page de départ réécrite : {index}")


if __name__ == "__main__":
    main()
