"""Les pages HTML statiques pour les moteurs de recherche (core/pages.py) et leur publication (public_pages.py)."""

import html as htmllib
import json
import re
import shutil
import subprocess
from datetime import date, datetime, timezone

import pandas as pd
import pytest

import public_pages
from core import pages
from core.glossary import GLOSSARY, SECTIONS
from core import simulators as sim
from core.market import Quote
from deploy import brand_index

DAY = date(2026, 12, 7)


def quote(symbol, name, group, last, previous, points=5, unit="%"):
    """Un faux cours avec `points` clôtures d'historique."""
    dates = pd.date_range(end="2026-12-07", periods=points, freq="B")
    history = pd.Series([previous + (last - previous) * i / max(points - 1, 1) for i in range(points)], index=dates)
    return Quote(symbol, name, group, unit, last, previous, history)


def data():
    indices = [quote("^J203.JO", "JSE All Share", "Afrique du Sud", 85000.0, 84000.0),
               quote("BRVM:BRVM-C", "BRVM Composite", "Côte d'Ivoire", 290.5, 291.0),
               quote("CSE:MASI", "MASI", "Maroc", 16683.9, 16606.2, points=2)]
    stocks = [quote("NPN.JO", "Naspers", "Afrique du Sud", 3200.5, 3100.0),
              quote("FSR.JO", "FirstRand", "Afrique du Sud", 80.0, 82.0),
              quote("BRVM:SNTS", "Sonatel", "Sénégal", 25500.0, 25000.0, points=1),
              quote("BRVM:ORAC", "Orange Côte d'Ivoire", "Côte d'Ivoire", 9000.0, 9000.0),
              quote("BRVM:ONTBF", "Onatel", "Burkina Faso", 3500.0, 3600.0),
              quote("NGX:DANGCEM", "Dangote Cement", "Nigeria", 450.0, 440.0),
              quote("CSE:ATW", "Attijariwafa Bank", "Maroc", 675.0, 671.0, points=2),
              quote("CSE:IAM", "Itissalat Al-Maghrib", "Maroc", 88.7, 89.3, points=2)]
    return indices, stocks


def ld(html):
    """Le JSON-LD d'une page : le @graph, avec « <\\/ » remis en « </ »."""
    raw = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S).group(1)
    return json.loads(raw.replace("<\\/", "</"))["@graph"]


def head(html, tag="title"):
    """Le contenu d'une balise <title>, apostrophes et guillemets décodés."""
    return htmllib.unescape(re.search(rf"<{tag}>(.*?)</{tag}>", html, re.S).group(1))


def meta(html, name):
    return htmllib.unescape(re.search(rf'<meta (?:name|property)="{name}" content="([^"]*)"', html).group(1))


def main(html):
    """Le contenu de la page (<main>), sans l'en-tête ni le JSON-LD."""
    return html.split("<main>", 1)[1].split("</main>", 1)[0]


def kinds(html):
    return {node["@type"]: node for node in ld(html)}


# --- formats ---------------------------------------------------------------------------------------------------

def test_slug():
    assert pages.slug("Taux directeur") == "taux-directeur"
    assert pages.slug("  Côte d'Ivoire !! ") == "cote-d-ivoire"
    assert pages.slug("P/E (ratio)") == "p-e-ratio"
    assert pages.slug("???") == ""


def test_formats_francais():
    assert pages.fr_number(1234.5) == "1 234,50"
    assert pages.fr_number(80) == "80,00"
    assert pages.fr_number(25500.4) == "25 500"  # au-delà de 10 000 : sans décimale
    assert pages.fr_number(-3.456) == "-3,46"
    assert pages.fr_pct(1.25) == "+1,25 %"
    assert pages.fr_pct(-0.4) == "-0,40 %"
    assert pages.fr_pct(0.001) == "0,00 %"
    assert pages.fr_pct(2, sign=False) == "2,00 %"
    assert pages.fr_date(DAY) == "7 décembre 2026"
    assert pages.fr_date(DAY, weekday=True) == "lundi 7 décembre 2026"
    assert pages.fr_date(date(2026, 3, 1)) == "1er mars 2026"


# --- glossaire -------------------------------------------------------------------------------------------------

