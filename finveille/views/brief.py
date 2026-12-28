"""Page « Le brief » : l'édition du jour, rédigée automatiquement, à lire en deux minutes."""

from datetime import date, datetime, timedelta, timezone
from urllib.parse import quote

import streamlit as st

import showpieces
import scene3d
import theme
from core import analytics, assistant, capacity, images, storage
from core.brief import (HEADLINE_INSTRUMENTS, Brief, front_page, is_current, market_brief, session_days, told_stories,
                        upcoming_events)
from core.config import CATEGORIES
from core.glossary import GLOSSARY, term_of_the_day
from newsletter import handle_links, newsletter_form
from theme import esc
from ui import (
    ai_enabled,
    api_keys,
    complete_ai,
    current_user,
    load_articles,
    load_calendar,
    load_quotes,
    load_symbol_quotes,
    load_trends,
)

handle_links()  # ?abonnement=<jeton> confirme l'inscription au brief, ?desabonnement=<jeton> l'efface

now = datetime.now(timezone.utc)
articles, _, collected = load_articles(api_keys())
recent = [a for a in articles if a.published >= now - timedelta(hours=24)]
quotes = {q.symbol: q for q in load_quotes()}

# --- Les marchés en une phrase --------------------------------------------------------------
today = now.astimezone(theme.DISPLAY_TZ).date()
market = market_brief(quotes.values(), today)  # chaque séance est datée : le lundi matin, celle de Wall Street a trois jours

# --- À la une : dans chaque rubrique, l'histoire la plus importante, jamais deux fois la même ------
headlines = front_page(recent, CATEGORIES, now)

# --- Sujets qui montent ------------------------------------------------------------------------
topics = [t for t in load_trends(collected, True) if t[1] > t[2]]  # en français, plus cités que la veille ; calculés une fois par collecte, pour tous les visiteurs

# --- Mes entreprises (suivis + portefeuille) et leur agenda --------------------------------------
user = current_user()  # le brief est public ; « Mes entreprises » n'apparaît que pour un utilisateur connecté
mine = {f["value"]: f["label"] for f in storage.list_follows(user, "company")} if user else {}
mine |= {p["symbol"]: p["label"] for p in (storage.list_positions(user) if user else []) if p["symbol"] not in mine}
my_quotes = load_symbol_quotes(tuple(sorted(mine)))
companies = [(mine[s], q.change) for s, q in my_quotes.items() if s in mine]
agenda = upcoming_events({symbol: load_calendar(symbol) for symbol in mine}, mine, date.today())

word = term_of_the_day()
brief = Brief(
    date_label=theme.fr_date(now.astimezone(theme.DISPLAY_TZ)),
    market=market,
    headlines=[(label, a.title, a.source, a.url) for label, a, _ in headlines],
    topics=topics,
    companies=[(name, theme.signed(change)) for name, change in companies],
    agenda=[(f"{theme.fr_day(day)}", event) for day, event in agenda],
    word=(word, GLOSSARY[word][1]),
)

# --- Affichage -----------------------------------------------------------------------------------
minutes = max(1, round(len(brief.to_markdown().split()) / 220))  # environ 220 mots lus par minute
theme.page_header("Le brief du jour", "L'essentiel de l'actualité financière, rédigé automatiquement à partir du fil.",
                  eyebrow="Actualité", accent="du jour.", art="brief",
                  extra=f'<dl class="fv-edition"><div><dt>Édition du</dt><dd>{esc(theme.fr_day(now.astimezone(theme.DISPLAY_TZ)))}</dd></div>'
                        f"<div><dt>Dépêches lues</dt><dd>{len(recent)}</dd></div><div><dt>Lecture</dt><dd>{minutes} min</dd></div></dl>")

# --- La première page : la manchette des marchés, l'histoire la plus reprise en très grand, les autres dessous (étape 66)
stories = sorted(headlines, key=lambda item: (item[2], analytics.weighty(item[1])), reverse=True)
wanted = [a.url for _, a, _ in stories if not a.image]
with capacity.QUEUE.released():  # attente réseau : on laisse sa place dans la file
    pictures = images.share_images(wanted) if wanted else {}
stories.sort(key=lambda item: not (item[1].image or pictures.get(item[1].url)))  # une histoire illustrée ouvre la page
keys = {label: key for key, label in CATEGORIES.items()}
days = session_days(quotes.values())


def session_note(symbol: str) -> str:
    """Sous chaque cours de la manchette, le jour de sa séance : « jeu. 24 déc. », ou « aujourd'hui »."""
    day = days.get(symbol)
    if day is None:
        return ""
    return "aujourd'hui" if is_current(symbol, day, today) else f"{theme._DAYS[day.weekday()][:3]}. {day.day} {theme._MONTHS_SHORT[day.month - 1]}"


