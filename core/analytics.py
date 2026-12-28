"""Statistiques sur le flux d'actualité : entreprises citées, tonalité, volume par heure."""

from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timedelta, timezone

from core.config import COMPANIES
from core.filters import normalize
from core.models import Article

_COMPANY_PATTERNS = {
    ticker: re.compile(r"\b(" + "|".join(re.escape(word) for word in words) + r")\b")
    for ticker, (_, _, words) in COMPANIES.items()
}

# Petit lexique de tonalité financière (inspiré du dictionnaire de Loughran et McDonald, 2011),
# en anglais et en français, sans accents. Volontairement simple : voir les limites dans le guide.
_POSITIVE = {
    "gain", "gains", "surge", "surges", "soar", "soars", "rally", "rallies", "rebound", "record", "beat", "beats",
    "growth", "rise", "rises", "jump", "jumps", "climb", "climbs", "upgrade", "profit", "profits", "strong",
    "optimism", "boost", "boosts", "hausse", "rebond", "rebondit", "progresse", "bondit", "grimpe", "benefice",
    "croissance", "succes", "envolee", "solide",
}
_NEGATIVE = {
    "fall", "falls", "drop", "drops", "plunge", "plunges", "slump", "slumps", "loss", "losses", "decline",
    "declines", "miss", "misses", "downgrade", "fear", "fears", "recession", "crash", "layoffs", "warning",
    "risk", "risks", "slide", "slides", "tumble", "tumbles", "weak", "crisis", "baisse", "chute", "recule",
    "perte", "pertes", "crise", "inquietude", "licenciements", "effondrement", "menace", "degringole",
}
_WORD_RE = re.compile(r"[a-z]+")


def detect_companies(article: Article) -> list[str]:
    """Tickers des grandes entreprises citées dans le titre ou le résumé."""
    text = normalize(f"{article.title} {article.summary}")
    return [ticker for ticker, pattern in _COMPANY_PATTERNS.items() if pattern.search(text)]


def lexicon_sentiment(text: str) -> float | None:
    """Tonalité de -1 (négative) à +1 (positive) ; None si aucun mot du lexique n'apparaît."""
    words = _WORD_RE.findall(normalize(text))
    positive = sum(word in _POSITIVE for word in words)
    negative = sum(word in _NEGATIVE for word in words)
    if positive + negative == 0:
        return None
    return (positive - negative) / (positive + negative)


def article_sentiment(article: Article) -> float | None:
    """Le sentiment fourni par l'API s'il existe, sinon celui du lexique."""
    if article.sentiment is not None:
        return article.sentiment
    return lexicon_sentiment(f"{article.title} {article.summary}")


def company_mentions(articles: list[Article]) -> Counter:
    """Nombre d'articles qui citent chaque entreprise connue."""
    counts: Counter = Counter()
    for article in articles:
        counts.update(set(article.tickers) & set(COMPANIES))  # set() : une entreprise compte une fois par article
    return counts


def hourly_volume(articles: list[Article], hours: int = 24, now: datetime | None = None) -> list[dict]:
    """Nombre de dépêches par heure et par catégorie sur les N dernières heures (pour un graphique)."""
    now = (now or datetime.now(timezone.utc)).replace(minute=0, second=0, microsecond=0)
    start = now - timedelta(hours=hours - 1)
    counts = Counter(
        (article.published.replace(minute=0, second=0, microsecond=0), article.category)
        for article in articles
        if start <= article.published < now + timedelta(hours=1)
    )
    categories = sorted({category for _, category in counts} | {article.category for article in articles})
    return [
        {"heure": start + timedelta(hours=h), "categorie": category, "depeches": counts[(start + timedelta(hours=h), category)]}
        for h in range(hours)
        for category in categories
    ]


