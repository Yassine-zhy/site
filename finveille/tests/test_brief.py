"""Le brief du jour : phrase sur les marchés, sujets qui montent, histoire la plus reprise, export."""

from datetime import datetime, timezone

from conftest import make_article
from core import analytics
from core.brief import Brief, front_page, market_sentence


def test_phrase_sur_les_marches():
    sentence = market_sentence({"^FCHI": 0.95, "^GSPC": -0.3, "GC=F": 1.6, "EURUSD=X": 0.01, "^STOXX50E": 0.4})
    assert sentence.startswith("Séance de baisse à Wall Street : le S&P 500 cède 0,30")
    assert "En Europe, l'Euro Stoxx 50 gagne 0,40" in sentence
    assert "l'or s'envole de 1,60" in sentence
    assert "l'euro face au dollar est stable" in sentence
    assert "CAC 40" not in sentence  # le CAC 40 n'est plus cité : l'Euro Stoxx 50 représente l'Europe
    assert market_sentence({}) == "" and market_sentence({"^FCHI": 1.0}) == ""


def test_la_phrase_commence_par_wall_street_quand_le_sp_500_est_connu():
    changes = {"^GSPC": -2.91, "^STOXX50E": 0.5, "^N225": -0.3, "BZ=F": 1.2, "GC=F": 0.4, "BTC-USD": 2.0,
               "EURUSD=X": 0.0}
    sentence = market_sentence(changes).replace("\u202f", " ")
    assert sentence.startswith("Séance de baisse à Wall Street : le S&P 500 chute de 2,91 %.")
    order = ["Wall Street", "En Europe, l'Euro Stoxx 50", "à Tokyo, le Nikkei", "le pétrole Brent", "l'or",
             "le bitcoin", "l'euro face au dollar"]
    positions = [sentence.index(part) for part in order]
    assert positions == sorted(positions)


def test_sans_le_sp_500_la_phrase_commence_par_le_premier_marche_connu():
    def said(changes: dict) -> str:
        return market_sentence(changes).replace("\u202f", " ")  # l'espace fine insécable de « 0,40 % »

    assert said({"^STOXX50E": 0.4, "^N225": -0.3}).startswith(
        "Séance de hausse en Europe : l'Euro Stoxx 50 gagne 0,40 %. À Tokyo, le Nikkei cède 0,30 %.")
    assert said({"^N225": 1.0, "GC=F": 0.5}).startswith("Séance de hausse à Tokyo : le Nikkei gagne 1,00 %.")
    assert said({"GC=F": 1.6, "BTC-USD": -0.2}).startswith("Sur les marchés, l'or s'envole de 1,60 %")


def test_sujets_qui_montent_et_ecriture_d_origine():
    now = datetime.now(timezone.utc)
    recent = [make_article(f"SpaceX unveils rocket number {i}", hours_ago=2) for i in range(4)]
    older = [make_article(f"Inflation report {i}", hours_ago=40) for i in range(6)]
    topics = analytics.rising_topics(recent + older, now=now, minimum=3)
    terms = [term for term, _, _ in topics]
    assert all(" " in term for term in terms[:2])  # à égalité, les paires de mots passent avant les mots seuls
    assert "SpaceX unveils" in terms  # écriture d'origine retrouvée dans les titres (et pas « spacex unveils »)
    assert topics[0][1:] == (4, 0)  # 4 dépêches récentes, aucune avant
    assert not any("inflation" in term.lower() for term in terms)  # sujet ancien : ne « monte » pas


def test_histoire_la_plus_reprise():
    same_story = [
        make_article("UK sanctions three crypto exchanges tied to Russia", source="CoinDesk"),
        make_article("UK slaps sanctions on three crypto exchanges over Russia links", source="Cointelegraph"),
        make_article("Apple unveils a new iPhone", source="CNBC"),
    ]
    best, echoes = analytics.most_covered(same_story)[0]
    assert best.source in {"CoinDesk", "Cointelegraph"} and echoes == 1


def test_un_editeur_ne_se_confirme_pas_lui_meme():
    """Investing.com et sa version française sont le même éditeur ; à égalité, un grand rendez-vous passe avant un communiqué."""
    articles = [
        make_article("Anteris extends supply agreement with Harvey", source="Investing.com", hours_ago=0),
        make_article("Anteris extends supply agreement with Harvey Industries", source="Investing.com France", hours_ago=0),
        make_article("Bank of Canada reached consensus on December hike", source="BNN Bloomberg", hours_ago=5),
    ]
    best, echoes = analytics.most_covered(articles)[0]
    assert echoes == 0 and best.source == "BNN Bloomberg"


def test_un_rendez_vous_n_occupe_qu_une_rubrique():
    articles = [
        make_article("Bank of Canada raises its key rate", source="BNN Bloomberg", category="macro"),
        make_article("La Banque du Canada relève son taux directeur", source="La Presse Affaires", category="entreprises"),
        make_article("Airbus signe une commande de cent avions", source="Challenges", category="entreprises", hours_ago=9),
    ]
    page = front_page(articles, {"macro": "Macro", "entreprises": "Entreprises"})
    assert [article.source for _, article, _ in page] == ["BNN Bloomberg", "Challenges"]


def test_les_mots_passe_partout_ne_sont_pas_des_sujets():
    assert not analytics.is_subject("energy", ["Suncor Energy rises"]) and analytics.is_subject("anthropic", ["Anthropic grows"])


def test_export_markdown():
    brief = Brief(date_label="samedi 10 octobre 2026", market="Séance de hausse.",
                  headlines=[("Macro", "La BCE maintient ses taux", "BCE", "https://example.com")],
                  word=("PER", "Cours ÷ bénéfice par action."))
    text = brief.to_markdown()
    assert text.startswith("# FinVeille · Le brief du samedi 10 octobre 2026")
    assert "- **Macro** · [La BCE maintient ses taux](https://example.com) (BCE)" in text
    assert "**PER** : Cours ÷ bénéfice par action." in text
    assert "## Agenda" not in text  # une rubrique vide n'apparaît pas