def test_page_de_glossaire():
    path, html = pages.glossary_page("Taux directeur", "Macroéconomie", "Le taux auquel la banque centrale prête.",
                                     ["Inflation", "Chômage"])
    assert path == "glossaire/taux-directeur.html"
    assert "<title>Taux directeur : définition · FinVeille</title>" in html and '<html lang="fr">' in html
    assert 'href="https://finveille.com/glossaire/taux-directeur.html"' in html  # canonical
    assert 'href="/glossaire/inflation.html"' in html and "Termes voisins" in html
    assert 'class="open" href="/glossary"' in html and "Ouvrir dans FinVeille" in html
    graph = kinds(html)
    assert graph["DefinedTerm"]["name"] == "Taux directeur"
    assert graph["DefinedTerm"]["inDefinedTermSet"] == "https://finveille.com/glossaire/index-des-termes.html"
    assert graph["Person"] == {"@type": "Person", "@id": "https://finveille.com/#auteur", "name": "Yassine Zouhair",
                               "url": "https://finveille.com/about"}
    assert [i["name"] for i in graph["BreadcrumbList"]["itemListElement"]] == ["Accueil", "Glossaire", "Taux directeur"]


def test_la_description_est_coupee_au_mot():
    long = "mot " * 80
    _, html = pages.glossary_page("Long", "Marchés", long, [])
    description = meta(html, "description")
    assert len(description) <= 155 and description.endswith("mot…")


def test_tout_texte_est_echappe():
    _, html = pages.glossary_page("A <b>gras</b> & co", "Marchés", "Définition avec <script>alert(1)</script>", [])
    assert "<b>gras</b>" not in main(html) and "<script>alert" not in main(html)
    assert "A &lt;b&gt;gras&lt;/b&gt; &amp; co" in main(html)
    # le JSON-LD ne peut pas fermer sa balise script
    raw = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S).group(1)
    assert "</" not in raw and "<\\/b>" in raw
    assert any(node.get("name") == "A <b>gras</b> & co" for node in ld(html))


def test_index_du_glossaire():
    path, html = pages.glossary_index(GLOSSARY, SECTIONS)
    assert path == "glossaire/index-des-termes.html"
    assert kinds(html)["DefinedTermSet"]["hasDefinedTerm"][0]["@type"] == "DefinedTerm"
    for term, (section, _) in GLOSSARY.items():
        assert f'href="/glossaire/{pages.slug(term)}.html"' in html
    assert all(f"<h2>{section}</h2>" in html for section in SECTIONS)


def test_les_termes_du_glossaire_ont_chacun_leur_page():
    paths = [pages.glossary_path(term) for term in GLOSSARY]
    assert len(set(paths)) == len(paths) and all(path != "glossaire/terme.html" for path in paths)


# --- bourses africaines ----------------------------------------------------------------------------------------

def test_page_valeur_casablanca():
    indices, stocks = data()
    atw, iam = stocks[6], stocks[7]
    path, html = pages.stock_page(atw, [iam, atw], DAY)
    assert path == "bourse/casablanca-attijariwafa-bank.html"
    assert head(html) == "Attijariwafa Bank : cours de l'action aujourd'hui · FinVeille"
    assert "MAD" in html and "+0,60 %" in html and "675" in html
    assert 'href="/fiche?s=CSE:ATW"' in html
    assert "sur la bourse de Casablanca." in html
    assert meta(html, "description").startswith("Cours de Attijariwafa Bank (Bourse de Casablanca, Maroc) le 7 décembre 2026")
    assert "Autres valeurs de Maroc" in html and 'href="/bourse/casablanca-itissalat-al-maghrib.html"' in html
    about = kinds(html)["WebPage"]
    assert about["about"] == {"@type": "Corporation", "name": "Attijariwafa Bank", "tickerSymbol": "CSE:ATW"}
    assert pages.currency_of(atw) == ("MAD", "dirham marocain")
    assert pages.is_index(indices[2]) and not pages.is_index(atw)
    path, html = pages.stock_page(indices[2], [atw, iam], DAY, index=True)
    assert path == "bourse/casablanca-masi.html" and "L'indice MASI" in htmllib.unescape(html)


def test_page_valeur_brvm():
    indices, stocks = data()
    sonatel = stocks[2]
    path, html = pages.stock_page(sonatel, [stocks[3], stocks[4], sonatel], DAY)
    assert path == "bourse/brvm-sonatel.html"
    assert head(html) == "Sonatel : cours de l'action aujourd'hui · FinVeille"
    assert "FCFA" in html and "+2,00 %" in html
    assert 'href="/fiche?s=BRVM:SNTS"' in html
    assert "Le titre Sonatel a progressé de 2,00 % à 25 500 FCFA lors de la séance du 7 décembre 2026" in html
    assert "sur la BRVM." in html
    description = meta(html, "description")
    assert description.startswith("Cours de Sonatel (BRVM, Sénégal) le 7 décembre 2026 : 25 500 FCFA")
    assert "Autres valeurs de Sénégal" in html and 'href="/bourse/brvm-orange-cote-d-ivoire.html"' in html
    about = kinds(html)["WebPage"]
    assert about["about"] == {"@type": "Corporation", "name": "Sonatel", "tickerSymbol": "BRVM:SNTS"}
    assert about["dateModified"] == "2026-12-07"


