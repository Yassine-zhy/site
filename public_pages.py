"""Publication des pages HTML statiques (glossaire, simulateurs, bourses africaines, résumé du jour) pour Google.

Streamlit sert tout fichier posé dans le dossier `static/` de son paquet à la racine du site (static/bourse/x.html →
https://finveille.com/bourse/x.html). `core/pages.py` fabrique le HTML ; ce module l'écrit, à la construction de l'image
(deploy/brand_index.py : glossaire et simulateurs) et pendant que le site tourne (fil lancé par `start()`).

Tout ce que `refresh()` utilise est déjà en mémoire (dépêches, cours), sauf les bourses africaines, qu'il va chercher
lui-même s'il le faut : le fil ne coûte aucun appel réseau de plus.
"""

from __future__ import annotations

import os
import re
import tempfile
import threading
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import streamlit as st

from core import pages, storage
from core.glossary import GLOSSARY, SECTIONS, term_of_the_day

try:
    from deploy.brand_index import PAGES as APP_PAGES  # les pages de l'application, pour le plan du site
except ImportError:  # dossier deploy/ absent de l'installation : le plan du site n'aura que les pages générées
    APP_PAGES = [("", "Le fil", "")]

# le dossier que Streamlit sert à la racine du site (les tests le remplacent)
OUT_DIR: Path | None = Path(st.__file__).resolve().parent / "static"

PARIS = ZoneInfo("Europe/Paris")
GENERATED = ("bourse", "glossaire", "resume", "simulateur")  # les dossiers de pages générées sous OUT_DIR
EVERY = 30 * 60  # le fil recommence toutes les 30 minutes
FIRST_DELAY = 20  # secondes d'attente avant le premier passage : le temps que les données arrivent
DAILY_FILE = re.compile(r"(\d{4}-\d{2}-\d{2})\.html")


def write(path: str, html: str) -> Path | None:
    """Écrit `html` sous OUT_DIR (sous-dossiers créés), de façon atomique. Refuse un chemin absolu ou avec « .. »."""
    if os.path.isabs(path) or path.startswith(("/", "\\")) or ".." in Path(path.replace("\\", "/")).parts or not path:
        raise ValueError(f"chemin refusé : {path!r}")
    if OUT_DIR is None:
        return None
    target = OUT_DIR / path
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=".tmp-", suffix=".part")
    except PermissionError:  # dossier non inscriptible (sitemap.xml à la racine) : on réécrit le fichier lui-même
        target.write_text(html, encoding="utf-8")
        return target
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(html)
        os.chmod(tmp, 0o644)  # lisible par le serveur web, quel que soit l'utilisateur qui écrit
        os.replace(tmp, target)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return target


def publish_glossary() -> list[str]:
    """Une page par terme du glossaire, plus l'index : la liste des chemins écrits."""
    written = []
    for term, (section, definition) in GLOSSARY.items():
        related = [other for other, (sec, _) in GLOSSARY.items() if sec == section and other != term][:10]
        path, html = pages.glossary_page(term, section, definition, related)
        write(path, html)
        written.append(path)
    path, html = pages.glossary_index(GLOSSARY, SECTIONS)
    write(path, html)
    return [*written, path]


def publish_simulators() -> list[str]:
    """Les cinq simulateurs et la page qui les réunit : la liste des chemins écrits."""
    written = []
    for path, html in pages.simulator_pages():
        write(path, html)
        written.append(path)
    return written


def _closes(symbol: str) -> list[tuple[str, float]] | None:
    """Les clôtures enregistrées en base pour les places qui ne donnent que la dernière séance, ou None."""
    if ":" not in symbol:
        return None
    try:
        return storage.closes(symbol) or None
    except Exception:
        return None