# --- Sujets qui montent et histoire la plus reprise ---------------------------------------------
# Mots trop généraux pour faire un « sujet » (en plus des mots vides du résumé)
_NEWS_WORDS = {
    "says", "said", "stock", "stocks", "market", "markets", "today", "new", "after", "amid", "here", "what", "why",
    "how", "could", "will", "year", "years", "week", "first", "more", "most", "over", "into", "than", "about",
    "just", "best", "buy", "should", "your", "they", "their", "this", "that", "with", "from", "biggest", "moves",
    "selon", "apres", "plus", "pour", "dans", "avec", "sont", "cette", "comme", "fait", "face", "contre", "entre",
    "share", "shares", "price", "prices", "report", "reports", "update", "news", "live", "time", "back", "makes",
    "million", "millions", "billion", "billions", "trillion", "milliards", "one", "two", "three", "four", "five",
    "ten", "deux", "trois", "percent", "points", "rules", "deal", "company", "companies", "group", "inc", "corp",
    "dollar", "dollars", "euros", "now", "next", "big", "top", "need", "know", "look", "high", "low",
    "these", "those", "some", "many", "much", "every", "still", "encore", "tout", "tous", "aussi",
    # les mots de remplissage des titres français (plus nombreux depuis l'étape 38) : « ans » n'est pas un sujet
    "ans", "mois", "jour", "jours", "semaine", "semaines", "annee", "annees", "fois", "chez", "sans", "sous", "vers",
    "leur", "leurs", "mais", "quand", "comment", "pourquoi", "nouveau", "nouvelle", "nouveaux", "nouvelles",
    "milliard", "euro", "plusieurs", "toujours", "deja", "veut", "peut", "doit", "faut", "etre", "avoir", "voici",
    # étape 64 : des mots vides ou trop vagues vus dans les tendances
    "grand", "grande", "grands", "grandes", "petit", "petite", "marche", "marches", "bourse", "hausse", "baisse",
    "janvier", "fevrier", "mars", "avril", "juin", "juillet", "aout", "septembre", "octobre", "novembre", "decembre",
    "january", "february", "march", "april", "june", "july", "august", "september", "october", "november", "december",
    "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche", "monday", "tuesday", "wednesday",
    "thursday", "friday", "saturday", "sunday", "plans", "plan", "chip", "sees", "set", "get", "gets", "open",
    "court", "courte", "trimestre", "quarter", "premier", "premiere",
    # étape 66 : vus dans « Les sujets qui montent »
    "prix", "close", "closes", "higher", "lower", "canadian", "livret", "declares", "rises", "falls", "gains", "drops", "valeur",
    # étape 67 : des adverbes et des mots de communiqué, jamais un sujet à eux seuls
    "ahead", "etf", "etfs", "dividend", "dividends", "dividende", "dividendes", "fund", "funds", "announces", "announce", "declared",
    "distribution", "distributions", "monthly", "quarterly", "results", "resultats", "earnings", "outcome", "structured", "launches",
    "investors", "investor", "analyst", "analysts", "forecast", "outlook", "surge", "surges", "jump", "jumps", "slips", "slump",
    "record", "since", "reuters", "bloomberg", "agence", "before", "during", "while", "without", "despite", "against", "between", "across", "under", "near", "holiday",
    # étape 70 : les verbes des titres français, collés à un nom (« Rogers signale »)
    "signale", "annonce", "annoncent", "lance", "lancent", "confirme", "promet", "alerte", "affiche", "rejette", "predit", "ordonne", "veulent", "vise", "visee", "visees", "vises",
}


# Les noms communs qui font un vrai sujet (écrits comme normalize() les rend : sans majuscule ni accent)
ECONOMY = frozenset("""
    inflation recession croissance growth budget deficit dette debt impots tax taxes tarifs tariff tariffs douane droits
    chomage emploi jobs unemployment salaires wages taux rates obligations bonds treasury yields
    petrole oil gaz gas essence electricite energie energy nucleaire nuclear uranium or gold argent silver cuivre copper lithium ble wheat
    cacao cocoa cafe coffee immobilier housing mortgage loyers rent banques banks assurance insurance epargne retraite retraites pensions
    crypto bitcoin ether ethereum stablecoin stablecoins blockchain tokenisation chips semiconductors semi-conducteurs puces
    intelligence robots automobile autos aviation defense luxe luxury retail pharma ipo fusion merger mergers acquisition greve strike
    sanctions elections shutdown consommation spending exportations exports importations imports productivite faillite bankruptcy
""".split())


def title_terms(title: str) -> set[str]:
    """Mots significatifs d'un titre (et paires de mots consécutifs) : « fed », « rate cut », « nvidia »…"""
    from core.summarizer import STOPWORDS  # import local : évite une dépendance circulaire au chargement

    text = re.sub(r"\b(?:[cdjlmnst]|qu)'", "", normalize(title).replace("’", "'"))  # « l'inflation » → « inflation »
    words = [w for w in (word.strip("'&-").removesuffix("'s") for word in re.findall(r"[a-z][a-z0-9'&-]+", text))
             if w not in STOPWORDS and w not in _NEWS_WORDS and len(w) > 2]
    return set(words) | {f"{a} {b}" for a, b in zip(words, words[1:])}