def test_le_graphique_demande_trois_points():
    _, stocks = data()
    _, seul = pages.stock_page(stocks[2], [], DAY)  # un seul point d'historique
    assert "<svg" not in seul and "l'historique se construit jour après jour" in seul
    _, trace = pages.stock_page(stocks[0], [], DAY)  # cinq points
    points = re.search(r'<polyline class="line" points="([^"]+)"', trace).group(1).split()
    assert len(points) == 5 and "<svg" in trace
    _, base = pages.stock_page(stocks[2], [], DAY, closes=[("2026-12-03", 24000.0), ("2026-12-04", 24500.0),
                                                           ("2026-12-07", 25500.0)])  # les clôtures de la base
    assert len(re.search(r'<polyline class="line" points="([^"]+)"', base).group(1).split()) == 3


def test_page_indice_et_devises():
    indices, stocks = data()
    path, html = pages.stock_page(indices[0], stocks[:2], DAY, index=True)
    assert path == "bourse/johannesburg-jse-all-share.html"
    assert head(html) == "JSE All Share : cours aujourd'hui · FinVeille" and "de l'action" not in html
    assert kinds(html)["WebPage"]["about"]["@type"] == "Thing" and "L'indice JSE All Share" in htmllib.unescape(html)
    assert 'href="/fiche?s=%5EJ203.JO"' in html or 'href="/fiche?s=%5EJ203.JO' in html
    assert pages.currency_of(stocks[0])[0] == "ZAR" and pages.currency_of(stocks[5])[0] == "NGN"
    assert pages.currency_of(quote("NSE:SCOM", "Safaricom", "Kenya", 1, 1))[0] == "KES"
    assert pages.currency_of(quote("COMI.CA", "CIB", "Égypte", 1, 1))[0] == "EGP"
    assert pages.currency_of(quote("XX", "X", "Ailleurs", 1, 1)) is None
    assert pages.stock_path(quote("XX", "Valeur X", "Ailleurs", 1, 1)) == "bourse/afrique-valeur-x.html"


def test_page_de_place():
    indices, stocks = data()
    path, html = pages.exchange_page("brvm", indices, stocks, DAY)
    assert path == "bourse/brvm.html"
    assert head(html) == "BRVM, bourse régionale de l'Afrique de l'Ouest aujourd'hui : cours et indices · FinVeille"
    body = main(html).split("<h2>Indices</h2>")[1]
    assert body.index("BRVM Composite") < body.index("Sonatel") < body.index("Orange Côte d") < body.index("Onatel")
    assert "Naspers" not in html  # une autre place
    assert "3 valeurs suivies : 1 en hausse, 1 en baisse, 1 stable." in html
    assert "Plus forte hausse : Sonatel (+2,00 %)" in html and "Plus forte baisse : Onatel" in html
    assert 'href="/markets?view=afrique"' in html
    with pytest.raises(KeyError):
        pages.exchange_page("paris", indices, stocks, DAY)


def test_page_de_place_casablanca():
    indices, stocks = data()
    path, html = pages.exchange_page("casablanca", indices, stocks, DAY)
    assert path == "bourse/casablanca.html"
    assert head(html) == "Bourse de Casablanca aujourd'hui : cours et indices · FinVeille"
    body = main(html).split("<h2>Indices</h2>")[1]
    assert body.index("MASI") < body.index("Attijariwafa Bank") < body.index("Itissalat Al-Maghrib")
    assert "Sonatel" not in html and "Naspers" not in html  # d'autres places
    assert "2 valeurs suivies : 1 en hausse, 1 en baisse" in html
    assert "Casablanca, Maroc" in html
    assert pages.exchange_of("CSE:ATW")[0] == "casablanca" and pages.exchange_of("NSE:ASI")[0] == "nairobi"


def test_hub_africain():
    indices, stocks = data()
    path, html = pages.africa_hub(indices, stocks, DAY)
    assert path == "bourse/afrique.html"
    assert "Bourses africaines aujourd'hui : Johannesburg, Le Caire, Lagos, BRVM, Nairobi, Casablanca" in html
    for place in ("johannesburg", "lagos", "brvm", "casablanca"):
        assert f'href="/bourse/{place}.html"' in html
    assert 'href="/bourse/nairobi.html"' not in html  # pas de données : pas de page
    assert "Plus fortes hausses" in html and "Plus fortes baisses" in html
    assert 'href="/bourse/johannesburg-naspers.html"' in html and 'href="/bourse/lagos-dangote-cement.html"' in html


# --- résumé du jour --------------------------------------------------------------------------------------------

