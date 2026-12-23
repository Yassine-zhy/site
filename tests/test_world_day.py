"""Étape 65 : « 24 h de Bourse » (world_day.py)."""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import world_day

PARIS, TORONTO = ZoneInfo("Europe/Paris"), ZoneInfo("America/Toronto")


def row(city, now, tz=PARIS):
    return next(r for r in world_day.rows(now, tz, []) if r["city"] == city)


def test_les_seances_a_l_heure_du_visiteur():
    now = datetime(2026, 12, 23, 13, 0, tzinfo=timezone.utc)  # un mercredi, 14 h à Paris, 8 h à Toronto
    assert row("Paris", now)["parts"] == [(540, 1050)] and row("Paris", now)["open"]
    assert row("Paris", now)["left"] == "3 h 30" and row("New York", now)["left"] == "1 h 30"
    assert row("Paris", now, TORONTO)["parts"] == [(180, 690)]
    assert row("Tokyo", now, TORONTO)["parts"] == [(1140, 1440), (0, 90)]  # passe minuit à Toronto


def test_le_week_end_mene_au_lundi():
    saturday = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
    assert not any(r["open"] for r in world_day.rows(saturday, PARIS, []))
    assert row("Paris", saturday)["left"] == "2 jours"
    assert "Aucune place ouverte" in world_day.html(saturday, PARIS, [])


def test_la_barre_se_remplit_jusqu_a_maintenant():
    now = datetime(2026, 12, 23, 12, 15, tzinfo=timezone.utc)  # 13 h 15 à Paris : la moitié de la séance
    assert 'style="width:50.0%"' in world_day._bar(row("Paris", now))
    assert "<i" not in world_day._bar(row("New York", now))
    # Toronto, 0 h 30 : Tokyo joue ; le morceau d'avant minuit est fini, l'autre en est au tiers
    night = world_day._bar(row("Tokyo", datetime(2026, 12, 23, 5, 30, tzinfo=timezone.utc), TORONTO))
    assert 'width:100.0%"></i>' in night and 'width:33.3%"></i>' in night


def test_le_graphique_finit_au_cours_affiche():
    import pandas as pd
    from types import SimpleNamespace

    from core.market import up_to_quote

    closes = pd.Series([10.0, 11.0], index=pd.to_datetime(["2026-12-18", "2026-12-21"]).tz_localize("Europe/Paris"))

    def quote(day):
        return SimpleNamespace(last=12.5, history=pd.Series([1.0], index=pd.to_datetime([day])))

    assert list(up_to_quote(closes, quote("2026-12-22"))) == [10, 11, 12.5]  # une séance de plus
    assert list(up_to_quote(closes, quote("2026-12-21"))) == [10, 12.5]  # la même
    assert list(up_to_quote(closes, quote("2026-12-17"))) == [10, 11] and list(closes) == [10, 11]
    assert up_to_quote(closes, None) is closes


def test_noel_les_places_sont_feriees():
    import terminal_panels as panels
    from core import calendars

    assert all(day.weekday() < 5 for days in calendars.CLOSED.values() for day in days)
    assert {place[1] for place in world_day.PLACES} == set(calendars.CLOSED)
    noel = datetime(2026, 12, 25, 11, 0, tzinfo=timezone.utc)  # vendredi, midi à Paris
    paris = row("Paris", noel)
    assert paris["holiday"] and not paris["open"] and paris["left"] == "3 jours"  # lundi 28
    assert row("Londres", noel)["left"] == "4 jours"  # le lundi 28 est férié aussi
    assert "férié, rouvre dans 3 jours" in world_day.html(noel, PARIS, [])
    bar = panels.places_html(noel, [])
    assert bar.count(" data-holiday") == 7 and bar.count(">Férié<") == 7 and "Ouvert" not in bar  # Tokyo a coté


def test_le_24_decembre_paris_ferme_plus_tot():
    eve = datetime(2026, 12, 24, 12, 0, tzinfo=timezone.utc)  # 13 h à Paris
    paris = row("Paris", eve)
    assert paris["open"] and paris["early"] == "14:05" and paris["left"] == "1 h 05" and paris["parts"] == [(540, 845)]
    assert row("Francfort", eve)["holiday"]
    after = row("Paris", eve.replace(hour=14))
    assert not after["open"] and not after["holiday"] and after["left"] == "4 jours"  # vendredi férié, puis le week-end