def rising_topics(articles: list[Article], now: datetime | None = None, recent_hours: int = 24,
                  top: int = 8, minimum: int = 3) -> list[tuple[str, int, int]]:
    """Les sujets dont on parle beaucoup plus ces dernières heures qu'avant.

    Pour chaque terme : nombre de dépêches récentes qui le contiennent, comparé à ce qu'on attendrait d'après les
    dépêches plus anciennes (à volume égal). On garde les plus fortes « surprises ». Un sujet est repris par au moins deux
    médias : une série de communiqués du même émetteur n'en est pas un, ni le nom d'un média.
    Renvoie [(terme, dépêches récentes, dépêches plus anciennes), …].
    """
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=recent_hours)
    fresh = [a for a in articles if a.published >= cutoff]
    recent = [title_terms(a.title) for a in fresh]
    older = [title_terms(a.title) for a in articles if a.published < cutoff]
    if not recent:
        return []
    recent_counts = Counter(term for terms in recent for term in terms)
    older_counts = Counter(term for terms in older for term in terms)
    media: dict[str, set[str]] = {}
    for article, terms in zip(fresh, recent):
        for term in terms:
            media.setdefault(term, set()).add(article.source)
    names = {word for a in articles for word in (normalize(a.source), *normalize(a.source).split()) if len(word) > 3}
    several = len({a.source for a in fresh}) > 1
    ratio = len(recent) / max(len(older), 1)

    scored = []
    for term, count in recent_counts.items():
        if count < minimum or term in names or several and len(media[term]) < 2:
            continue
        surprise = count - older_counts[term] * ratio  # au-delà de ce qu'on attendait
        if surprise > 0:
            scored.append((surprise, term, count, older_counts[term]))
    # Du plus surprenant au moins surprenant ; à égalité, une paire de mots (plus précise) passe avant un mot seul.
    scored.sort(key=lambda item: (item[0], " " in item[1], item[2]), reverse=True)

    # Une paire de mots (« rate cut ») remplace les mots seuls qu'elle contient, pour éviter les doublons.
    chosen: list[tuple[str, int, int]] = []
    titles = [a.title for a in fresh]
    for _, term, count, before in scored:
        if not is_subject(term, titles):
            continue
        if any(term in other or other in term for other, _, _ in chosen):
            continue
        chosen.append((term, count, before))
        if len(chosen) == top:
            break
    spelled = [(original_spelling(term, titles), count, before) for term, count, before in chosen]
    return [(name[:1].upper() + name[1:] if name.islower() else name, count, before) for name, count, before in spelled]


def distinct_topics(articles: list[Article], now: datetime, top: int = 8, minimum: int = 3) -> list[tuple[str, int, int]]:
    """Les sujets qui montent, une fois par histoire : « Alpine », « A390 » et « Renault » viennent des mêmes dépêches, un seul reste."""
    found = [topic for topic in rising_topics(articles, now=now, top=4 * top, minimum=minimum) if topic[1] >= topic[2]]
    found.sort(key=lambda topic: (-topic[1], any(c.isdigit() for c in topic[0])))   # à égalité, un nom avant un numéro de modèle
    titles = [normalize(a.title) for a in articles if a.published >= now - timedelta(hours=24)]
    told: list[set[int]] = []
    kept = []
    for topic in found:
        name = [w for w in normalize(topic[0]).split() if len(w) > 2]
        about = {n for n, title in enumerate(titles) if all(w in title for w in name)}
        if any(len(about & other) >= 0.6 * (min(len(about), len(other)) or 1) for other in told):
            continue
        told.append(about)
        kept.append(topic)
    return kept[:top]


def _forms(term: str, titles: list[str]) -> Counter:
    """Les écritures d'un terme dans les titres. Les petits mots sautés entre deux mots reviennent (« Bank of Canada »).

    normalize() ne change pas la longueur d'un texte latin (« é » devient « e ») : la position du terme dans le
    titre normalisé est donc aussi sa position dans le titre d'origine.
    """
    pattern = re.compile(r"(?<![a-z0-9])" + r"\W+(?:\w{1,3}\W+){0,2}?".join(map(re.escape, term.split())) + r"(?![a-z0-9])")
    forms: Counter = Counter()
    for title in titles:
        plain = normalize(title)
        found = pattern.search(plain) if len(plain) == len(title) else None   # « … » devient « ... » : les places ne correspondent plus
        if found:
            forms[title[found.start():found.end()]] += 1
    return forms