def daily():
    _, stocks = data()
    headlines = [("Marchés", "Le CAC 40 grimpe", "Les Échos", "https://example.com/a?x=1&y=2"),
                 ("Macro", "Titre piégé", "Source", "javascript:alert(1)"),
                 ("Crypto", "Bitcoin <stable>", "CoinDesk", "https://example.com/c")]
    return pages.daily_page(DAY, "Séance de hausse à Wall Street : le S&P 500 gagne 0,95 %.", headlines, stocks[:2],
                            ("Inflation", "La hausse générale des prix."),
                            [date(2026, 12, d) for d in range(1, 7)] + [DAY])


def test_resume_du_jour():
    path, html = daily()
    assert path == "resume/2026-12-07.html"
    assert "<title>Résumé économique et financier du 7 décembre 2026 · FinVeille</title>" in html
    assert 'rel="nofollow noopener"' in html and 'href="https://example.com/a?x=1&amp;y=2"' in html
    assert "javascript:" not in html and "Titre piégé" in html  # le titre reste, sans lien
    assert "Bitcoin &lt;stable&gt;" in html
    assert 'href="/glossaire/inflation.html"' in html and 'href="/bourse/johannesburg-naspers.html"' in html
    assert 'href="/resume/2026-12-06.html"' in html and "Toutes les archives" in html
    assert 'href="/resume/2026-12-07.html"' not in html.split("Jours précédents")[1]  # le jour même n'est pas listé
    news = kinds(html)["NewsArticle"]
    assert news["datePublished"] == news["dateModified"] == "2026-12-07" and news["inLanguage"] == "fr"
    assert news["author"] == news["publisher"] == {"@id": "https://finveille.com/#auteur"}
    description = meta(html, "description")
    assert description.startswith("Séance de hausse à Wall Street") and len(description) <= 155


def test_au_plus_quatorze_jours_precedents():
    _, html = pages.daily_page(DAY, "", [], [], ("Inflation", "x"), [date(2026, 11, d) for d in range(1, 31)])
    assert html.count('href="/resume/2026-11-') == 14 and "À la une" not in html


def test_resume_aujourdhui_pointe_vers_la_page_datee():
    _, html = daily()
    latest = pages.daily_latest(html)
    assert '<link rel="canonical" href="https://finveille.com/resume/2026-12-07.html">' in latest
    assert 'property="og:url" content="https://finveille.com/resume/2026-12-07.html"' in latest
    odd = html.replace("2026-12-07.html\">", "2026-12-07.html\">", 1).replace(
        '<link rel="canonical" href="https://finveille.com/resume/2026-12-07.html">',
        '<link rel="canonical" href="https://finveille.com/resume/aujourdhui.html">')
    assert 'rel="canonical" href="https://finveille.com/resume/aujourdhui.html"' in pages.daily_latest(odd)  # inchangé
    path, archives = pages.archive_page([date(2026, 12, 5), DAY])
    assert path == "resume/archives.html" and archives.index("2026-12-07") < archives.index("2026-12-05")


def test_plan_du_site():
    xml = pages.sitemap([("", None), ("bourse/a&b.html", "2026-12-07")])
    assert "<loc>https://finveille.com/</loc></url>" in xml
    assert "<loc>https://finveille.com/bourse/a&amp;b.html</loc><lastmod>2026-12-07</lastmod>" in xml
    assert xml.startswith('<?xml version="1.0" encoding="UTF-8"?>') and "<lastmod></lastmod>" not in xml


# --- public_pages.py -------------------------------------------------------------------------------------------

@pytest.fixture
def out(tmp_path, monkeypatch):
    monkeypatch.setattr(public_pages, "OUT_DIR", tmp_path / "static")
    return tmp_path / "static"


def test_les_pages_de_l_app_viennent_de_brand_index():
    assert public_pages.APP_PAGES is brand_index.PAGES


def test_write_refuse_les_chemins_dangereux(out):
    for bad in ("../x", "bourse/../../x.html", "/etc/passwd", ""):
        with pytest.raises(ValueError):
            public_pages.write(bad, "x")
    assert public_pages.write("bourse/a.html", "bonjour").read_text(encoding="utf-8") == "bonjour"
    assert not [f for f in out.rglob("*") if f.name.startswith(".tmp-")]  # pas de fichier temporaire oublié


def test_write_sans_dossier_ne_fait_rien(monkeypatch):
    monkeypatch.setattr(public_pages, "OUT_DIR", None)
    assert public_pages.write("bourse/a.html", "x") is None


def test_publish_glossary_ecrit_tous_les_termes(out):
    written = public_pages.publish_glossary()
    assert len(written) == len(GLOSSARY) + 1 and "glossaire/index-des-termes.html" in written
    for term in GLOSSARY:
        assert (out / "glossaire" / f"{pages.slug(term)}.html").is_file()


