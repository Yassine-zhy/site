"""« 24 h de Bourse » (étape 65) : la journée du visiteur sur une ligne, et chaque place posée à l'heure où elle ouvre.

Une barre pleine : la séance en cours, remplie jusqu'à maintenant ; une barre claire : une séance finie ou à venir. La
couleur suit l'indice de la place. Le trait de l'heure avance tout seul (animation CSS d'une journée), sans redessiner la
page. Jours fériés et fermetures anticipées : core/calendars.py."""

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

import streamlit as st

import theme
from core.calendars import HOLIDAY, session
from terminal_panels import PLACES_BAR, find_quote, is_open
from theme import esc

DAY = 1440
PLACES = (*PLACES_BAR, ("Shanghai", "Asia/Shanghai", time(9, 30), time(15, 0), ("000001.SS",)))


def visitor_zone() -> ZoneInfo:
    """Le fuseau du navigateur ; Paris s'il est inconnu."""
    try:
        return ZoneInfo(st.context.timezone or "Europe/Paris")
    except (KeyError, ValueError, OSError):
        return ZoneInfo("Europe/Paris")


def countdown(minutes: int) -> str:
    """« 45 min », « 3 h 05 », « 2 jours »."""
    if minutes < 60:
        return f"{minutes} min"
    if minutes < DAY:
        return f"{minutes // 60} h {minutes % 60:02d}"
    return f"{round(minutes / DAY)} jour{'s' if round(minutes / DAY) > 1 else ''}"


def next_opening(now: datetime, zone: str, opens: time) -> datetime:
    """La prochaine ouverture de la place (week-ends et jours fériés sautés)."""
    local = now.astimezone(ZoneInfo(zone))
    day = local.date()
    if local.time() >= opens:
        day += timedelta(days=1)
    while not isinstance(session(zone, day, opens, opens), tuple):
        day += timedelta(days=1)
    return datetime.combine(day, opens, ZoneInfo(zone))


def segments(start: int, length: int) -> list[tuple[int, int]]:
    """La séance en minutes de la journée affichée ; coupée en deux si elle passe minuit."""
    end = start + length
    return [(start, end)] if end <= DAY else [(start, DAY), (0, end - DAY)]