def publish_africa(indices: list, stocks: list, day: date) -> list[str]:
    """Le hub, une page par place et une page par valeur (indices compris) : la liste des chemins écrits."""
    if not indices and not stocks:
        return []
    written: list[str] = []

    def emit(path: str, html: str) -> None:
        if path not in written:  # deux valeurs de même nom sur la même place : la première garde la page
            write(path, html)
            written.append(path)

    emit(*pages.africa_hub(indices, stocks, day))
    for key, *_ in pages.EXCHANGES:
        ex = pages.exchange_by_key(key)
        if any(ex[3](q.symbol) for q in [*indices, *stocks]):
            emit(*pages.exchange_page(key, indices, stocks, day))
    for quotes, is_index in ((indices, True), (stocks, False)):
        for q in quotes:
            peers = [p for p in stocks if p.group == q.group and p.symbol != q.symbol][:12]
            emit(*pages.stock_page(q, peers, day, _closes(q.symbol), index=is_index))
    return written


def _disk_days() -> set[date]:
    """Les jours dont le résumé est déjà sur le disque (resume/AAAA-MM-JJ.html)."""
    folder = OUT_DIR / "resume" if OUT_DIR else None
    if folder is None or not folder.is_dir():
        return set()
    days = set()
    for file in folder.iterdir():
        if match := DAILY_FILE.fullmatch(file.name):
            try:
                days.add(date.fromisoformat(match.group(1)))
            except ValueError:
                pass
    return days


def _stored() -> list[tuple[str, str, str]]:
    """Les résumés enregistrés en base ; une base en panne ne doit pas empêcher d'écrire les pages."""
    try:
        return storage.public_pages("resume/")
    except Exception as exc:
        print(f"pages publiques : lecture de la base impossible : {exc}")
        return []


def _stored_days(stored: list[tuple[str, str, str]]) -> set[date]:
    days = set()
    for _, day, _ in stored:
        try:
            days.add(date.fromisoformat(day))
        except ValueError:
            pass
    return days


def publish_daily(day: date, market_sentence: str, headlines: list, africa_movers: list,
                  word: tuple[str, str]) -> list[str]:
    """Écrit le résumé du jour, resume/aujourdhui.html et les archives, et enregistre le résumé en base."""
    days = _disk_days() | _stored_days(_stored())
    path, html = pages.daily_page(day, market_sentence, headlines, africa_movers, word, sorted(days - {day}))
    write(path, html)
    write(pages.LATEST_DAILY_PATH, pages.daily_latest(html))
    archive, archive_html = pages.archive_page(sorted(days | {day}))
    write(archive, archive_html)
    storage.init_db()
    storage.save_public_page(path, day.isoformat(), html)
    return [path, pages.LATEST_DAILY_PATH, archive]


def restore_daily() -> list[str]:
    """Réécrit sur disque les résumés enregistrés en base (le disque du conteneur est effacé à chaque déploiement)."""
    if OUT_DIR is None:
        return []
    stored = _stored()
    if not stored:
        return []
    written = []
    for path, _, html in stored:
        write(path, html)
        written.append(path)
    latest = max(stored, key=lambda row: (row[1], row[0]))
    write(pages.LATEST_DAILY_PATH, pages.daily_latest(latest[2]))
    archive, archive_html = pages.archive_page(sorted(_stored_days(stored) | _disk_days()))
    write(archive, archive_html)
    return [*written, pages.LATEST_DAILY_PATH, archive]


def write_sitemap() -> str | None:
    """sitemap.xml : les pages de l'application, puis toutes les pages générées trouvées sur le disque."""
    if OUT_DIR is None:
        return None
    entries: list[tuple[str, str | None]] = [(path, None) for path, *_ in APP_PAGES]
    for folder in GENERATED:
        for file in sorted((OUT_DIR / folder).rglob("*.html")):
            path = file.relative_to(OUT_DIR).as_posix()
            if path == pages.LATEST_DAILY_PATH:  # même contenu que la page datée, qui est sa page canonique
                continue
            entries.append((path, date.fromtimestamp(file.stat().st_mtime).isoformat()))
    xml = pages.sitemap(entries)
    write("sitemap.xml", xml)
    return xml