def test_publish_africa(out, db):
    indices, stocks = data()
    db.save_closes([("BRVM:SNTS", "2026-12-03", 24000.0), ("BRVM:SNTS", "2026-12-04", 24500.0),
                    ("BRVM:SNTS", "2026-12-07", 25500.0)])
    written = public_pages.publish_africa(indices, stocks, DAY)
    assert {"bourse/afrique.html", "bourse/brvm.html", "bourse/johannesburg.html", "bourse/lagos.html",
            "bourse/brvm-sonatel.html", "bourse/johannesburg-jse-all-share.html"} <= set(written)
    assert not (out / "bourse" / "nairobi.html").exists()
    assert "<polyline" in (out / "bourse" / "brvm-sonatel.html").read_text(encoding="utf-8")  # clôtures de la base
    assert public_pages.publish_africa([], [], DAY) == []


def test_resume_enregistre_puis_restaure(out, db):
    _, stocks = data()
    word = ("Inflation", "La hausse générale des prix.")
    old = out / "resume" / "2026-12-05.html"
    old.parent.mkdir(parents=True)
    old.write_text("<html>vieux</html>", encoding="utf-8")  # un jour déjà sur le disque
    written = public_pages.publish_daily(DAY, "Phrase.", [("Marchés", "Titre", "Source", "https://example.com")],
                                         stocks[:1], word)
    assert written == ["resume/2026-12-07.html", "resume/aujourdhui.html", "resume/archives.html"]
    assert 'href="/resume/2026-12-05.html"' in (out / "resume" / "2026-12-07.html").read_text(encoding="utf-8")
    assert [(p, d) for p, d, _ in db.public_pages("resume/")] == [("resume/2026-12-07.html", "2026-12-07")]
    # un déploiement efface le disque : la base les remet
    for file in (out / "resume").iterdir():
        file.unlink()
    assert "resume/2026-12-07.html" in public_pages.restore_daily()
    today = (out / "resume" / "2026-12-07.html").read_text(encoding="utf-8")
    latest = (out / "resume" / "aujourdhui.html").read_text(encoding="utf-8")
    assert latest == pages.daily_latest(today) and "Titre" in latest
    assert "Résumé du lundi 7 décembre" in (out / "resume" / "archives.html").read_text(encoding="utf-8")
    # le lendemain : le jour précédent est dans l'archive, même absent du disque
    public_pages.publish_daily(date(2026, 12, 8), "", [("Marchés", "Titre", "Source", "https://example.com")], [], word)
    assert 'href="/resume/2026-12-07.html"' in (out / "resume" / "2026-12-08.html").read_text(encoding="utf-8")


def test_la_base_garde_un_resume_par_jour(db):
    db.save_public_page("resume/2026-12-07.html", "2026-12-07", "<p>1</p>")
    db.save_public_page("resume/2026-12-07.html", "2026-12-07", "<p>2</p>")
    db.save_public_page("resume/2026-12-06.html", "2026-12-06", "<p>0</p>")
    db.save_public_page("bourse/x.html", "2026-12-07", "<p>x</p>")
    assert db.public_pages("resume/") == [("resume/2026-12-06.html", "2026-12-06", "<p>0</p>"),
                                          ("resume/2026-12-07.html", "2026-12-07", "<p>2</p>")]
    assert db.public_pages("re_ume/") == []  # « _ » n'est pas un joker


def test_plan_du_site_ecrit(out, db):
    indices, stocks = data()
    public_pages.publish_glossary()
    public_pages.publish_simulators()
    public_pages.publish_africa(indices, stocks, DAY)
    public_pages.publish_daily(DAY, "", [("Marchés", "Titre", "Source", "https://example.com")], [], ("Inflation", "x"))
    public_pages.write_sitemap()
    xml = (out / "sitemap.xml").read_text(encoding="utf-8")
    assert "<loc>https://finveille.com/about</loc></url>" in xml  # une page de l'application, sans date
    for path in ("bourse/afrique.html", "bourse/brvm-sonatel.html", "glossaire/inflation.html",
                 "resume/2026-12-07.html", "resume/archives.html", "simulateur/regle-de-72.html",
                 "simulateur/tous-les-simulateurs.html"):
        assert f"<loc>https://finveille.com/{path}</loc><lastmod>" in xml
    assert "aujourdhui" not in xml  # sa page canonique est la page datée
    assert xml.count("<loc>") == len(public_pages.APP_PAGES) + len(list(out.glob("*/*.html"))) - 1


def test_refresh_sans_rien_ne_plante(out, monkeypatch, capsys):
    from core import africa

    monkeypatch.setattr(africa, "fetch_africa", lambda: ([], []))
    now = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)
    count = public_pages.refresh(now)
    assert count == len(GLOSSARY) + 1 + 6  # glossaire et simulateurs seulement : ni titres ni valeurs, pas de résumé
    assert (out / "sitemap.xml").is_file() and not (out / "resume").exists()
    assert "a échoué" not in capsys.readouterr().out


