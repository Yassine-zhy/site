"""Rassemble les articles de toutes les sources en un seul fil propre."""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

import requests

from core.analytics import detect_companies
from core.classifier import category_scores, classify
from core.config import FINNHUB_CATEGORIES, FRENCH_SOURCES, RSS_FEEDS
from core.models import Article
from core.relevance import off_topic
from core.sources import (
    SourceError,
    describe_error,
    fetch_alphavantage_news,
    fetch_finnhub_news,
    fetch_marketaux_news,
    fetch_finnhub_company_news,
    fetch_newsapi_headlines,
    fetch_rss,
    fetch_yahoo_ticker_news,
)
from core.filters import matches_query

WORKERS = 12  # requêtes en parallèle (une quarantaine de flux)

# Une « tâche » = (nom affiché, fonction à appeler, arguments de la fonction)
Task = tuple[str, Callable[..., list[Article]], tuple]


# Les avis automatiques qui n'apprennent rien à un lecteur (dividendes de fonds, achats d'élus publiés à la chaîne) : ils
# arrivent par rafales et repoussaient les vraies nouvelles (étape 67)
ROUTINE = re.compile(r"\b(ETF|ETN|Fund|Trust|Portfolio)\b.*\bdeclares\b.*\b(dividend|distribution)s?\b|\bstock trades? reported by\b"
                     r"|^(?:Le titre|L.action) .{1,40} atteint un (?:plus|nouveau|sommet).*52 semaines|\bstock (?:hits|reaches) .{0,20}\b52[ -]week (?:low|high)\b",
                     re.IGNORECASE)


# Un dirigeant vend ou achète pour tel montant d'actions de sa société : une dépêche automatique par déclaration, par
# dizaines le soir. Gardée seulement pour une grande entreprise (le patron de Nvidia qui vend, c'est une nouvelle).
INSIDER = re.compile(r"\b(?:vend|cède|achète|acquiert)\b.*(?:\bactions?\b.*\d\s?(?:M|million|millions)?\s?[$€]|\d\s?(?:M|million|millions)?\s?[$€].*\bactions?\b)"
                     r"|\b(?:sells?|buys?|sold|bought|acquires?|purchases?)\b.*\$\s?[\d.,]+\s?(?:k|m|million)?\b.*\b(?:stock|shares)$", re.IGNORECASE)


def is_noise(article: Article) -> bool:
    """Un avis automatique, sans intérêt pour un lecteur."""
    return bool(ROUTINE.search(article.title)) or bool(INSIDER.search(article.title)) and not detect_companies(article)


def deduplicate(articles: list[Article]) -> list[Article]:
    """Supprime les doublons (même URL ou même titre), en gardant la première occurrence."""
    seen_urls: set[str] = set()
    seen_titles: set[str] = set()
    unique = []
    for article in articles:
        title_key = article.title.lower().strip()
        if article.url in seen_urls or title_key in seen_titles:
            continue
        seen_urls.add(article.url)
        seen_titles.add(title_key)
        unique.append(article)
    return unique


def build_tasks(keys: dict[str, str | None]) -> list[Task]:
    """La liste des sources à interroger : tous les flux RSS, plus chaque API dont on a la clé."""
    tasks: list[Task] = [(feed["name"], fetch_rss, (feed,)) for feed in RSS_FEEDS]
    if key := keys.get("FINNHUB_API_KEY"):
        tasks += [(f"Finnhub · {category}", fetch_finnhub_news, (key, category)) for category in FINNHUB_CATEGORIES]
    if key := keys.get("NEWSAPI_API_KEY"):
        tasks.append(("NewsAPI", fetch_newsapi_headlines, (key,)))
    if key := keys.get("MARKETAUX_API_KEY"):
        tasks.append(("Marketaux", fetch_marketaux_news, (key,)))
    if key := keys.get("ALPHAVANTAGE_API_KEY"):
        tasks.append(("Alpha Vantage", fetch_alphavantage_news, (key,)))
    return tasks


def _run(task: Task) -> tuple[list[Article], str | None]:
    """Exécute une tâche et renvoie (articles, message d'erreur ou None)."""
    name, function, args = task
    try:
        return function(*args), None
    except Exception as exc:
        # Une source en panne ne doit pas faire tomber toute l'application : un flux mal formé ne doit pas
        # faire tomber les autres (réseau, SourceError, JSON invalide, erreur d'analyse…).
        return [], f"{name} : {describe_error(exc)}"


