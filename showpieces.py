"""Les grandes pièces des pages (étape 66) : une par page, sur toute la largeur, faite de ses vraies données.

Chaque fonction renvoie du HTML ; les calculs sont dans core/shapes.py. STYLE est à écrire une fois dans la page."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import theme
from core import shapes
from theme import esc, safe_url


def _tone(value: float | None) -> str:
    return theme.direction(value or 0).removeprefix("fv-")


# --- Crypto : les bulles --------------------------------------------------------------------------
def _cloud(coins, ratio: float, smallest: float, kind: str) -> str:
    spots, width, height = shapes.pack(shapes.radii([c.market_cap for c in coins], smallest), ratio)
    bubbles = []
    for coin, (x, y, r) in zip(coins, spots):
        size = 2 * r / width * 100  # le diamètre, en % de la largeur du cadre (donc en cqw pour le texte)
        change = theme.signed(coin.change_24h, decimals=1) if coin.change_24h is not None else "—"
        level = "l" if r > 0.3 else "m" if r > 0.17 else "s"
        logo = f'<img src="{safe_url(coin.image)}" alt="" loading="lazy">' if coin.image else ""
        text = f"<b>{esc(coin.symbol.upper()[:6])}</b>" + (f"<span>{change}</span>" if level != "s" else "")
        strength = 14 + min(abs(coin.change_24h or 0), 6) / 6 * 30
        label = f"{coin.name} : {theme.price(coin.price)} €, {change} sur 24 h, {theme.compact_money(coin.market_cap, 'EUR')}"
        bubbles.append(
            f'<a class="sp-bub is-{_tone(coin.change_24h)} is-{level}" href="{theme.coin_url(coin.id)}" target="_self" '
            f'title="{esc(label)}" aria-label="{esc(label)}" style="left:{(x - r) / width:.3%};top:{(y - r) / height:.3%};'
            f'width:{size:.3f}%;--d:{size:.3f};--k:{strength:.0f}%">{logo}{text}</a>')
    return f'<div class="sp-cloud is-{kind}" style="aspect-ratio:{width / height:.4f}">{"".join(bubbles)}</div>'


def bubbles_html(coins) -> str:
    """Deux rangements des mêmes bulles : large pour l'ordinateur, haut pour le téléphone (le CSS n'en montre qu'un)."""
    coins = [c for c in coins if c.market_cap and c.market_cap > 0]
    if len(coins) < 3:
        return ""
    return (f'<section class="sp sp-bubbles" aria-label="Les {len(coins)} premières cryptomonnaies en bulles">'
            f'{_cloud(coins, 2.3, 0.13, "wide")}{_cloud(coins, 0.8, 0.17, "tall")}'
            '<p class="sp-note">La surface suit la capitalisation (les plus petites sont un peu agrandies), la couleur la '
            "variation sur 24 h. Touche une bulle pour ouvrir sa fiche.</p></section>")


# --- Économie : l'inflation face à l'objectif ------------------------------------------------------
def inflation_html(rows: list[dict], target: float = 2.0) -> str:
    """rows : [{zone, value, date (texte), color}, …]."""
    if not rows:
        return ""
    low, high = shapes.scale([row["value"] for row in rows], target)

    def at(value: float) -> str:
        return f"{(value - low) / (high - low):.2%}"

    lines = []
    for row in rows:
        gap = row["value"] - target
        word = "pile sur l'objectif" if abs(gap) < 0.05 else (
            f"{theme.fr_number(abs(gap), 1)} point{'s' if abs(gap) >= 2 else ''} {'au-dessus' if gap > 0 else 'en dessous'}")
        start, end = sorted((0.0, row["value"]))
        lines.append(
            f'<div class="sp-inf" style="--c:{row["color"]}"><div class="sp-inf-who"><h3>{esc(row["zone"])}</h3><small>{esc(row["date"])}</small></div>'
            f'<div class="sp-inf-val">{theme.fr_number(row["value"], 1)}<i> %</i></div>'
            f'<div class="sp-inf-bar"><i style="left:{at(start)};width:{(end - start) / (high - low):.2%}"></i><u style="left:{at(target)}"></u></div>'
            f'<div class="sp-inf-gap">{word}</div></div>')
    return (f'<section class="sp sp-infl" aria-label="Inflation sur un an">'
            f'<div class="sp-head"><h2>Les prix sur un an</h2><p>Le trait marque l\'objectif de {theme.fr_number(target, 0)} % des banques centrales</p></div>'
            f'{"".join(lines)}</section>')