def test_refresh_avec_des_donnees_et_une_etape_en_panne(out, monkeypatch, capsys):
    from core import africa

    indices, stocks = data()
    monkeypatch.setattr(africa, "fetch_africa", lambda: (indices, stocks))
    monkeypatch.setattr(public_pages, "publish_glossary", lambda: 1 / 0)
    count = public_pages.refresh(datetime(2026, 12, 7, 23, 30, tzinfo=timezone.utc))  # 00 h 30 à Paris : déjà le 8
    assert "pages publiques : glossaire a échoué : division by zero" in capsys.readouterr().out
    assert (out / "resume" / "2026-12-08.html").is_file() and (out / "bourse" / "afrique.html").is_file()
    assert count == len(list(out.glob("bourse/*.html"))) + 3 + 6 and (out / "sitemap.xml").is_file()


def test_refresh_sans_dossier_renvoie_zero(monkeypatch):
    monkeypatch.setattr(public_pages, "OUT_DIR", None)
    assert public_pages.refresh() == 0
    assert public_pages.restore_daily() == []


# --- deploy/brand_index.py -------------------------------------------------------------------------------------

def test_l_accueil_renvoie_vers_les_pages_statiques():
    text = brand_index.crawler_text("https://finveille.com")
    for path in ("bourse/afrique.html", "resume/aujourdhui.html", "glossaire/index-des-termes.html",
                 "simulateur/tous-les-simulateurs.html"):
        assert f'href="https://finveille.com/{path}"' in text


def test_brand_index_ecrit_les_pages_statiques(tmp_path, monkeypatch):
    import streamlit

    static = tmp_path / "streamlit" / "static"
    static.mkdir(parents=True)
    (static / "index.html").write_text("<html><head><title>Streamlit</title></head><body></body></html>")
    monkeypatch.setattr(streamlit, "__file__", str(tmp_path / "streamlit" / "__init__.py"))
    monkeypatch.setattr(public_pages, "OUT_DIR", None)  # main() le règle lui-même
    brand_index.main()
    assert {p.name for p in static.iterdir()} >= {"bourse", "glossaire", "resume", "simulateur", "sitemap.xml",
                                                  "robots.txt"}
    assert len(list((static / "simulateur").glob("*.html"))) == 6
    assert len(list((static / "glossaire").glob("*.html"))) == len(GLOSSARY) + 1
    sitemap = (static / "sitemap.xml").read_text(encoding="utf-8")
    assert "glossaire/inflation.html" in sitemap and "simulateur/credit-immobilier.html" in sitemap


# --- simulateurs -----------------------------------------------------------------------------------------------

SIMULATORS = {
    "credit-immobilier": ("Simulateur de crédit immobilier : mensualité et coût total",
                          f"{pages.fr_number(sim.loan_payment(200_000, 3.5, 20), 2)}{pages.NBSP}€"),
    "capacite-emprunt": ("Calculer sa capacité d'emprunt (règle des 35 %)",
                         f"{pages.fr_number(sim.borrowing_capacity(3000, 3.5, 20, 0.3), 0)}{pages.NBSP}€"),
    "interets-composes": ("Calcul des intérêts composés : simulateur d'épargne",
                          f"{pages.fr_number(sim.future_value(1000, 100, 5, 20), 0)}{pages.NBSP}€"),
    "inflation": ("Calculer l'impact de l'inflation sur son pouvoir d'achat",
                  f"{pages.fr_number(sim.purchasing_power(10_000, 2, 10).iloc[-1, 1], 0)}{pages.NBSP}€"),
    "regle-de-72": ("Règle de 72 : en combien de temps un placement double-t-il ?",
                    f"{pages.fr_number(sim.doubling_time(6)[1], 2)}{pages.NBSP}ans"),
}


def simulator_page(name):
    return dict(zip(SIMULATORS, pages.simulator_pages()))[name]


def script_of(html):
    """Le JavaScript de la page (la balise <script> sans attribut)."""
    return re.search(r"<script>(.*?)</script>", html, re.S).group(1)