def rows(now: datetime, tz: ZoneInfo, quotes) -> list[dict]:
    """Une ligne par place, dans l'ordre d'ouverture (Tokyo d'abord)."""
    here = now.astimezone(tz)
    found = []
    for city, zone, opens, closes, symbols in PLACES:
        day = now.astimezone(ZoneInfo(zone)).date()
        today = session(zone, day, opens, closes)
        early = isinstance(today, tuple) and today[1] != closes
        if early:
            closes = today[1]
        first, last = (datetime.combine(day, at, ZoneInfo(zone)) for at in (opens, closes))
        begin = first.astimezone(tz)
        opened = is_open(now, zone, opens, closes)
        left = (last - now) if opened else (next_opening(now, zone, opens) - now)
        found.append({
            "city": city, "open": opened, "holiday": today == HOLIDAY, "early": f"{last.astimezone(tz):%H:%M}" if early else "", "quote": find_quote(quotes, symbols),
            "parts": segments(begin.hour * 60 + begin.minute, int((last - first).total_seconds() // 60)),
            "left": countdown(max(1, int(left.total_seconds() // 60))), "utc": first.astimezone(ZoneInfo("UTC")).time(),
            "now": here.hour * 60 + here.minute,
        })
    return sorted(found, key=lambda row: row["utc"])


def _bar(row: dict) -> str:
    longest = max(row["parts"], key=lambda part: part[1] - part[0])
    quote, bars = row["quote"], []
    for start, end in row["parts"]:
        done = ""
        if row["open"]:  # la partie déjà jouée ; après minuit, le premier morceau l'est en entier
            share = (row["now"] - start) / (end - start) if start <= row["now"] < end else float(start > row["now"])
            done = f'<i style="width:{share:.1%}"></i>'
        text = f"<span>{esc(quote.name.split(' (')[0])}</span>" if quote is not None and (start, end) == longest else ""
        bars.append(f'<div class="wd-bar" style="left:{start / DAY:.2%};width:{(end - start) / DAY:.2%}">{done}{text}</div>')
    return "".join(bars)


def html(now: datetime, tz: ZoneInfo, quotes) -> str:
    lines = []
    for row in rows(now, tz, quotes):
        quote = row["quote"]
        tone = "flat" if quote is None else theme.direction(quote.change).removeprefix("fv-")
        state = (f"ferme dans {row['left']}" if row["open"] else f"férié, rouvre dans {row['left']}" if row["holiday"]
                 else f"ouvre dans {row['left']}")
        title = f' title="Fermeture anticipée à {row["early"]}"' if row["early"] else ""
        tag, link = ("a", f' href="{theme.fiche_url(quote.symbol)}" target="_self"') if quote is not None else ("div", "")
        lines.append(
            f'<{tag} class="wd-row is-{tone}{" is-open" if row["open"] else ""}{" is-off" if row["holiday"] else ""}"{link}{title}>'
            f'<div class="wd-who"><b>{esc(row["city"])}</b><small>{state}</small></div>'
            f'<div class="wd-line">{_bar(row)}</div>'
            f'<div class="wd-chg">{theme.change(quote.change, quote.unit) if quote is not None else "—"}</div></{tag}>')
    here = now.astimezone(tz)
    seconds = here.hour * 3600 + here.minute * 60 + here.second
    hours = "".join(f'<span style="left:{h / 24:.2%}">{h} h</span>' for h in range(0, 24, 3))
    count = sum(row["open"] for row in rows(now, tz, quotes))
    head = "Aucune place ouverte" if not count else f"{count} place{'s' if count > 1 else ''} ouverte{'s' if count > 1 else ''}"
    return (
        f'<section class="wd" aria-label="Les séances des grandes places sur 24 heures">'
        f'<div class="wd-head"><h2>24 h de Bourse</h2><p>{head} en ce moment, à ton heure</p></div>'
        f'<div class="wd-body"><div class="wd-hours" aria-hidden="true"><div>{hours}</div></div>{"".join(lines)}'
        f'<div class="wd-now" aria-hidden="true"><i style="animation-delay:-{seconds}s"><b>{here:%H:%M}</b></i></div></div></section>'
    )


STYLE = """<style>
.wd { --who: 9.5rem; --chg: 6rem; margin: 1.4rem 0 .6rem; border: 1px solid var(--fv-line); border-radius: 20px; overflow: hidden;
  background: var(--fv-surface); }
.wd-head { display: flex; flex-wrap: wrap; align-items: baseline; gap: .2rem 1rem; padding: 1.4rem 1.6rem .9rem; }
.wd-head h2 { margin: 0 !important; padding: 0 !important; font-size: clamp(1.5rem, 2.6vw, 2.1rem) !important; letter-spacing: -.028em !important; }
.wd-head p { margin: 0; color: var(--fv-muted); font-size: .95rem; }
.wd-body { position: relative; padding: 0 1.6rem 1.3rem; }
.wd-hours, a.wd-row, div.wd-row { display: grid; grid-template-columns: var(--who) minmax(0, 1fr) var(--chg); align-items: center; }
.wd-hours > div { grid-column: 2; position: relative; height: 1.6rem; }
.wd-hours span { position: absolute; font-size: .74rem; color: var(--fv-faint); font-variant-numeric: tabular-nums; }
a.wd-row, div.wd-row { --tone: var(--fv-faint); height: 3rem; color: var(--fv-text) !important; text-decoration: none !important; }
.wd-row.is-up { --tone: var(--fv-up); } .wd-row.is-down { --tone: var(--fv-down); }
.wd-who b { display: block; font-size: .95rem; font-weight: 600; line-height: 1.25; }
.wd-who small { font-size: .74rem; color: var(--fv-muted); }
.wd-line { position: relative; height: 100%; background: repeating-linear-gradient(90deg, var(--fv-line) 0 1px, transparent 1px 12.5%); }
.wd-bar { position: absolute; top: .45rem; bottom: .45rem; display: flex; align-items: center; overflow: hidden; border-radius: 9px;
  background: color-mix(in srgb, var(--tone) 17%, var(--fv-surface)); transition: background-color .2s; }
.wd-bar i { position: absolute; inset: 0 auto 0 0; background: var(--tone); }
.wd-bar span { position: relative; padding: 0 .8rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: .8rem; font-weight: 550; }
.wd-row.is-open .wd-bar { background: color-mix(in srgb, var(--tone) 34%, var(--fv-surface)); }
.wd-row.is-open .wd-bar span { color: light-dark(#fff, #06210f); font-weight: 650; } .wd-row.is-open.is-down .wd-bar span { color: #fff; }
.wd-row.is-off .wd-bar { background: none; border: 1px dashed var(--fv-line-strong); } .wd-row.is-off .wd-bar span { color: var(--fv-muted); }
.wd-row:not(.is-open) .wd-who b { color: var(--fv-muted); }
a.wd-row:hover .wd-bar, a.wd-row:focus-visible .wd-bar { background: color-mix(in srgb, var(--tone) 46%, var(--fv-surface)); }
.wd-chg { text-align: right; font-size: .95rem; font-weight: 600; font-variant-numeric: tabular-nums; }
.wd-now { position: absolute; z-index: 2; pointer-events: none; top: 0; bottom: 1.3rem; left: calc(1.6rem + var(--who)); right: calc(1.6rem + var(--chg)); }
.wd-now i { position: absolute; top: 0; bottom: 0; width: 100%; animation: wd-day 86400s linear infinite; }
.wd-now i::before { content: ""; position: absolute; left: 0; top: 1.5rem; bottom: 0; width: 2px; margin-left: -1px; background: var(--fv-text); }
.wd-now b { position: absolute; left: 0; top: 0; transform: translateX(-50%); padding: .12rem .5rem; border-radius: 7px; background: var(--fv-text);
  color: var(--fv-bg); font-size: .78rem; font-weight: 650; font-style: normal; font-variant-numeric: tabular-nums; }
@keyframes wd-day { from { transform: translateX(0); } to { transform: translateX(100%); } }
@media (max-width: 700px) {
  .wd { --who: 0px; --chg: 0px; border-radius: 16px; } .wd-head { padding: 1.1rem 1rem .8rem; } .wd-body { padding: 0 1rem 1rem; }
  .wd-now { left: 1rem; right: 1rem; bottom: 1rem; } .wd-hours span:nth-child(even) { display: none; }
  .wd-hours { display: block; } a.wd-row, div.wd-row { grid-template-columns: minmax(0, 1fr) auto; height: auto; padding: .55rem 0 .2rem; }
  .wd-who { display: flex; align-items: baseline; gap: .5rem; } .wd-who, .wd-chg { position: relative; z-index: 3; justify-self: start; padding-right: .4rem; background: var(--fv-surface); }
  .wd-chg { justify-self: end; padding: 0 0 0 .4rem; } .wd-line { grid-row: 2; grid-column: 1 / -1; height: 1.7rem; margin-top: .3rem; }
  .wd-bar { top: .2rem; bottom: .2rem; border-radius: 7px; } .wd-bar span { display: none; }
}
</style>"""
