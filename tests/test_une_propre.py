"""L'accueil (étape 70) : seulement de l'économie, chaque histoire une fois, une vraie une."""

from datetime import datetime, timedelta, timezone

import pytest

from core import aggregator, relevance
from core.models import Article

NOW = datetime.now(timezone.utc)


def dispatch(title, source="La Tribune", url=None, hours=1, **more):
    return Article(title=title, url=url or f"https://exemple.fr/economie/{abs(hash((title, source)))}", source=source,
                   published=NOW - timedelta(hours=hours), **more)


@pytest.mark.parametrize("title, source, path", [
    ("Le tiramisu aux litchis. La recette d’Anne Etorre", "La Tribune", "article/la-tribune-dimanche/culture-lifestyle/1/le-tiramisu"),
    ("Hôtels élégants, restaurants gastronomiques… Comment Berlin est devenue chic", "Challenges", "lifestyle/hotels-elegants"),
    ("OPINION. « Nous souhaitons la victoire de Dominique de Villepin »", "La Tribune", "article/la-tribune-dimanche/opinions/1/x"),
    ("Émission du 26 décembre 2026", "BFM Business", "economie/replay-emissions/check-up-sante/x"),
    ("Tradez 17 300 € de crypto sans frais avec Finst et recevez 20 €", "Cryptoast", "tradez"),
    ("Ouvert ou fermé pendant les congés de Noël?", "Radio-Canada Économie", "article/info/1/ouvert-ferme"),
    ("Seven killed in strike on school in Yemen’s Taiz, medical sources say", "Investing.com", "news/commodities-news/x"),
])
def test_ce_qui_n_est_pas_de_l_economie_reste_dehors(title, source, path):
    article = dispatch(title, source, f"https://exemple.fr/{path}")
    assert relevance.off_topic(article)
    assert aggregator.run_tasks([("test", lambda: [article], ())])[0] == []


@pytest.mark.parametrize("title, source, path", [
    ("Le BHV fermera définitivement ses portes le 27 décembre au soir", "Franceinfo Économie", "economie/commerce/bhv"),
    ("Budget 2027 : Le RN saisit à son tour le Conseil constitutionnel", "20 Minutes Économie", "politique/budget"),
    ("La dette française désormais détenue à 60 % par des investisseurs étrangers", "Le Monde Économie", "politique/article/x"),
    ("Rogers signale un incident de cybersécurité lié à des données", "Le Devoir Économie", "economie/techno/rogers"),
    ("Ray-Ban maker EssilorLuxottica to acquire Canada’s New Look Vision Group", "The Globe and Mail", "world/article-x"),
    ("Un titre sans aucun mot connu", "BFM Bourse", "x"),   # une source qui ne publie que de la finance n'est pas triée
])
def test_une_vraie_nouvelle_reste(title, source, path):
    assert not relevance.off_topic(dispatch(title, source, f"https://exemple.fr/{path}"))


ALPINE = [dispatch("Alerte sécurité sur l'Alpine A390 : Renault ordonne l'arrêt immédiat de plus de 1 100 véhicules en France"),
          dispatch("Renault alerte les propriétaires d’Alpine A390 sur un risque d’incendie", "Investing.com France"),
          dispatch("Renault says no driving of certain Alpine A390s due to fire risk", "Seeking Alpha")]
# le reste du fil : c'est lui qui dit quels mots sont rares
OTHERS = [dispatch(title, "BFM Business") for title in (
    "La croissance slovène frôle les 4% en 2026", "Le champagne perd du terrain face aux crémants", "La Corée du Sud construit des sous-marins",
    "Couche-Tard coincé avec 700 kiosques à bitcoin", "Acheter de l'or : lingots et fiscalité", "Google investit massivement dans l'intelligence artificielle",
    "Le Japon vote un budget record", "Orange signe avec Morrison pour ses data centers")]


def test_une_histoire_n_apparait_qu_une_fois_meme_en_deux_langues():
    stories = relevance.group_stories(ALPINE + OTHERS)
    assert len(stories) == 1 + len(OTHERS)
    assert len(stories[0][1]) == 2 and relevance.echoes(*stories[0]) == ["Investing.com France", "Seeking Alpha"]


def test_la_version_francaise_est_presentee():
    head, others = relevance.in_french((ALPINE[2], ALPINE[:2]))
    assert head is ALPINE[0] and len(others) == 2


def test_deux_titres_de_formule_du_meme_media_restent_separes():
    pair = [dispatch("CAC 40 : Alors que les prix du pétrole chutent, le CAC 40 poursuit son ascension", "BFM Bourse"),
            dispatch("CAC 40 : Avant la pause de Noël, le CAC 40 termine en hausse", "BFM Bourse")]
    assert len(relevance.group_stories(pair + OTHERS)) == 2 + len(OTHERS)


def test_la_une_met_l_histoire_reprise_devant_et_les_conseils_derriere():
    guide = dispatch("Comment investir en Bourse ? Les taux, les actions et les obligations", "Capital", hours=0)
    light = dispatch("Le leader mondial des truffes est français", hours=0)
    ranked = [head for head, _ in relevance.front_rank(relevance.group_stories([guide, light, *ALPINE, *OTHERS]), NOW)]
    assert ranked[0] is ALPINE[0] and light not in ranked


def test_un_conseil_passe_apres_une_nouvelle_de_meme_poids():
    guide = dispatch("Comment investir en Bourse ? Les taux, les actions et les obligations", "Capital")
    news = dispatch("Les taux, les actions et les obligations reculent en Bourse", "BFM Business", hours=3)
    assert relevance.front_rank([(guide, []), (news, [])], NOW)[0][0] is news


def test_une_edition_etrangere_du_meme_media_ne_compte_pas():
    assert relevance.echoes(dispatch("a", "Investing.com France"), [dispatch("b", "Investing.com")]) == []


def test_une_histoire_ne_fait_qu_une_tendance():
    from core.analytics import distinct_topics

    items = [dispatch(f"{verb} Alpine A390 chez Renault", source) for verb, source in
             (("Rappel :", "A"), ("Incendie :", "B"), ("Alerte :", "C"), ("Danger :", "D"))]
    items += [dispatch(f"{verb} Coinbase", source) for verb, source in (("Vol chez", "A"), ("Pirates contre", "B"), ("Enquête sur", "C"))]
    names = [name for name, *_ in distinct_topics(items, NOW)]
    assert len(names) == 2 and "Coinbase" in names


def test_le_telephone_est_reconnu_a_son_navigateur():
    import ui
    assert ui.on_phone("Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) Mobile/15E148 Safari/604.1")
    assert ui.on_phone("Mozilla/5.0 (Linux; Android 15; Pixel 9) Chrome/143 Mobile")
    assert not ui.on_phone("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Safari/605.1.15")
    assert not ui.on_phone("")