def _local_now(now: datetime | None) -> datetime:
    """L'heure donnée (ou maintenant) à Paris ; une heure sans fuseau est lue comme une heure de Paris."""
    if now is None:
        return datetime.now(PARIS)
    return now.astimezone(PARIS) if now.tzinfo else now.replace(tzinfo=PARIS)


def _step(name: str, work) -> int:
    """Lance une étape ; un échec est signalé et ne bloque pas les suivantes. Rend le nombre de pages écrites."""
    try:
        result = work()
        return len(result) if isinstance(result, list) else 0
    except Exception as exc:
        print(f"pages publiques : {name} a échoué : {exc}")
        return 0


def refresh(now: datetime | None = None) -> int:
    """Rassemble les données déjà en mémoire et réécrit les pages ; rend le nombre de pages écrites."""
    if OUT_DIR is None:
        return 0
    try:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
    except OSError:
        return 0
    # en production, le dossier racine appartient à root : seuls les sous-dossiers générés (et sitemap.xml) sont
    # donnés à l'utilisateur du site par deploy/brand_index.py, c'est donc eux qu'il faut pouvoir écrire
    if not any(os.access(OUT_DIR / name, os.W_OK) for name in GENERATED) and not os.access(OUT_DIR, os.W_OK):
        return 0
    local = _local_now(now)
    day = local.date()
    data: dict = {"indices": [], "stocks": [], "headlines": [], "sentence": ""}

    def africa_data() -> None:
        import ui  # chargé ici seulement : ce module est aussi importé à la construction de l'image

        indices, stocks = ui.known_africa()
        if not indices and not stocks:
            from core import africa

            indices, stocks = africa.fetch_africa()
        data["indices"], data["stocks"] = list(indices), list(stocks)

    def headlines() -> None:
        import ui
        from core import brief, config

        found = ui.ARTICLES.get(ui._articles_key(ui.api_keys()))
        if found:
            since = local.astimezone(timezone.utc) - timedelta(hours=24)
            recent = [a for a in found[1][0] if a.published >= since]
            data["headlines"] = [(label, art.title, art.source, art.url)
                                 for label, art, _ in brief.front_page(recent, config.CATEGORIES, local.astimezone(timezone.utc))]

    def market() -> None:
        import ui
        from core import brief

        if quotes := ui.LAST_GOOD.get("quotes|()"):
            data["sentence"] = brief.market_brief(quotes, day)

    _step("lecture des bourses africaines", africa_data)
    _step("lecture des dépêches", headlines)
    _step("lecture des marchés", market)
    indices, stocks = data["indices"], data["stocks"]
    total = _step("bourses africaines", lambda: publish_africa(indices, stocks, day))
    if data["headlines"] or stocks:
        movers = sorted(stocks, key=lambda q: abs(q.change), reverse=True)[:6]
        term = term_of_the_day(day)
        total += _step("résumé du jour", lambda: publish_daily(day, data["sentence"], data["headlines"], movers,
                                                                (term, GLOSSARY[term][1])))
    total += _step("glossaire", publish_glossary)
    total += _step("simulateurs", publish_simulators)
    _step("plan du site", write_sitemap)
    return total


def _loop() -> None:
    """Le fil d'arrière-plan : restaure les résumés, attend un peu, puis rafraîchit toutes les 30 minutes."""
    if OUT_DIR is None:
        return
    _step("restauration", restore_daily)
    time.sleep(FIRST_DELAY)
    while True:
        _step("rafraîchissement", refresh)
        time.sleep(EVERY)


@st.cache_resource(show_spinner=False)
def start() -> threading.Thread:
    """Lance, une seule fois par serveur, le fil qui tient les pages publiques à jour."""
    thread = threading.Thread(target=_loop, name="fv-pages", daemon=True)
    thread.start()
    return thread