# --- Le brief : une première page de journal ---------------------------------------------------------
def front_html(stories: list[dict], strip: list[tuple[str, str, str, str]], market: str) -> str:
    """stories : la première est la une ({label, tag, title, url, source, when, echoes, image, dek}) ; strip : la manchette des
    marchés (nom, cours, variation déjà en HTML, jour de la séance)."""
    band = "".join(f"<div><span>{esc(name)}</span><b>{value}</b>{change}<small>{esc(day)}</small></div>" for name, value, change, day in strip)
    band = f'<div class="sp-strip" style="--n:{len(strip)}">{band}</div>' if band else ""
    lede = f'<p class="fv-lede">{esc(market)}</p>' if market else ""
    if not stories:
        return f'<section class="sp-front"><div class="sp-board">{lede}{band}</div></section>'

    def story(item: dict, lead: bool) -> str:
        tag = "h2" if lead else "h3"
        echoes = f", reprise par {theme._plural(item['echoes'], 'autre source')}" if item["echoes"] else ""
        image = (f'<a class="fv-media sp-photo" href="{safe_url(item["url"])}" target="_blank" rel="noopener" tabindex="-1" aria-hidden="true">'
                 f'<img src="{safe_url(item["image"])}" alt="" loading="{"eager" if lead else "lazy"}" referrerpolicy="no-referrer"></a>'
                 if item.get("image") else "")
        dek = f'<p>{esc(item["dek"])}</p>' if lead and item.get("dek") else ""
        text = (f'<div>{item["tag"]}<{tag}><a href="{safe_url(item["url"])}" target="_blank" rel="noopener">{esc(theme.tidy(item["title"]))}</a></{tag}>'
                f'{dek}<small>{esc(item["source"])}, {esc(item["when"])}{echoes}</small></div>')
        return f'<article class="{"sp-lead" if lead else "sp-story"}">{text + image if lead else image + text}</article>'

    rest = "".join(story(item, False) for item in stories[1:4])
    return (f'<section class="sp-front"><div class="sp-board">{lede}{band}</div>{story(stories[0], True)}'
            + (f'<div class="sp-rest" style="--n:{len(stories[1:4])}">{rest}</div>' if rest else "") + "</section>")


# --- Les simulateurs : un montant géant --------------------------------------------------------------
def big_number_html(items: list[tuple[str, str, str]]) -> str:
    """Le premier chiffre en géant, les autres à côté. (titre, valeur, précision) : valeur et précision déjà en HTML."""
    (label, value, sub), rest = items[0], items[1:]
    side = "".join(f'<div class="fv-kpi"><div class="fv-kpi-label">{esc(title)}</div><div class="fv-kpi-value">{number}</div>'
                   f'<div class="fv-kpi-sub">{note}</div></div>' for title, number, note in rest)
    return (f'<section class="sp-big"><div class="sp-big-main"><p>{esc(label)}</p><b>{value}</b><small>{sub}</small></div>'
            f'<div class="fv-kpis">{side}</div></section>')


# --- Comparer : le classement --------------------------------------------------------------------------
def ranking_html(order: list[tuple[str, float]], names: dict[str, str], colors: dict[str, str], logos: dict[str, str]) -> str:
    longest = max((abs(change) for _, change in order), default=0) or 1
    rows = "".join(
        f'<li style="--c:{colors[names[symbol]]}"><a href="{theme.fiche_url(symbol)}" target="_self"><em>{place}</em>'
        f'<img src="{logos[symbol]}" alt=""><span><b>{esc(names[symbol])}</b><i style="width:{abs(change) / longest:.0%}"></i></span>'
        f'<strong class="fv-{_tone(change)}">{theme.signed(change, decimals=1)}</strong></a></li>'
        for place, (symbol, change) in enumerate(order, 1))
    return f'<ol class="sp-race">{rows}</ol>'


