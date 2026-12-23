"""Jours fériés et fermetures anticipées des bourses de « 24 h de Bourse » et du terminal (guide 65), du 1er décembre 2026
au 31 décembre 2027.

Relevés le 23 décembre 2026 : bibliothèque exchange_calendars 4.13.4 ; Shanghai 2027 : avis de la bourse du 23 décembre 2026.
À compléter chaque année en décembre. Après la dernière date, seuls les week-ends sont connus.
Johannesburg ferme aussi plus tôt les 24 et 31 décembre, à une heure que nous n'avons pas trouvée : elle n'est pas notée."""

from datetime import date, time

HOLIDAY = "férié"

# fuseau de la place : (jours fériés, {jour: heure de clôture})
_DAYS = {
    "America/New_York": (
        "2026-12-25 2027-01-01 2027-01-18 2027-02-15 2027-03-26 2027-05-31 2027-06-18 2027-07-05 2027-09-06 2027-11-25 2027-12-24",
        {"2026-12-24": "13:00", "2027-11-26": "13:00"}),
    "America/Toronto": (
        "2026-12-25 2026-12-28 2027-01-01 2027-02-15 2027-03-26 2027-05-24 2027-07-01 2027-08-02 2027-09-06 2027-10-11 "
        "2027-12-27 2027-12-28",
        {"2026-12-24": "13:00", "2027-12-24": "13:00"}),
    "Europe/London": (
        "2026-12-25 2026-12-28 2027-01-01 2027-03-26 2027-03-29 2027-05-03 2027-05-31 2027-08-30 2027-12-27 2027-12-28",
        {"2026-12-24": "12:30", "2026-12-31": "12:30", "2027-12-24": "12:30", "2027-12-31": "12:30"}),
    "Europe/Paris": (
        "2026-12-25 2027-01-01 2027-03-26 2027-03-29",
        {"2026-12-24": "14:05", "2026-12-31": "14:05", "2027-12-24": "14:05", "2027-12-31": "14:05"}),
    "Europe/Berlin": (
        "2026-12-24 2026-12-25 2026-12-31 2027-01-01 2027-03-26 2027-03-29 2027-12-24 2027-12-31",
        {"2026-12-30": "14:00", "2027-12-30": "14:00"}),
    "Asia/Tokyo": (
        "2026-12-31 2027-01-01 2027-01-11 2027-02-11 2027-02-23 2027-03-22 2027-04-29 2027-05-03 2027-05-04 2027-05-05 "
        "2027-07-19 2027-08-11 2027-09-20 2027-09-23 2027-10-11 2027-11-03 2027-11-23 2027-12-31", {}),
    "Asia/Hong_Kong": (
        "2026-12-25 2027-01-01 2027-02-08 2027-02-09 2027-03-26 2027-03-29 2027-04-05 2027-05-13 2027-06-09 2027-07-01 "
        "2027-09-16 2027-10-01 2027-10-08 2027-12-27",
        {"2026-12-24": "12:00", "2026-12-31": "12:00", "2027-02-05": "12:00", "2027-12-24": "12:00", "2027-12-31": "12:00"}),
    "Africa/Johannesburg": (
        "2026-12-16 2026-12-25 2027-01-01 2027-03-22 2027-03-26 2027-03-29 2027-04-27 2027-06-16 2027-08-09 2027-09-24 "
        "2027-12-16 2027-12-27", {}),
    "Asia/Shanghai": (
        "2027-01-01 2027-02-05 2027-02-08 2027-02-09 2027-02-10 2027-02-11 2027-02-12 2027-04-05 2027-05-03 2027-05-04 "
        "2027-05-05 2027-06-09 2027-09-15 2027-10-01 2027-10-04 2027-10-05 2027-10-06 2027-10-07", {}),
}
CLOSED = {zone: frozenset(map(date.fromisoformat, days.split())) for zone, (days, _) in _DAYS.items()}
EARLY = {zone: {date.fromisoformat(d): time.fromisoformat(at) for d, at in early.items()} for zone, (_, early) in _DAYS.items()}


def session(zone: str, day: date, opens: time, closes: time) -> tuple[time, time] | str | None:
    """La séance de ce jour sur cette place : (ouverture, clôture), HOLIDAY un jour férié, None le week-end."""
    if day.weekday() >= 5:
        return None
    if day in CLOSED.get(zone, ()):
        return HOLIDAY
    return opens, EARLY.get(zone, {}).get(day, closes)