@pytest.mark.parametrize("name", SIMULATORS)
def test_page_de_simulateur(name):
    title, example = SIMULATORS[name]
    path, html = simulator_page(name)
    assert path == f"simulateur/{name}.html"
    assert head(html) == f"{title} · FinVeille"
    assert f'<link rel="canonical" href="https://finveille.com/{path}">' in html
    nodes = kinds(html)  # le JSON-LD se lit une fois « <\\/ » remis en « </ »
    app = nodes["WebApplication"]
    assert app["applicationCategory"] == "FinanceApplication" and app["operatingSystem"] == "Tous"
    assert app["offers"]["price"] == "0" and app["offers"]["priceCurrency"] == "EUR" and app["inLanguage"] == "fr"
    assert app["author"] == {"@id": "https://finveille.com/#auteur"}
    questions = nodes["FAQPage"]["mainEntity"]
    assert len(questions) == 3 and all(q["acceptedAnswer"]["text"] for q in questions)
    for q in questions:  # chaque réponse du JSON-LD est écrite telle quelle dans la page
        assert htmllib.escape(q["acceptedAnswer"]["text"], quote=True) in main(html)
    assert [n["name"] for n in nodes["BreadcrumbList"]["itemListElement"]] == ["Accueil", "Simulateurs", title]
    assert example in main(html)  # l'exemple est calculé à la génération : lisible sans JavaScript
    assert 'href="/simulators"' in html and 'href="/simulateur/tous-les-simulateurs.html">Simulateurs</a>' in html
    assert htmllib.escape(pages.SIMULATOR_NOTE) in html and "hors frais de dossier et de garantie" in html
    form = re.search(r"<form.*?</form>", html, re.S).group(0)
    inputs = re.findall(r"<input [^>]*>", form)
    assert inputs and all('type="number"' in i and 'inputmode="decimal"' in i and 'step="any"' in i for i in inputs)
    for field in re.findall(r'<input id="(\w+)"', form):
        assert f'<label for="{field}">' in form
    assert '<output class="results"' in form and 'aria-live="polite"' in form
    script = script_of(html)
    assert "eval" not in script and "innerHTML" not in script and "http" not in script
    assert "<script src" not in html and "textContent" in script
    assert len(max(html.splitlines(), key=len)) < 60_000  # le JSON-LD tient sur une ligne, le reste reste lisible


def test_simulateur_credit_exemple_complet():
    _, html = simulator_page("credit-immobilier")
    text = main(html)
    schedule = sim.amortization(200_000, 3.5, 20, 0.3)
    for value in (sim.loan_payment(200_000, 3.5, 20) + 200_000 * 0.3 / 100 / 12, schedule["intérêts"].sum(),
                  schedule["assurance"].sum()):
        assert pages.fr_number(value, 2 if value < 10_000 else 0) in text
    for years in (15, 20, 25):  # le tableau des mensualités : 3 durées × 3 taux
        for rate in (3, 3.5, 4):
            assert f"{pages.fr_number(sim.loan_payment(200_000, rate, years), 2)}{pages.NBSP}€" in text


def test_simulateur_capacite_exemple():
    _, html = simulator_page("capacite-emprunt")
    assert f"{pages.fr_number(sim.borrowing_capacity(2000, 3.5, 25, 0.3), 0)}{pages.NBSP}€" in main(html)
    assert "Mensualité maximale (35 %)" in main(html) and pages.fr_number(1050, 2) in main(html)


def test_simulateur_regle_de_72_tableau():
    _, html = simulator_page("regle-de-72")
    assert main(html).count("<tr>") >= 11  # l'en-tête et 1 % à 10 %
    for rate in range(1, 11):
        assert f"{pages.fr_number(72 / rate, 2)}{pages.NBSP}ans" in main(html)


def test_simulateur_interets_composes_graphique():
    _, html = simulator_page("interets-composes")
    chart = re.search(r'<svg class="chart bars".*?</svg>', html, re.S).group(0)
    assert chart.count('class="paid"') == 20 and chart.count('class="gain"') == 20 and 'role="img"' in chart


def test_hub_des_simulateurs():
    path, html = pages.simulator_pages()[-1]
    assert path == "simulateur/tous-les-simulateurs.html" == pages.SIMULATOR_HUB_PATH
    for name, (title, _) in SIMULATORS.items():
        assert f'href="/simulateur/{name}.html"' in html and htmllib.escape(title) in html
    assert [i["name"] for i in kinds(html)["CollectionPage"]["mainEntity"]["itemListElement"]] == [
        t for t, _ in SIMULATORS.values()]
    assert "<script>" not in html  # pas de calculateur sur cette page
    assert not any(p.endswith("index.html") for p, _ in pages.simulator_pages())


def test_layout_script_est_optionnel_et_ferme_la_balise():
    assert "<script>" not in pages.layout("T", "d", "x.html", "<p>x</p>")
    html = pages.layout("T", "d", "x.html", "<p>x</p>", script="var a = '</script>';")
    assert html.count("</script>") == 2 and "<script>var a = '<\\/script>';</script>\n</body>" in html


def test_publish_simulators_ecrit_six_pages(out):
    written = public_pages.publish_simulators()
    assert len(written) == 6 and "simulateur/tous-les-simulateurs.html" in written
    for path in written:
        assert (out / path).is_file()
    public_pages.write_sitemap()
    xml = (out / "sitemap.xml").read_text(encoding="utf-8")
    for path in written:
        assert f"<loc>https://finveille.com/{path}</loc><lastmod>" in xml


