"""Outils partagés par les tests (« fixtures » pytest)."""

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from core import storage
from core.models import Article

FIXTURES = Path(__file__).parent / "fixtures"


# Adresse d'une base PostgreSQL de test (vide = les tests PostgreSQL sont sautés). Exemple :
#   FINVEILLE_TEST_DATABASE_URL=postgresql://finveille:finveille@localhost:5432/finveille_test pytest
TEST_DATABASE_URL = os.environ.get("FINVEILLE_TEST_DATABASE_URL", "")


@pytest.fixture(autouse=True)
def no_favicon_network(monkeypatch):
    """Les logos des sources sont téléchargés par le serveur (ui._download_favicon) : jamais pendant les tests."""
    def refuse(domain):
        raise OSError("pas de réseau pendant les tests")

    monkeypatch.setattr("ui._download_favicon", refuse)
    monkeypatch.setattr("ui.FAVICON_DIR", None)  # les logos restent en `data:` : aucun fichier écrit pendant les tests


@pytest.fixture(autouse=True)
def no_realtime_network(monkeypatch):
    """Coinbase, Binance et Finnhub (core/realtime.py) ne sont jamais appelés pendant les tests, même sur une machine
    qui a une clé FINNHUB_API_KEY : sans `get` donné, leurs requêtes échouent aussitôt."""
    def refuse(*args, **kwargs):
        raise OSError("pas de réseau pendant les tests")

    monkeypatch.setattr("core.realtime._http_get", refuse)


@pytest.fixture(autouse=True)
def no_yahoo_pause():
    """Une pause 429 de Yahoo (core.market) ne passe jamais d'un test à l'autre."""
    from core import market

    market._yahoo_pause["until"] = 0.0
    yield
    market._yahoo_pause["until"] = 0.0


@pytest.fixture(autouse=True)
def no_public_pages_dir(monkeypatch):
    """Les pages publiques s'écrivent dans le dossier static/ du paquet streamlit : jamais pendant les tests."""
    monkeypatch.setattr("public_pages.OUT_DIR", None)


@pytest.fixture(autouse=True)
def no_newsletter_thread(monkeypatch):
    """Le fil qui envoie le brief du matin (newsletter.start) ne tourne jamais pendant les tests."""
    monkeypatch.setattr("newsletter.ENABLED", False)


@pytest.fixture(autouse=True)
def fresh_articles(monkeypatch):
    """Les dépêches gardées en mémoire (ui.ARTICLES) repartent de zéro à chaque test, sans fil d'arrière-plan."""
    import ui
    from core import capacity

    monkeypatch.setattr(ui, "ARTICLES", capacity.Memory(max_entries=4, ttl=7 * 86400))
    monkeypatch.setattr(ui, "_articles_warmer", lambda: None)
    monkeypatch.setattr(ui, "_warmers", lambda: None)  # ni le rechargement continu (étape 64)
    monkeypatch.setitem(ui.LIVE, "on", False)


@pytest.fixture
def db(tmp_path, monkeypatch):
    """Une base SQLite neuve et temporaire pour chaque test : on ne touche jamais à tes vraies données."""
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(storage, "DATABASE_URL", "")
    storage.init_db()
    return storage


def empty_postgres(monkeypatch):
    """Configure la base PostgreSQL de test et la vide (on supprime les tables, init_db les recrée)."""
    monkeypatch.setattr(storage, "DATABASE_URL", TEST_DATABASE_URL)
    monkeypatch.setattr(storage, "_ready", set())
    with storage.connect() as conn:
        for table in storage.ALL_TABLES:
            conn.execute(f"DROP TABLE IF EXISTS {table}")
    storage.init_db()
    return storage


@pytest.fixture(params=["sqlite", "postgres"])
def store(request, tmp_path, monkeypatch):
    """La même base de test, avec SQLite puis avec PostgreSQL : chaque test de stockage s'exécute deux fois."""
    if request.param == "sqlite":
        return request.getfixturevalue("db")
    if not TEST_DATABASE_URL:
        pytest.skip("FINVEILLE_TEST_DATABASE_URL non défini : pas de base PostgreSQL de test")
    return empty_postgres(monkeypatch)


def make_article(title="Titre", summary="", source="Test", category="marches", url=None, hours_ago=1, **extra):
    """Fabrique un article de test en une ligne."""
    published = datetime.now(timezone.utc).replace(microsecond=0) - timedelta(hours=hours_ago)
    return Article(title=title, url=url or f"https://example.com/{abs(hash(title))}", source=source,
                   published=published, summary=summary, category=category, **extra)
