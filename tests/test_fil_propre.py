"""Le fil de l'accueil (étape 67) : pas de dépêche du futur, pas de rafale automatique, pas deux fois la même histoire."""

from datetime import datetime, timedelta, timezone

from core import aggregator, analytics, sources
from core.models import Article

NOW = datetime.now(timezone.utc)


def article(title, source="A", image=None, published=NOW):
    return Article(title=title, url=f"https://example.com/{abs(hash((title, source)))}", source=source, published=published, image=image)


def test_un_decalage_horaire_faux_est_ignore():
    entry = {"published": "Wed, 23 Dec 2020 19:31:44 -0400", "published_parsed": (2020, 12, 23, 23, 31, 44, 2, 358, 0)}
    assert sources._entry_date(entry, "utc") == datetime(2020, 12, 23, 19, 31, 44, tzinfo=timezone.utc)
    assert sources._entry_date(entry) == datetime(2020, 12, 23, 23, 31, 44, tzinfo=timezone.utc)


def test_aucune_depeche_ne_vient_du_futur():
    later = NOW + timedelta(hours=4)
    assert sources._entry_date({"published_parsed": later.timetuple()}) <= datetime.now(timezone.utc)


def test_les_avis_automatiques_restent_dehors():
    noise = ["Tuttle Capital Hvy Assts LO ETF declares $0.1381 dividend", "NVIDIA stock trades reported by Lucia McBath"]
    news = ["Apple declares $0.26 dividend", "BlackRock launches a bitcoin ETF"]
    found, _ = aggregator.run_tasks([("test", lambda: [article(t) for t in noise + news], ())])
    assert sorted(a.title for a in found) == sorted(news)


def test_une_histoire_repetee_est_reconnue():
    lead = article("Bank of Canada reached 'clear consensus' for December hike despite falling oil prices")
    assert analytics.same_story(lead, article("Banque du Canada | Un consensus pour la hausse du taux de décembre"))
    assert analytics.same_story(article("Un titre", image="p.jpg"), article("Autre chose", image="p.jpg"))
    assert not analytics.same_story(lead, article("ChatGPT-maker OpenAI plans to open a new office in Toronto"))


def test_un_sujet_est_un_nom_propre_ou_un_mot_d_economie():
    titles = ["Le groupe Anthropic grâce à l'inflation", "Anthropic : le groupe progresse", "Anthropic et l'inflation, grâce au groupe"]
    items = [article(t, source) for t, source in zip(titles, "ABC")]
    found = [term for term, *_ in analytics.rising_topics(items, minimum=2)]
    assert "Anthropic" in found and "Inflation" in found and "groupe" not in found and "grâce" not in found


def test_une_rafale_d_un_seul_media_n_est_pas_un_sujet():
    items = [article(f"TrueShares lance le fonds numéro {n}", "Seeking Alpha") for n in range(5)] + [article("Nvidia grimpe", "B")]
    assert "TrueShares" not in [term for term, *_ in analytics.rising_topics(items)]


def test_les_photos_sont_demandees_a_la_bonne_taille():
    from core.images import sized

    arc = "https://www.theglobeandmail.com/resizer/v2/ABC.jpg?auth=1a2b&smart=true&width=7567&height=5045&quality=80"
    assert sized(arc, 900) == "https://www.theglobeandmail.com/resizer/v2/ABC.jpg?auth=1a2b&smart=true&width=900&height=600&quality=80"
    assert sized("https://i.f1g.fr/media/cms/3000x2001_crop/2026/a.jpg", 1200) == "https://i.f1g.fr/media/cms/1200x800_crop/2026/a.jpg"
    assert sized("https://ichef.bbci.co.uk/ace/standard/240/x.jpg", 800).endswith("/standard/800/x.jpg")
    assert sized("https://fortune.com/a.jpg?w=2048", 480) == "https://fortune.com/a.jpg?w=480"
    small = "https://www.bnnbloomberg.ca/resizer/v2/A.jpg?auth=1&width=400&height=300"
    assert sized(small, 900) == small and sized("https://exemple.fr/a.jpg", 900) == "https://exemple.fr/a.jpg" and sized(None, 900) is None


def test_une_adresse_de_photo_encodee_est_remise_en_clair():
    from core.sources import _entry_image

    assert _entry_image({"media_content": [{"url": "https%3A%2F%2Fexemple.fr%2Fa.jpg"}]}) == "https://exemple.fr/a.jpg"
    assert _entry_image({"media_content": [{"url": "https://a.fr/_ipx/x%2Fb.jpg"}]}) == "https://a.fr/_ipx/x%2Fb.jpg"


def test_un_resume_reduit_a_une_adresse_disparait():
    from core.sources import clean_html

    assert clean_html("https://www.tradingsat.com/actualites/lvmh-1176108.html") == ""
    assert clean_html("Investing.com -- Erste a une vue positive") == "Erste a une vue positive"
    assert clean_html("Voir https://a.fr pour la suite") == "Voir https://a.fr pour la suite"


def test_les_avis_automatiques_de_seuil_sortent_du_fil():
    from core.aggregator import ROUTINE

    assert ROUTINE.search("Le titre EFS atteint un plus bas de 52 semaines à 13,85 USD")
    assert ROUTINE.search("Acme stock hits 52-week low at 5.68 USD")
    assert not ROUTINE.search("Nvidia tombe à un plus bas de 52 semaines après la dégradation de S&P")


def test_chaque_classe_affichee_a_son_style():
    """Un ménage dans theme.py avait emporté le style des dépêches citées par l'assistant : logos énormes, liens collés."""
    import re
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    pages = {path: path.read_text(encoding="utf-8") for path in [*root.glob("*.py"), *root.glob("views/*.py")]}
    scripts = "".join(path.read_text(encoding="utf-8") for path in root.glob("static/fv3d/*.js"))
    styled = set(re.findall(r"\.(fv[\w-]+)", "".join(pages.values()) + scripts))
    lost = {name: path.name for path, text in pages.items() for names in re.findall(r'class="([^"{}]+)"', text)
            for name in names.split() if name.startswith("fv") and name not in styled}
    assert not lost


def test_les_ventes_de_dirigeants_a_la_chaine_sortent_du_fil():
    from datetime import datetime, timezone

    from core.aggregator import is_noise
    from core.models import Article

    def noise(title):
        return is_noise(Article(title=title, url="https://x.fr", source="Investing.com France", published=datetime.now(timezone.utc)))

    for title in ["Le directeur financier de Viasat vend des actions pour 261.218$", "Un directeur de FibroBiologics achète pour 157.699$ d’actions",
                  "KM&T Investment cède des actions Compass Minerals pour 1,03M$", "Le directeur juridique de Maplebear vend des actions pour 1,04 million $",
                  "Consumers Bancorp CEO Ralph J. Lober II buys $15,830 in stock", "L’action WesBanco Inc ADR atteint un plus bas de 52 semaines à 23,21 USD"]:
        assert noise(title), title
    for title in ["Le PDG de Nvidia vend des actions pour 40 millions $", "Cipher Pharmaceuticals acquires Azelex® from Almirall for $30M",
                  "Danone achète une marque de yaourts pour 300 millions €", "L’action NVIDIA atteint 200 $ pour la première fois",
                  "Un milliardaire vend son yacht pour 30 millions $", "Pourquoi les actions chutent en Bourse aujourd'hui"]:
        assert not noise(title), title