# La même logique en JavaScript et en Python : on exécute les fonctions du script de la page avec node.

def run_js(html, calls):
    """Appelle des fonctions du script de la page avec node : [(nom, [arguments])] → les résultats."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node n'est pas installé")
    code = ("const f = new Function(process.argv[1] + '; return {' + process.argv[3] + '};')();"
            "console.log(JSON.stringify(JSON.parse(process.argv[2]).map(([n, a]) => f[n](...a))));")
    names = ",".join(sorted({name for name, _ in calls}))
    done = subprocess.run([node, "-e", code, script_of(html), json.dumps(calls), names], capture_output=True,
                          text=True, timeout=60, check=True)
    return json.loads(done.stdout)


def test_js_credit_comme_python():
    _, html = simulator_page("credit-immobilier")
    cases = [(200_000, 3.5, 20), (350_000, 4.25, 25), (120_000, 0, 10), (80_000, 1.1, 7)]
    got = run_js(html, [["fvLoan", list(case)] for case in cases])
    for case, value in zip(cases, got):
        assert value == pytest.approx(sim.loan_payment(*case), abs=0.01)
    inputs = {"montant": 200_000, "taux": 3.5, "duree": 20, "assurance": 0.3}
    result = run_js(html, [["fvCompute", [inputs]], ["fvCompute", [{**inputs, "assurance": None}]]])
    schedule = sim.amortization(200_000, 3.5, 20, 0.3)
    assert result[0]["interets"] == pytest.approx(schedule["intérêts"].sum(), abs=0.01)
    assert result[0]["assurance"] == pytest.approx(schedule["assurance"].sum(), abs=0.01)
    assert result[0]["total"] == pytest.approx(200_000 + schedule["intérêts"].sum() + schedule["assurance"].sum(),
                                               abs=0.01)
    assert result[1]["avecAssurance"] == pytest.approx(result[1]["mensualite"])  # null devient NaN : pas d'assurance


def test_js_interets_composes_comme_python():
    _, html = simulator_page("interets-composes")
    cases = [(1000, 100, 5, 20), (0, 250, 7.3, 30), (5000, 0, 3, 10), (2000, 50, 0, 15)]
    got = run_js(html, [["fvFuture", list(case)] for case in cases])
    for case, value in zip(cases, got):
        assert value == pytest.approx(sim.future_value(*case), abs=0.01)
        assert value == pytest.approx(sim.savings_plan(*case)["valeur"].iloc[-1], abs=0.01)
    result = run_js(html, [["fvCompute", [{"capital": 1000, "versement": 100, "rendement": 5, "duree": 20}]]])[0]
    assert result["verse"] == 1000 + 100 * 240
    assert result["interets"] == pytest.approx(sim.future_value(1000, 100, 5, 20) - 25_000, abs=0.01)


def test_js_capacite_inflation_et_regle_de_72_comme_python():
    _, html = simulator_page("capacite-emprunt")
    got = run_js(html, [["fvCapacity", [3000, 0, 3.5, 20, 0.3]], ["fvCapacity", [4200, 450, 2.9, 25, 0]]])
    assert got[0] == pytest.approx(sim.borrowing_capacity(3000, 3.5, 20, 0.3), abs=0.01)
    # 450 € de crédits en cours : comme des revenus plus faibles de 450 ÷ 35 %
    assert got[1] == pytest.approx(sim.borrowing_capacity(4200 - 450 / 0.35, 2.9, 25), abs=0.01)
    _, html = simulator_page("inflation")
    got = run_js(html, [["fvPower", [10_000, 2, 10]], ["fvPower", [350, 3.7, 6]]])
    assert got[0] == pytest.approx(sim.purchasing_power(10_000, 2, 10)["pouvoir d'achat"].iloc[-1], abs=0.01)
    assert got[1] == pytest.approx(sim.purchasing_power(350, 3.7, 6)["pouvoir d'achat"].iloc[-1], abs=0.01)
    _, html = simulator_page("regle-de-72")
    got = run_js(html, [["fvDoubling", [6]], ["fvDoubling", [2.5]]])
    assert got[0] == pytest.approx(sim.doubling_time(6)) and got[1] == pytest.approx(sim.doubling_time(2.5))


def test_js_champs_invalides_donnent_null():
    _, html = simulator_page("credit-immobilier")
    bad = [{"montant": None, "taux": 3.5, "duree": 20}, {"montant": -5, "taux": 3.5, "duree": 20},
           {"montant": 1000, "taux": -1, "duree": 20}, {"montant": 1000, "taux": 3.5, "duree": 0},
           {"montant": 1000, "taux": 3.5, "duree": 20, "assurance": -1}]
    assert run_js(html, [["fvCompute", [{"assurance": None, **case}]] for case in bad]) == [None] * 5