def original_spelling(term: str, titles: list[str]) -> str:
    """Retrouve l'écriture la plus fréquente d'un terme dans les titres (« spacex » -> « SpaceX »)."""
    forms = _forms(term, titles)
    return forms.most_common(1)[0][0] if forms else term


# Des morceaux de noms de sociétés (« Suncor Energy ») ou des mots passe-partout : seuls, ils ne disent rien
VAGUE = frozenset("energy growth group groupe holdings capital resources ressources financial partners global international".split())


def is_subject(term: str, titles: list[str]) -> bool:
    """Un mot seul est un sujet s'il parle d'économie (ECONOMY) ou si c'est un nom propre, toujours écrit avec une majuscule :
    « Anthropic » oui, « grâce » ou « groupe » non."""
    if term in VAGUE:
        return False
    return " " in term or term in ECONOMY or not any(form[:1].islower() for form in _forms(term, titles))


def same_story(a: Article, b: Article) -> bool:
    """Deux dépêches qui se répètent, pour une même rangée de la une : la même photo, ou au moins deux mots forts communs
    dans leurs titres (« Bank of Canada… consensus » et « Banque du Canada… consensus »)."""
    if a.image and a.image == b.image:
        return True
    first, second = ({t for t in title_terms(x.title) if " " not in t and len(t) > 3} for x in (a, b))
    return len(first & second) >= 2


# Les éditions d'un même éditeur ne comptent que pour une source : Investing.com qui traduit Investing.com ne confirme rien
PUBLISHERS = ("investing.com", "cnbc", "le figaro", "bfm", "la presse")

# Les grands rendez-vous de l'économie, en français et en anglais : à reprises égales, ils passent avant un communiqué
EVENTS = {
    "Banque du Canada": r"banque du canada|bank of canada|\bboc\b",
    "Fed": r"\bfed\b|federal reserve|réserve fédérale|\bfomc\b",
    "BCE": r"\bbce\b|\becb\b|banque centrale européenne|european central bank",
    "Banque d'Angleterre": r"banque d.angleterre|bank of england|\bboe\b",
    "Banque du Japon": r"banque du japon|bank of japan|\bboj\b",
    "Inflation": r"\binflation\b|\bcpi\b|\bipc\b|\bpce\b",
    "PIB": r"\bpib\b|\bgdp\b",
    "Emploi": r"chômage|unemployment|jobless|payrolls",
    "Wall Street": r"wall street|s&p 500|\bnasdaq\b(?! (?:notice|listing|minimum|compliance|delisting))|dow jones",
    "CAC 40": r"\bcac ?40\b|bourse de paris",
    "Pétrole": r"\bpétrole\b|\bopep\b|\bopec\b|\boil prices?\b|\bcrude\b|\bbrent\b",
}
_EVENTS = {name: re.compile(pattern, re.IGNORECASE) for name, pattern in EVENTS.items()}


def publisher(source: str) -> str:
    """L'éditeur derrière une source : « Investing.com France » et « Investing.com » sont le même."""
    name = source.lower()
    return next((house for house in PUBLISHERS if name.startswith(house)), name)


def events(title: str) -> set[str]:
    """Les grands rendez-vous dont parle un titre, le même nom en français et en anglais."""
    return {name for name, pattern in _EVENTS.items() if pattern.search(title)}


def weighty(article: Article) -> bool:
    """Un titre sur un grand rendez-vous de l'économie, ou une dépêche sur une entreprise suivie."""
    return bool(events(article.title) or detect_companies(article))


def most_covered(articles: list[Article], pool: list[Article] | None = None) -> list[tuple[Article, int]]:
    """Classe les articles selon le nombre d'AUTRES éditeurs qui racontent la même histoire (cherchés dans `pool`, sinon
    dans `articles`). À reprises égales : un grand rendez-vous ou une entreprise suivie d'abord, puis le plus récent.

    Deux titres « racontent la même histoire » s'ils partagent au moins 30 % de leurs mots significatifs
    (indice de Jaccard : taille de l'intersection ÷ taille de l'union).
    """
    def words(article: Article) -> set[str]:
        return {t for t in title_terms(article.title) if " " not in t}

    others = [(publisher(other.source), words(other)) for other in (articles if pool is None else pool)]
    ranked = []
    for article in articles:
        house, terms = publisher(article.source), words(article)
        echoes = {other for other, theirs in others
                  if other != house and terms and theirs and len(terms & theirs) / len(terms | theirs) >= 0.3}
        ranked.append((article, len(echoes)))
    ranked.sort(key=lambda item: (item[1], weighty(item[0]), item[0].published), reverse=True)
    return ranked