# --- En chiffres : la carte de chaleur --------------------------------------------------------------------
def heat_html(volume: list[dict], labels: dict[str, str], now: datetime, tz: ZoneInfo) -> str:
    hours, grid, top = shapes.heat(volume, list(labels), now)
    if not top:
        return ""
    lines = []
    for key, label in labels.items():
        cells = "".join(
            f'<i{" class=is-hot" if n / top > 0.55 else ""} style="--p:{8 + n / top * 92 if n else 0:.0f}%" '
            f'title="{esc(label)}, {hour.astimezone(tz):%H} h : {theme._plural(n, "dépêche")}">{n or ""}</i>'
            for hour, n in zip(hours, grid[key]))
        lines.append(f'<div class="sp-heat-row" style="--c:{theme.CATEGORY_COLORS[key]}" role="img" '
                     f'aria-label="{esc(label)} : {theme._plural(sum(grid[key]), "dépêche")} en 24 heures">'
                     f'<b>{esc(label)}<small>{sum(grid[key])}</small></b><div>{cells}</div></div>')
    axis = "".join(f'<i>{hour.astimezone(tz):%H} h</i>' if k % 3 == 2 else "<i></i>" for k, hour in enumerate(hours))
    totals = [sum(grid[key][k] for key in labels) for k in range(24)]
    peak = max(range(24), key=totals.__getitem__)
    return (f'<section class="sp sp-heat"><div class="sp-head"><h2>Le pouls des 24 dernières heures</h2><p>Le pic : '
            f'{theme._plural(totals[peak], "dépêche")} vers {hours[peak].astimezone(tz):%H} h, à ton heure</p></div>'
            f'{"".join(lines)}<div class="sp-heat-row is-axis" aria-hidden="true"><b></b><div>{axis}</div></div></section>')


# --- Les aperçus de « Mon espace » -------------------------------------------------------------------------
def portfolio_preview_html(value: float, change: float, curve: list[float], lines: list[tuple[str, str, float]], start: float) -> str:
    """Un portefeuille d'exemple : `start` euros répartis à parts égales il y a six mois ; lines : (symbole, nom, variation)."""
    rows = "".join(f'<li><span>{esc(name)}</span>{theme.change(moved)}</li>' for _, name, moved in lines)
    return (f'<section class="sp sp-preview"><span class="sp-tag">Exemple</span><div class="sp-pre-main"><p>{theme.fr_number(start, 0)} € '
            f'répartis à parts égales il y a six mois vaudraient</p><b>{theme.fr_number(value, 0)} €</b>'
            f'<div class="sp-pre-chg">{theme.change(change)} <small>vrais cours, hors change et frais</small></div></div>'
            f'<ul>{rows}</ul><img src="{theme.area_uri(curve, theme.direction(change))}" alt="La valeur sur six mois"></section>')


def following_preview_html(quotes, news) -> str:
    """Un suivi d'exemple : quatre vraies tuiles de cours et les dernières dépêches qui citent ces entreprises."""
    items = "".join(f'<li><a href="{safe_url(a.url)}" target="_blank" rel="noopener">{esc(theme.tidy(a.title))}</a>'
                    f"<small>{esc(a.source)}, {theme.time_ago(a.published)}</small></li>" for a in news)
    return (f'<section class="sp sp-follow"><span class="sp-tag">Exemple</span><div class="sp-head"><h2>Tes entreprises, d\'un coup d\'œil</h2>'
            f'</div><div class="fv-tiles">{"".join(map(theme.quote_tile, quotes))}</div>'
            + (f"<ul>{items}</ul>" if items else "") + "</section>")