st.html(showpieces.STYLE + showpieces.front_html(
    [{"tag": theme.category_tag(keys[label], label), "title": a.title, "url": a.url, "source": a.source, "dek": a.summary,
      "when": theme.time_ago(a.published), "echoes": echoes, "image": images.sized(a.image or pictures.get(a.url), 1600 if not i else 800)}
     for i, (label, a, echoes) in enumerate(stories)],
    [(HEADLINE_INSTRUMENTS[s][1], theme.price(quotes[s].last), theme.change(quotes[s].change), session_note(s))
     for s in HEADLINE_INSTRUMENTS if s in quotes], market))
if not headlines:
    st.caption("Pas assez de dépêches sur les dernières 24 heures.")

# --- L'édito de l'IA : une seule rédaction par heure pour tout le site (mémoire partagée, core/assistant.py) -----
if ai_enabled() and recent:
    picked = [a for _, a, _ in headlines]
    picked += [head for head, _ in told_stories(recent, now) if head not in picked]  # les plus importantes, une fois chacune
    messages, sources = assistant.digest_messages(picked[: assistant.MAX_SOURCES], list(quotes.values()), now)

    def write_digest() -> dict:
        return complete_ai(messages, max_tokens=1000) | {"sources": [s.to_dict() for s in sources]}

    with st.spinner("L'IA rédige l'édito du jour…"):
        digest = assistant.ANALYSES.get_or_compute(f"digest|{now:%Y-%m-%d-%H}", write_digest)
    if digest["text"]:
        theme.section("L'édito de l'IA", "les histoires du jour, reliées entre elles")
        used = [assistant.Source(**s) for s in digest["sources"]]
        with st.container(key="fvdigest"):
            st.markdown(assistant.linkify(digest["text"], used))
        st.caption(f"Rédigé par {digest['engine']} à partir des dépêches, mis à jour chaque heure. Clique sur un "
                   "numéro pour lire la dépêche.")

left, right = st.columns([1.6, 1], gap="large")
with left:
    if companies:
        theme.section("Mes entreprises", "variation de la séance")
        rows = "".join(f"<li><span>{esc(name)}</span>{theme.change(change)}</li>"
                       for name, change in sorted(companies, key=lambda item: item[1], reverse=True))
        st.html(theme.card(f'<ul class="fv-ranking">{rows}</ul>'))
    theme.section("Les sujets qui montent", "24 h")
    if topics:
        most = max(max(count, before) for _, count, before in topics)
        items = "".join(
            f'<li><a href="/?q={quote(term)}" target="_self">{esc(term)}</a>'
            f'<span class="fv-topic-bar" aria-hidden="true"><i style="width:{count / most:.0%}"></i><u style="left:{before / most:.0%}"></u></span>'
            f"<small>{count} dépêches, {'nouveau' if before == 0 else f'{before} avant'}</small></li>"
            for term, count, before in topics
        )
        st.html(theme.card(f'<ol class="fv-topics">{items}</ol>'))
    else:
        st.caption("Aucun sujet ne se détache pour l'instant.")
with right:
    if agenda:
        theme.section("Agenda", "45 prochains jours")
        rows = "".join(f"<li><span>{esc(event)}</span><span>{theme.fr_day(day)}</span></li>" for day, event in agenda)
        st.html(theme.card(f'<ul class="fv-agenda">{rows}</ul>'))
    theme.section("Le mot du jour")
    st.html(f'<a class="fv-word is-brand" href="./glossary" target="_self"><small>{esc(GLOSSARY[word][0])}</small><h3>{esc(word)}</h3>'
            f'<p>{esc(GLOSSARY[word][1])}</p><img src="{esc(scene3d.picture("glossary") or "")}" alt="" loading="lazy">'
            "<span>Voir tout le glossaire</span></a>")

with st.container(horizontal=True, vertical_alignment="center", gap="medium"):
    st.download_button("Garder ce brief", data=brief.to_markdown().encode("utf-8"),
                       file_name=f"finveille-brief-{date.today().isoformat()}.md", mime="text/markdown",
                       icon=":material/download:", help="Un fichier texte (.md), qui s'ouvre partout.")
    st.caption("Brief généré automatiquement, sans conseil en investissement.")

# --- Recevoir le brief par e-mail (l'ancre permet le lien /brief#newsletter des pages pour Google) -----------------
st.html('<div id="newsletter"></div>')
newsletter_form("brief")
