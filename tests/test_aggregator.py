"""Le tri du fil par langue."""

from datetime import datetime, timezone

from core.aggregator import only_french
from core.config import FRENCH_SOURCES, RSS_FEEDS
from core.models import Article


def test_depeches_en_francais_d_apres_la_source():
    """La région ne dit pas la langue : la BCE écrit en anglais, La Presse en français (étape 67)."""
    names = {feed["name"] for feed in RSS_FEEDS}
    assert FRENCH_SOURCES <= names   # une source renommée sortirait du filtre sans bruit
    now = datetime.now(timezone.utc)
    kept = only_french([Article(title=n, url=f"https://x.fr/{i}", source=n, published=now)
                        for i, n in enumerate(["BCE", "La Presse Affaires", "CNBC Marchés", "BFM Bourse", "Financial Post"])])
    assert [a.source for a in kept] == ["La Presse Affaires", "BFM Bourse"]