STYLE = """<style>
.sp { position: relative; margin: 1.2rem 0 .8rem; padding: 1.6rem 1.7rem; border: 1px solid var(--fv-line); border-radius: 20px; background: var(--fv-surface); }
.sp-head { display: flex; flex-wrap: wrap; align-items: baseline; gap: .2rem 1rem; margin-bottom: 1.1rem; }
.sp-head h2 { margin: 0 !important; padding: 0 !important; font-size: clamp(1.5rem, 2.6vw, 2.1rem) !important; letter-spacing: -.028em !important; }
.sp-head p, .sp-note { margin: 0; color: var(--fv-muted); font-size: .95rem; } .sp-note { margin-top: 1rem; font-size: .85rem; }
.sp-tag { position: absolute; z-index: 2; top: 1.1rem; right: 1.1rem; padding: .25rem .7rem; border-radius: 8px; background: var(--fv-text); color: var(--fv-bg); font-size: .8rem; font-weight: 600; }
/* bulles */
.sp-bubbles { padding: 1.2rem; }
.sp-cloud { position: relative; width: 100%; container-type: inline-size; } .sp-cloud.is-tall { display: none; }
.sp-bub { --tone: var(--fv-faint); position: absolute; aspect-ratio: 1; border-radius: 50%; display: flex; flex-direction: column; align-items: center; justify-content: center;
  overflow: hidden; line-height: 1.12; text-align: center; text-decoration: none !important; color: var(--fv-text) !important;
  background: color-mix(in srgb, var(--tone) var(--k), var(--fv-surface)); box-shadow: inset 0 0 0 1.5px color-mix(in srgb, var(--tone) 70%, transparent);
  transition: background-color .18s, transform .18s; font-variant-numeric: tabular-nums; }
.sp-bub.is-up { --tone: var(--fv-up); } .sp-bub.is-down { --tone: var(--fv-down); }
.sp-bub:hover, .sp-bub:focus-visible { z-index: 2; transform: scale(1.05); background: color-mix(in srgb, var(--tone) calc(var(--k) + 16%), var(--fv-surface)); }
.sp-bub:focus-visible { outline: 3px solid var(--fv-brand); outline-offset: 2px; }
.sp-bub img { width: 30%; aspect-ratio: 1; border-radius: 50%; margin-bottom: 4%; } .sp-bub.is-s img { width: 40%; margin-bottom: 2%; }
.sp-bub b { font-size: calc(var(--d) * .15cqw); font-weight: 650; letter-spacing: -.02em; } .sp-bub span { font-size: calc(var(--d) * .13cqw); }
.sp-bub.is-m b { font-size: calc(var(--d) * .19cqw); } .sp-bub.is-m span { font-size: calc(var(--d) * .17cqw); } .sp-bub.is-s b { font-size: calc(var(--d) * .21cqw); }
/* inflation */
.sp-inf { display: grid; grid-template-columns: 9.5rem minmax(8rem, auto) minmax(0, 1fr) 11rem; align-items: center; gap: 0 1.8rem; padding: .9rem 0; border-top: 1px solid var(--fv-line); }
.sp-inf-who h3 { margin: 0 !important; padding: 0 !important; font-size: 1.1rem !important; } .sp-inf-who small { color: var(--fv-muted); font-size: .8rem; }
.sp-inf-val { min-width: 13rem; font-size: clamp(3.4rem, 7.6vw, 6rem); font-weight: 600; line-height: 1; letter-spacing: -.055em; font-variant-numeric: tabular-nums; }
.sp-inf-val i { font-style: normal; font-size: .42em; letter-spacing: 0; color: var(--fv-muted); }
.sp-inf-bar { position: relative; height: 2.6rem; border-radius: 9px; background: color-mix(in srgb, var(--fv-text) 6%, transparent); }
.sp-inf-bar i { position: absolute; top: 0; bottom: 0; border-radius: 9px; background: var(--c); }
.sp-inf-bar u { position: absolute; top: -.5rem; bottom: -.5rem; width: 3px; margin-left: -1.5px; border-radius: 2px; background: var(--fv-text); box-shadow: 0 0 0 2px var(--fv-surface); }
.sp-inf-gap { font-size: .95rem; font-weight: 550; }
/* première page */
.sp-front { margin: .6rem 0 1.6rem; }
.sp-strip { display: grid; grid-template-columns: repeat(var(--n), minmax(0, 1fr)); border-top: 1px solid var(--fv-line); }
.sp-board { padding: 1.3rem 1.6rem .5rem; border-radius: 20px; background: var(--fv-surface); }
.sp-strip > div { display: flex; flex-direction: column; min-width: 0; padding: .7rem .8rem .65rem; border-left: 1px solid var(--fv-line); font-size: .82rem; font-variant-numeric: tabular-nums; }
.sp-strip > div:first-child { border-left: 0; padding-left: 0; } .sp-strip span:first-child { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--fv-muted); } .sp-strip b { font-size: 1.05rem; } .sp-strip small { margin-top: .1rem; font-size: .74rem; color: var(--fv-muted); }
.sp-front a { color: var(--fv-text) !important; text-decoration: none !important; } .sp-front :is(h2, h3) a:hover { color: var(--fv-brand) !important; }
.sp-front small { color: var(--fv-muted); font-size: .85rem; }
.sp-lead { padding: 2.2rem 0 1.4rem; }
.sp-lead:has(.sp-photo:not(.is-broken)) { position: relative; isolation: isolate; display: flex; align-items: flex-end; min-height: clamp(26rem, 62vh, 40rem); margin: 1.4rem 0 1.6rem; padding: 0; overflow: hidden; border-radius: 24px; }
.sp-lead:has(.sp-photo:not(.is-broken)) > div { position: relative; z-index: 1; padding: 2.8rem 3rem; pointer-events: none; } .sp-lead > div a { pointer-events: auto; }
.sp-lead:has(.sp-photo:not(.is-broken)) .sp-photo { position: absolute; inset: 0; z-index: 0; margin: 0; aspect-ratio: auto; border-radius: 0; }
.sp-lead:has(.sp-photo:not(.is-broken))::after { content: ""; position: absolute; inset: 0; z-index: 0; pointer-events: none; background: linear-gradient(180deg, rgba(4,6,14,.15) 0, rgba(4,6,14,.72) 48%, rgba(4,6,14,.95) 100%); }
.sp-lead:has(.sp-photo:not(.is-broken)) :is(h2 a, .fv-cat) { color: #fff !important; } .sp-lead:has(.sp-photo:not(.is-broken)) :is(p, small) { color: rgba(255,255,255,.84); }
.sp-lead h2 { max-width: 24ch; margin: .5rem 0 .8rem !important; padding: 0 !important; font-size: clamp(2rem, 4.6vw, 4.4rem) !important; line-height: 1.02 !important; letter-spacing: -.045em !important; text-wrap: balance; overflow-wrap: break-word; }
.sp-lead p { max-width: 62ch; margin: 0 0 .7rem; font-size: 1.12rem; color: var(--fv-muted); }
.sp-photo { display: block; overflow: hidden; } .sp-photo > img { display: block; width: 100%; height: 100%; object-fit: cover; }
.sp-story .sp-photo { aspect-ratio: 16 / 9; margin-bottom: .8rem; border-radius: 14px; }
.sp-photo.is-broken { display: none !important; }
.sp-front .fv-lede { margin: 0 0 1.1rem; font-size: clamp(1.15rem, 1.5vw, 1.45rem); text-wrap: pretty; }
.sp-rest { display: grid; grid-template-columns: repeat(var(--n), minmax(0, 1fr)); gap: 1.6rem; padding-top: .2rem; }
.sp-story h3 { margin: .35rem 0 .4rem !important; padding: 0 !important; font-size: 1.25rem !important; line-height: 1.25 !important; letter-spacing: -.02em !important; text-wrap: pretty; }
/* montant géant */
.sp-big { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr); align-items: end; gap: 1rem 2.4rem; margin: 1.4rem 0 .4rem; }
.sp-big-main p { margin: 0; color: var(--fv-muted); font-size: 1.05rem; } .sp-big-main small { color: var(--fv-muted); font-size: 1rem; }
.sp-big-main > b { display: block; margin: .1rem 0 .3rem; font-size: clamp(3.2rem, 10vw, 7.6rem); font-weight: 600; line-height: 1; letter-spacing: -.06em; white-space: nowrap; font-variant-numeric: tabular-nums; }
.stApp .sp-big .fv-kpis { display: grid; grid-template-columns: minmax(0, 1fr); gap: 0; margin: 0; }
.stApp .sp-big .fv-kpi { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: baseline; gap: 0 1rem; padding: .9rem 0 !important; border: 0 !important; border-top: 1px solid var(--fv-line-strong) !important; border-radius: 0 !important; background: none !important; box-shadow: none !important; }
.stApp .sp-big .fv-kpi-value { grid-row: 1; grid-column: 2; margin: 0; font-size: 1.35rem; } .stApp .sp-big .fv-kpi-sub { grid-column: 1 / -1; margin: 0; }
/* classement */
.sp-race { margin: 0; padding: 0; list-style: none; } .sp-race li { margin: 0; padding: 0; border-bottom: 1px solid var(--fv-line); } .sp-race li:last-child { border-bottom: 0; }
.sp-race a { display: grid; grid-template-columns: 1.5rem 34px minmax(0, 1fr) auto; align-items: center; gap: .9rem; padding: 1.25rem .2rem; color: var(--fv-text) !important; text-decoration: none !important; }
.sp-race a:hover b { color: var(--fv-brand); } .sp-race em { font-style: normal; font-size: 1.5rem; font-weight: 600; color: var(--fv-muted); }
.sp-race img { width: 34px; height: 34px; border-radius: 9px; background: #fff; } .sp-race b { display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 600; } .sp-race strong.fv-up { color: var(--fv-up); } .sp-race strong.fv-down { color: var(--fv-down); }
.sp-race span > i { display: block; height: 6px; margin-top: .4rem; min-width: 4px; border-radius: 3px; background: var(--c); }
.sp-race strong { font-size: 1.4rem; font-weight: 600; letter-spacing: -.03em; font-variant-numeric: tabular-nums; white-space: nowrap; }
/* chaleur */
.sp-heat-row { display: grid; grid-template-columns: 8.5rem minmax(0, 1fr); align-items: center; margin-bottom: 4px; }
.sp-heat-row > b { font-size: .95rem; font-weight: 600; } .sp-heat-row b small { margin-left: .5rem; font-weight: 500; color: var(--fv-muted); }
.sp-heat-row > div { display: grid; grid-template-columns: repeat(24, minmax(0, 1fr)); gap: 4px; }
.sp-heat-row i { display: flex; align-items: center; justify-content: center; height: 4rem; border-radius: 7px; font-style: normal; font-size: .85rem; font-weight: 600; font-variant-numeric: tabular-nums;
  background: color-mix(in srgb, var(--c) var(--p), color-mix(in srgb, var(--fv-text) 5%, var(--fv-surface))); }
.sp-heat-row i.is-hot { color: #fff; text-shadow: 0 0 3px rgba(0,0,0,.55); }
.sp-heat-row.is-axis { margin: .3rem 0 0; } .sp-heat-row.is-axis i { height: auto; background: none; font-size: .74rem; font-weight: 500; color: var(--fv-muted); white-space: nowrap; }
/* aperçus */
.sp-preview { display: grid; grid-template-columns: minmax(0, 1.6fr) minmax(0, 1fr); gap: 1rem 3rem; align-items: start; min-height: 25rem; overflow: hidden; }
.sp-preview > :not(img):not(.sp-tag) { position: relative; z-index: 1; } .sp-preview > img { position: absolute; inset: auto 0 0 0; width: 100%; height: 11.5rem; object-fit: fill; }
.sp-pre-main p { max-width: 34ch; text-wrap: balance; margin: 0; font-size: 1.15rem; color: var(--fv-muted); } .sp-pre-main > b { display: block; margin: .3rem 0; font-size: clamp(3rem, 8.4vw, 6.4rem); font-weight: 600; line-height: 1; letter-spacing: -.055em; white-space: nowrap; }
.sp-pre-chg { font-size: 1.3rem; font-weight: 600; } .sp-pre-chg small { margin-left: .5rem; font-size: .88rem; font-weight: 400; color: var(--fv-muted); }
.sp-preview ul { margin: 2.2rem 0 0; padding: 0; list-style: none; } .sp-preview li { display: flex; justify-content: space-between; margin: 0; padding: .55rem 0; border-bottom: 1px solid var(--fv-line); font-weight: 550; }
.sp-follow ul { margin: 1.1rem 0 0; padding: 0; list-style: none; } .sp-follow li { display: flex; justify-content: space-between; gap: 1rem; margin: 0; padding: .7rem 0; border-top: 1px solid var(--fv-line); }
.sp-follow li a { color: var(--fv-text) !important; text-decoration: none !important; font-weight: 550; } .sp-follow li a:hover { color: var(--fv-brand) !important; } .sp-follow li small { flex: none; color: var(--fv-muted); }
/* quiz : quatre cartes à jouer */
.sp-ask { margin: 1.2rem 0 1.3rem; } .sp-ask small { color: var(--fv-muted); font-size: .95rem; }
.sp-ask p { max-width: 58ch; margin: .4rem 0 0; font-size: clamp(1.4rem, 2.2vw, 2rem); font-weight: 600; line-height: 1.2; letter-spacing: -.03em; text-wrap: pretty; }
.st-key-fvquizbar { min-height: 2.8rem; } .st-key-fvquizbar .fv-quiz-feedback, .sp-hint { margin: 0 !important; } .sp-hint { color: var(--fv-muted); }
.st-key-fvcards { display: grid !important; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 1rem !important; perspective: 1200px; }
.st-key-fvcards > * { width: auto !important; min-width: 0; }
.st-key-fvcards button, .sp-face { position: relative; width: 100%; height: 15.5rem; padding: 1.3rem 1.2rem !important; display: flex; align-items: flex-end; justify-content: flex-start; border-radius: 20px !important;
  border: 1px solid var(--fv-line-strong) !important; background: var(--fv-surface) !important; text-align: left; transition: border-color .15s, background-color .15s, transform .15s; }
.st-key-fvcards button > div { justify-content: flex-start; text-align: left; } .st-key-fvcards button p { font-size: 1.35rem !important; font-weight: 600; line-height: 1.2; letter-spacing: -.02em; white-space: normal; overflow-wrap: anywhere; text-align: left; }
.st-key-fvcards button::before { content: var(--l); position: absolute; left: 1.2rem; top: .9rem; font-size: 3.6rem; font-weight: 600; line-height: 1; letter-spacing: -.04em; color: var(--fv-brand); }
.st-key-fvcards button:hover, .st-key-fvcards button:focus-visible { border-color: var(--fv-brand) !important; background: var(--fv-hover) !important; transform: translateY(-4px); }
.st-key-fvcards > :nth-child(1) { --l: "A"; } .st-key-fvcards > :nth-child(2) { --l: "B"; } .st-key-fvcards > :nth-child(3) { --l: "C"; } .st-key-fvcards > :nth-child(4) { --l: "D"; }
.sp-face { flex-direction: column; align-items: flex-start; justify-content: flex-end; gap: .35rem; animation: sp-flip .5s cubic-bezier(.2,.7,.2,1); }
.sp-face > i { position: absolute; left: 1.2rem; top: 1.05rem; font-style: normal; font-size: .95rem; font-weight: 650; color: var(--fv-muted); }
.sp-face b { font-size: 1.15rem; line-height: 1.2; overflow-wrap: anywhere; } .sp-face p { margin: 0; font-size: .86rem; line-height: 1.4; color: var(--fv-muted); display: -webkit-box; -webkit-line-clamp: 6; -webkit-box-orient: vertical; overflow: hidden; }
.sp-face.is-right { border: 2px solid var(--fv-up) !important; background: color-mix(in srgb, var(--fv-up) 14%, var(--fv-surface)) !important; } .sp-face.is-right > i { color: var(--fv-up); }
.sp-face.is-wrong { border: 2px solid var(--fv-down) !important; background: color-mix(in srgb, var(--fv-down) 12%, var(--fv-surface)) !important; } .sp-face.is-wrong > i { color: var(--fv-down); }
@keyframes sp-flip { from { transform: rotateY(88deg); } to { transform: none; } }
@media (min-width: 641px) and (max-width: 1199px) {  /* tablette : le % passe sous le nom, qui garde sa place */
  .sp-race a { grid-template-columns: 1.2rem 30px minmax(0, 1fr); gap: .1rem .7rem; padding: .8rem 0; } .sp-race em, .sp-race img { grid-row: span 2; } .sp-race strong { font-size: 1.15rem; }
}
@media (max-width: 1000px) { .sp-strip { grid-template-columns: repeat(4, minmax(0, 1fr)); } .sp-strip > div:nth-child(5) { border-left: 0; padding-left: 0; } .sp-strip > div:nth-child(n+5) { border-top: 1px solid var(--fv-line); }
  .sp-inf { grid-template-columns: 8rem auto minmax(0, 1fr); } .sp-inf-gap { grid-column: 3; margin-top: .6rem; } .sp-inf-val { min-width: 10rem; }
  .st-key-fvcards { grid-template-columns: repeat(2, minmax(0, 1fr)); } .st-key-fvcards button, .sp-face { height: 13rem; }
  .sp-heat-row { grid-template-columns: 7rem minmax(0, 1fr); } .sp-heat-row > div { gap: 2px; } .sp-heat-row i { font-size: .72rem; border-radius: 5px; } }
@media (max-width: 640px) {
  .sp { padding: 1.1rem 1rem; border-radius: 16px; } .sp-bubbles { padding: .7rem; } .sp-cloud.is-wide { display: none; } .sp-cloud.is-tall { display: block; }
  .sp-inf { grid-template-columns: minmax(0, 1fr) auto; gap: .5rem 1rem; } .sp-inf-val { min-width: 0; text-align: right; } .sp-inf-bar, .sp-inf-gap { grid-column: 1 / -1; margin: 0; } .sp-inf-bar { height: 1.7rem; }
  .sp-lead p { display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 4; overflow: hidden; }
  .sp-strip { grid-template-columns: repeat(2, minmax(0, 1fr)); } .sp-strip > div { padding: .55rem .7rem !important; } .sp-strip > div:nth-child(odd) { border-left: 0; padding-left: 0 !important; } .sp-strip > div:nth-child(n+3) { border-top: 1px solid var(--fv-line); }
  .sp-lead { padding: 1.4rem 0 1rem; } .sp-lead:has(.sp-photo:not(.is-broken)) { min-height: 26rem; border-radius: 16px; } .sp-lead:has(.sp-photo:not(.is-broken)) > div { padding: 1.2rem 1.1rem; } .sp-rest { grid-template-columns: minmax(0, 1fr); }
  .sp-big, .sp-preview { grid-template-columns: minmax(0, 1fr); } .sp-preview { min-height: 0; padding-bottom: 8.5rem; } .sp-preview > img { height: 8rem; } .sp-preview ul { margin: 0; } .sp-pre-main p { padding-right: 4.5rem; } .sp-pre-chg small { display: block; margin: 0; }
  .st-key-fvcards { gap: .6rem !important; } .st-key-fvcards button, .sp-face { height: 10.5rem; padding: .9rem !important; border-radius: 16px !important; } .st-key-fvcards button p { font-size: 1.05rem !important; }
  .st-key-fvcards button::before { left: .9rem; top: .7rem; font-size: 2.2rem; } .sp-face p { -webkit-line-clamp: 3; font-size: .78rem; } .sp-face b { font-size: 1rem; } .sp-face > i { left: .9rem; top: .8rem; }
  .sp-heat-row { grid-template-columns: minmax(0, 1fr); } .sp-heat-row > div { grid-template-columns: repeat(12, minmax(0, 1fr)); gap: 3px; } .sp-heat-row i { height: 2rem; } .sp-heat-row > b { padding: .5rem 0 .3rem; } .sp-heat-row.is-axis { display: none; }
  .sp-follow li { flex-direction: column; gap: .1rem; } .sp-follow .sp-head { padding-right: 5rem; }
}
@media (prefers-reduced-motion: reduce) { .sp-bub, .st-key-fvcards button { transition: none !important; transform: none !important; } .sp-face { animation: none; } }
</style>"""