def run_tasks(tasks: list[Task]) -> tuple[list[Article], list[str]]:
    """Lance toutes les tâches **en parallèle**, puis classe, dédoublonne et trie les articles."""
    # Chaque requête passe l'essentiel de son temps à attendre le réseau : en lancer 12 à la fois
    # divise le temps total par ~12, sans effort pour le processeur.
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        results = list(pool.map(_run, tasks))

    articles = [article for found, _ in results for article in found if not is_noise(article) and not off_topic(article)]
    errors = [error for _, error in results if error]

    for article in articles:
        article.category = classify(article)
        # Ajoute les grandes entreprises reconnues dans le texte aux tickers fournis par la source
        article.tickers = list(dict.fromkeys(article.tickers + detect_companies(article)))
        # « Macro » par défaut (le flux « Économie » d'un journal), sans un mot de macro, sur une entreprise connue : c'est d'elle qu'on parle
        if article.category == "macro" and article.tickers and not category_scores(article.title)["macro"]:
            article.category = "entreprises"

    articles = deduplicate(articles)
    articles.sort(key=lambda article: article.published, reverse=True)
    return articles, errors


def collect_articles(keys: dict[str, str | None] | None = None) -> tuple[list[Article], list[str]]:
    """Interroge toutes les sources disponibles et renvoie (articles du plus récent au plus ancien, erreurs)."""
    return run_tasks(build_tasks(keys or {}))


def collect_followed(
    follows: list[dict], keys: dict[str, str | None], base: list[Article]
) -> tuple[dict[tuple[str, str], list[Article]], list[str]]:
    """Le fil dédié de chaque suivi : {(kind, value): articles}, plus les erreurs.

    - entreprise : flux Yahoo de l'entreprise, Finnhub si la clé existe (actions américaines seulement
      en offre gratuite), et les articles du fil principal qui la citent ;
    - thème : articles du fil principal qui contiennent le mot-clé, et recherche NewsAPI si la clé existe.
    """
    tasks: list[Task] = []
    owners: list[tuple[str, str]] = []  # owners[i] = le suivi auquel appartient tasks[i]
    for follow in follows:
        owner = (follow["kind"], follow["value"])
        if follow["kind"] == "company":
            tasks.append((f"Yahoo · {follow['label']}", fetch_yahoo_ticker_news, (follow["value"],)))
            owners.append(owner)
            if (key := keys.get("FINNHUB_API_KEY")) and "." not in follow["value"]:
                tasks.append((f"Finnhub · {follow['label']}", fetch_finnhub_company_news, (key, follow["value"])))
                owners.append(owner)
        elif key := keys.get("NEWSAPI_API_KEY"):
            tasks.append((f"NewsAPI · {follow['label']}", fetch_newsapi_headlines, (key, follow["value"])))
            owners.append(owner)

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        results = list(pool.map(_run, tasks))

    feeds: dict[tuple[str, str], list[Article]] = {(f["kind"], f["value"]): [] for f in follows}
    errors = []
    for owner, (found, error) in zip(owners, results):
        feeds[owner].extend(found)
        if error:
            errors.append(error)

    for follow in follows:
        owner = (follow["kind"], follow["value"])
        if follow["kind"] == "company":
            symbol = follow["value"]
            mentioned = [a for a in base if symbol in a.tickers or matches_query(a, follow["label"])]
        else:
            mentioned = [a for a in base if matches_query(a, follow["value"])]
        found = feeds[owner] + mentioned
        for article in found:
            article.category = classify(article)
        found = deduplicate(found)
        found.sort(key=lambda article: article.published, reverse=True)
        feeds[owner] = found
    return feeds, errors


def filter_region(articles: list[Article], region: str | None) -> list[Article]:
    """Garde les articles d'une région (« fr », « ca », « monde ») ; None ou « tout » : tous."""
    if not region or region == "tout":
        return articles
    return [article for article in articles if article.region == region]


def only_french(articles: list[Article]) -> list[Article]:
    """Les articles des sources qui écrivent en français."""
    return [article for article in articles if article.source in FRENCH_SOURCES]
