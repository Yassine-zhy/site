"""Ce qui a sa place sur FinVeille (étape 70) : l'économie et la finance, chaque histoire une seule fois.

Les flux « Économie » des grands médias charrient aussi des recettes, des films, des tribunes politiques et des rediffusions
d'émissions. Deux indices les trahissent : la rubrique que le média écrit lui-même dans l'adresse de l'article
(`/culture-lifestyle/`, `/opinions/`), et l'absence de tout mot d'économie. Aucun modèle, aucun appel réseau.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from datetime import timedelta

from core import analytics
from core.config import CATEGORY_KEYWORDS, FRENCH_SOURCES, SPECIALISTS
from core.filters import normalize
from core.models import Article

# Une rediffusion, une vidéo d'émission, une publicité déguisée : jamais une dépêche, quel que soit le sujet
_NOT_NEWS = re.compile(r"/replay-emissions/|/investment-ideas/|/quiz/|/mots-croises|/horoscope", re.IGNORECASE)
_PROMO = re.compile(r"investingpro|\bsans frais avec\b|\brecevez \d|\bcode promo\b|\boffre de bienvenue\b|\bbon plan\b|^émission du \d|^le best of\b|^quiz\b|promo code|\bsign[- ]?up bonus\b",
                    re.IGNORECASE)

# Les rubriques des médias qui ne parlent pas d'économie (un morceau entier de l'adresse, entre deux barres). Les secondes sont
# mêlées : la politique et le monde y croisent souvent l'économie (le budget, un rachat), un mot fort du titre les rachète.
_OFF_SECTION = re.compile(
    r"/(?:culture(?:-[\w-]+)?|lifestyle|life-?and-?arts?|arts?|entertainment|style|sports?|opinions?|idees|debats|people|gastronomie|cuisine|"
    r"voyages?|travel|sante|health|well|animaux|biodiversite|essais|cinema|musique|series|television|france-televisions|decouverte|m-le-mag|"
    r"m-perso|en-bref|faits-divers|meteo|weather|le-vrai-du-faux-junior|recipes?|food|puzzles?)/", re.IGNORECASE)

_MIXED_SECTION = re.compile(r"/(?:politique|politics|world|monde|societe)/", re.IGNORECASE)

# Des mots de loisirs, de météo ou de vie quotidienne : ils pèsent contre un article
_OFF_WORDS = re.compile(r"""\b(?:
    recettes?\ d[e'’](?!\s*(?:l['’]inflation|poche))(?=.{0,30}\b(?:chef|cuisine|dessert))|tiramisu|film|films|cinema|acteurs?|actrices?|realisateur|series\ pour|ecrans|theatre|musee|concerts?|album|
    star\ academy|patissier|chef\ .{0,12}etoile|gastronomiques?|reveillon|skieurs?|motoneige|meteo|tempete|traversees|horoscope|
    ouvert\ ou\ ferme|ouvert\ et\ ferme|personnalites|vie\ privee|enfants|campagne\ presidentielle|label\ touristique|route\ forestiere|sortie\ spatiale|
    movie|movies|actor|actress|celebrity|recipes?|wedding|dating|parenting|my\ (?:husband|wife|mom|dad|son|daughter|parents)|weather|storm|football|nfl|nba
)\b""", re.IGNORECASE | re.VERBOSE)

# Le vocabulaire de l'économie, en français et en anglais : des débuts de mots, comparés au texte sans accents
_STRONG = re.compile(r"""\b(?:
    bours|action(?:s|naire)|cours\ d|dividend|obligation|taux|rendement|inflation|croissance|recession|pib\b|gdp\b|dett|debt|deficit|budget|fiscal|impot|tax|
    banqu|bank|fed\b|bce\b|ecb\b|fmi\b|imf\b|livret|epargn|savings|placement|invest|patrimoine|immobili|housing|mortgage|loyer|credit|pret\ |loan|assurance|insur|retrait|pension|
    petrol|oil\b|crude|gnl\b|lng\b|gaz\b|carburant|essence\b|energi|energy|electricit|nucleaire|nuclear|or\ (?:peut|a\ |atteint|recule|grimpe)|l'or\b|gold\b|argent\ metal|lithium|cobalt|cuivre|copper|metaux|uranium|
    crypto|bitcoin|ether|stablecoin|blockchain|token|etf|pea\b|private\ equity|
    droits\ de\ douane|douan|tariff|export|import(?!an)|trade\b|commerci|sanction|restriction|
    chomage|emploi|salaire|salari|licenci|jobs?\b|layoff|unemploy|wage|payroll|greve|strike\ (?:at|by|action)|smic\b|
    faillite|bankrupt|rachat|acqui|fusion|merger|ipo\b|benefic|profit|chiffre\ d'affaires|revenue|earnings|resultats|previsions|forecast|
    stock|share(?:s|holder)|market|bond|yield|investor|fund|hedge|nasdaq|dow\b|wall\ street|cac\b|dax\b|tsx\b|
    semi-?conducteur|semiconductor|puces|chips?\b|antitrust|concurrence|recettes\ fiscales|suppressions?\ de\ postes|liquidites|soldes\ d
)""", re.IGNORECASE | re.VERBOSE)
_BROAD = re.compile(r"""\b(?:
    econom|prix|price|vente|vend|sale|achat|achet|acheteur|buy|cout|cost|pouvoir\ d'achat|consomm|consumer|commerce|magasin|retail|soldes|industri|usine|factory|plant\b|
    entrepris|compan|societe\ |patron|pdg|ceo\b|dirigeant|groupe\b|filiale|marque|brand|fournisseur|supply|production|producteur|agricol|farm|surtax|
    milliard|million|billion|euros?\b|dollars?\b|[$€£]|%|constructeur|automobile|vehicules?|compagnie|airline|vols\b|aeroport|airport|logistique|transport|
    cyberattaque|cyberattack|cybersecurit|donnees\ des\ clients|data\ breach|intelligence\ artificielle|l'ia\b|\bia\b|\bai\b|data\ centers?|start-?up|tech\b|telecom|
    contrat|contract|subvention|prime|primes|budgetaire|petroliers?|tankers?|loi\b|norme|epicerie|abonnement|publicit|escroc|arnaque|fraud|remboursement|syndicat|union\ workers|commercant|fermeture\ definitive|ferme\w*\ (?:definitiv|\w+\ portes)|maker\b|business|transaction|financ|outage|debit\ card
)""", re.IGNORECASE | re.VERBOSE)
_KEYWORDS = [re.compile(rf"\b{re.escape(word)}\b") for words in CATEGORY_KEYWORDS.values() for word in words if word not in ("toronto", "rally", "token")]


def substance(article: Article) -> int:
    """De quoi parle vraiment un article ? Un nombre : 3 et plus, une nouvelle économique ; 1 ou 2, un sujet voisin ;
    0 ou moins, rien à voir. Le titre compte double, la rubrique du média et les mots de loisirs retirent des points."""
    title, text = normalize(article.title).replace("’", "'"), normalize(article.summary or "").replace("’", "'")
    score = 2 * min(len({m.group().strip() for m in _STRONG.finditer(title)}), 3) + min(len({m.group().strip() for m in _BROAD.finditer(title)}), 3)
    score += any(p.search(title) for p in _KEYWORDS)
    score += 2 * analytics.weighty(article)
    score += bool(_STRONG.search(text)) + bool(_BROAD.search(text))
    score -= 4 * bool(_OFF_SECTION.search(article.url)) + 4 * bool(_OFF_WORDS.search(title))
    if _MIXED_SECTION.search(article.url):
        score -= 1 if _STRONG.search(title) else 4
    return score


def off_topic(article: Article) -> bool:
    """Rien à faire sur un site de finance : une rediffusion, une publicité, ou un sujet sans rapport."""
    if _NOT_NEWS.search(article.url) or _PROMO.search(article.title):
        return True
    return article.source not in SPECIALISTS and substance(article) <= 0


# --- Chaque histoire une seule fois ----------------------------------------------------------------------------------
STORY_HOURS = 60   # au-delà, deux titres qui se ressemblent racontent sans doute deux moments différents
# La part commune à deux titres (leurs mots pesés par leur rareté), réglée sur 571 vraies dépêches : au-dessus, la même histoire.
# Plus basse si les trois mots communs sont rares (« Alpine », « A390 », « Renault », même traduits) ; plus haute au sein d'un même
# média, qui réutilise ses formules (« CAC 40 : alors que… »), et pour rejoindre une histoire par un autre titre que sa tête.
ALIKE, ALIKE_RARE, ALIKE_SAME_MEDIA, ALIKE_MEMBER = 0.23, 0.165, 0.35, 0.30
RARE = 8   # un mot rare : au plus 8 titres du fil
USUAL = 300   # la taille ordinaire du fil : dans une courte liste (une recherche), un mot répété ne devient pas banal


def title_words(article: Article) -> frozenset[str]:
    """Les mots d'un titre qui portent l'histoire, sans leur pluriel : « avions » et « avion » sont le même."""
    return frozenset(w.rstrip("s") if len(w) > 4 else w for w in analytics.title_terms(article.title) if " " not in w)


def group_stories(articles: list[Article]) -> list[tuple[Article, list[Article]]]:
    """Rassemble les dépêches qui racontent la même histoire : [(la première de la liste, les autres), …], dans l'ordre reçu.

    Un mot compte d'autant plus qu'il est rare dans le fil : « Alpine » rapproche deux titres, « Noël » non.
    """
    words = [title_words(article) for article in articles]
    seen = Counter(word for terms in words for word in terms)
    size = max(len(articles), USUAL)
    weight = {word: math.log((size + 1) / count) for word, count in seen.items()}
    total = [sum(weight[w] for w in terms) for terms in words]
    houses = [analytics.publisher(article.source) for article in articles]
    groups: list[list[int]] = []
    home: dict[int, int] = {}           # la place d'une dépêche -> le numéro de son groupe
    index: dict[str, list[int]] = {}    # un mot -> les dépêches déjà rangées qui le contiennent : on ne compare que celles-là
    for place, terms in enumerate(words):
        best, score = None, 0.0
        for other, common in Counter(o for word in terms for o in index.get(word, ())).items():
            if common < 2 or abs(articles[other].published - articles[place].published) > timedelta(hours=STORY_HOURS):
                continue
            shared = terms & words[other]
            both = sum(weight[w] for w in shared)
            alike = both / ((total[place] + total[other] - both) or 1)
            needed = ALIKE_RARE if common >= 3 and all(seen[w] <= RARE for w in shared) else ALIKE
            if houses[place] == houses[other]:
                needed = ALIKE_SAME_MEDIA
            elif groups[home[other]][0] != other:
                needed = max(needed, ALIKE_MEMBER)
            if alike >= needed and alike > score:
                best, score = home[other], alike
        if best is None:
            best = len(groups)
            groups.append([])
        groups[best].append(place)
        home[place] = best
        for word in terms:
            index.setdefault(word, []).append(place)
    return [(articles[members[0]], [articles[n] for n in members[1:]]) for members in groups]


def in_french(story: tuple[Article, list[Article]]) -> tuple[Article, list[Article]]:
    """La même histoire, présentée par sa version française s'il y en a une."""
    head, others = story
    if head.source in FRENCH_SOURCES:
        return story
    french = next((a for a in others if a.source in FRENCH_SOURCES), None)
    return (french, [head] + [a for a in others if a is not french]) if french else story


