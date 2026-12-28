"""Le brief du jour : phrase sur les marchés, sujets qui montent, histoire la plus reprise, export."""

from datetime import date, datetime, timezone

import pandas as pd

from conftest import make_article
from core import analytics
from core.brief import Brief, front_page, market_brief, market_sentence
from core.market import Quote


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
    # une seule histoire, présentée par sa version française ; l'autre rubrique garde la sienne
    assert [(label, article.source, echoes) for label, article, echoes in page] == [
        ("Macro", "La Presse Affaires", 1), ("Entreprises", "Challenges", 0)]


# --- Étape 72 : chaque chiffre avec le jour de sa séance, chaque histoire une seule fois -------------------------------

def cours(symbol: str, *points: tuple[str, float]) -> Quote:
    history = pd.Series([v for _, v in points], index=pd.to_datetime([d for d, _ in points]))
    return Quote(symbol, symbol, "", "%", history.iloc[-1], history.iloc[-2], history)


NOEL = [cours("^GSPC", ("2026-12-23", 100.0), ("2026-12-24", 101.0)), cours("^STOXX50E", ("2026-12-23", 100.0), ("2026-12-24", 100.5)),
        cours("^N225", ("2026-12-24", 100.0), ("2026-12-25", 99.0)), cours("BZ=F", ("2026-12-24", 100.0), ("2026-12-27", 97.0)),
        cours("BTC-USD", ("2026-12-27", 100.0), ("2026-12-28", 100.5))]


def test_le_lundi_la_seance_du_jeudi_est_datee_et_au_passe():
    sentence = market_brief(NOEL, date(2026, 12, 28)).replace("\u202f", " ")
    assert sentence == ("Dernière séance à Wall Street, jeudi 24 décembre : le S&P 500 a gagné 1,00 %. "
                        "En Europe, l'Euro Stoxx 50 a gagné 0,50 % ; à Tokyo, le Nikkei a cédé 1,00 % (vendredi 25 décembre). "
                        "En ce moment, le pétrole Brent chute de 3,00 % et le bitcoin gagne 0,50 %.")   # la séance du dimanche soir


def test_le_samedi_le_petrole_ne_cote_plus_mais_le_bitcoin_si():
    quotes = [cours("^GSPC", ("2026-12-17", 100.0), ("2026-12-18", 101.0)), cours("GC=F", ("2026-12-17", 100.0), ("2026-12-18", 101.0)),
              cours("BTC-USD", ("2026-12-18", 100.0), ("2026-12-19", 99.0))]
    sentence = market_brief(quotes, date(2026, 12, 19)).replace("\u202f", " ")
    assert "Par ailleurs, l'or a gagné 1,00 %. En ce moment, le bitcoin cède 1,00 %." in sentence


def test_tous_du_jour_rien_a_dater():
    quotes = [cours(s, ("2026-12-21", 100.0), ("2026-12-22", 101.0)) for s in ("^GSPC", "^N225", "GC=F")]
    assert market_brief(quotes, date(2026, 12, 22)) == market_sentence({"^GSPC": 1.0, "^N225": 1.0, "GC=F": 1.0})
    assert market_brief([], date(2026, 12, 22)) == ""


def test_la_meme_histoire_n_occupe_jamais_deux_rubriques():
    articles = [
        make_article("Trump ne signera pas la loi sur les puces mais la laissera entrer en vigueur", source="France 24 Économie", category="macro"),
        make_article("Trump refuse de signer la loi sur les puces, qui entrera en vigueur", source="Le Figaro Économie", category="entreprises"),
        make_article("Trump won't sign China AI chip bill but will let it become law", source="Reuters", category="marches"),
        make_article("Airbus signe une commande de cent avions", source="Challenges", category="entreprises", hours_ago=9),
        make_article("Les banques françaises relèvent leurs bénéfices", source="Capital", category="marches", hours_ago=9),
    ]
    page = front_page(articles, {"marches": "Marchés", "entreprises": "Entreprises", "macro": "Macro"})
    assert [(label, article.source) for label, article, _ in page] == [("Marchés", "Capital"), ("Entreprises", "Challenges"),
                                                                       ("Macro", "France 24 Économie")]


def test_l_ia_recoit_le_jour_de_chaque_seance():
    from core import assistant

    messages, _ = assistant.digest_messages([], NOEL[:1], datetime(2026, 12, 28, 7, tzinfo=timezone.utc))
    assert "sur la séance du jeudi 24 décembre" in messages[0]["content"] and "lundi 28 décembre 2026" in messages[0]["content"]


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


def test_le_dimanche_soir_n_est_pas_une_seance():
    from core.market import without_sunday

    closes = pd.Series([90.8, 87.52, 87.27], index=pd.to_datetime(["2026-12-24", "2026-12-27", "2026-12-28"]))
    assert list(without_sunday("BZ=F", closes)) == [90.8, 87.27]            # le lundi : la baisse part du jeudi
    assert list(without_sunday("BZ=F", closes.iloc[:2])) == [90.8, 87.52]   # le dimanche soir : son cours est le dernier connu
    assert len(without_sunday("BTC-USD", closes)) == 3                      # le bitcoin cote le dimanche