def echoes(head: Article, others: list[Article]) -> list[str]:
    """Les autres médias qui racontent la même histoire, une fois chacun."""
    names = {analytics.publisher(a.source): a.source for a in reversed(others)}
    names.pop(analytics.publisher(head.source), None)
    return sorted(names.values())


# Un conseil pratique ou une leçon : utile dans le fil, mais ce n'est pas une nouvelle
_GUIDE = re.compile(r"/votre-(?:argent|retraite|carriere)/|/argent-et-placements/|/personal-finance/|/conseils/|/expertise/|/advice/|/actu-conseils/", re.IGNORECASE)
_GUIDE_TITLE = re.compile(r"^(?:comment|pourquoi|démystifier|acheter|faut-il|peut-on|how to|why|what)\b|\bfaut-il\b|\bcomment (?:investir|choisir)|"
                          r"\b(?:reasons|tips|ways)\b|\bthe year in\b|\btop \d+\b|best-performing|^voici|\?$|\bon a (?:visité|testé|goûté|suivi)\b|\bla chronique d|^les \d+ |^the \d+ ", re.IGNORECASE)

FRONT = 3   # il faut au moins cette note (substance) pour entrer à la une


def front_rank(stories: list[tuple[Article, list[Article]]], now) -> list[tuple[Article, list[Article]]]:
    """Les histoires dignes de la une, la plus importante d'abord : celles que plusieurs médias reprennent, de vrais sujets
    d'économie, récents, sur un grand rendez-vous ou une entreprise suivie. Quatre heures de plus coûtent un point : une grosse histoire du matin tient jusqu'au soir."""
    def note(story):
        head, others = story
        guide = bool(_GUIDE.search(head.url) or _GUIDE_TITLE.search(head.title))
        return 3 * min(len(echoes(head, others)), 4) + min(substance(head), 8) + 2 * analytics.weighty(head) - 4 * guide - (now - head.published).total_seconds() / 14400
    worthy = [s for s in stories if substance(s[0]) >= FRONT or len(echoes(*s)) >= 1 and substance(s[0]) >= 2]
    return sorted(worthy, key=note, reverse=True)
