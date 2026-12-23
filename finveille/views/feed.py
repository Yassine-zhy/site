"""Page « Le fil » : la une, les tendances, le fil en continu et ses chiffres."""

from collections import Counter
from datetime import datetime, timedelta, timezone

import streamlit as st

import scene3d
import theme
from core import analytics, capacity, images, storage
from core.aggregator import filter_region, only_french, prefer_french
from core.config import API_KEYS, CATEGORIES, REGIONS
from core.filters import filter_articles
from core.market import PLACES, align_session, resolve_view
from newsletter import newsletter_form
from theme import esc
from ui import (LAST_GOOD, NO_STATUS, api_keys, article_card, current_user, favicons, flush_toast, hero_quotes,
                known_africa, known_cac40, known_world, load_africa, load_articles, load_place, load_world, load_trends, setting, warm_cac40)

user = current_user()  # None : visiteur non connecté (il voit le fil, sans favoris ni « lu »)
PAGE_SIZE = setting(user, "page_size", 20)  # nombre d'articles affichés par « page » (réglable)


def show_more():
    """Appelée au clic sur « Afficher plus » : on agrandit la fenêtre d'articles visibles."""
    st.session_state.visible_count += PAGE_SIZE


def place_from_url(value) -> str:
    """La zone du film demandée par le paramètre d'adresse `place` ; le monde si elle est absente ou inconnue."""
    place = resolve_view(value, "monde")
    return place if place in theme.FILM_ZONES else "monde"


def keep_place() -> None:
    """Le choix de la zone ne se désélectionne pas : un clic sur la zone choisie revient au monde."""
    if st.session_state.story_place is None:
        st.session_state.story_place = "monde"


def keep_sort() -> None:
    if st.session_state.film_sort is None:
        st.session_state.film_sort = "jour"


def search_for(term: str) -> None:
    """Clic sur une tendance : on la recherche (entre guillemets si elle contient plusieurs mots)."""
    st.session_state.feed_query = f'"{term}"' if " " in term else term


if "visible_count" not in st.session_state:
    st.session_state.visible_count = PAGE_SIZE

# Une recherche dans l'adresse (`/?q=inflation`) : les sujets du brief et les liens partagés arrivent dessus
asked = " ".join((st.query_params.get("q") or "").split())[:80]
if asked and st.session_state.get("feed_asked") != asked:
    st.session_state.feed_asked = asked
    search_for(asked)

keys = api_keys()
articles, errors, fetched_at = load_articles(keys)


# --- Le décor 3D : une ambiance derrière la page ; la ville du CAC 40 est une maquette dans le récit (guide 33) -----
scene3d.page("feed")


# --- Le récit de la séance (guide 32) : l'indice de la place choisie (le CAC 40 par défaut), sa plus forte hausse, sa
# plus forte baisse, l'histoire du jour. Rempli plus bas, une fois la une connue ; les horloges des places tournent dans
# le navigateur (motion.js). La place suit l'adresse (`?place=canada`), comme la page Marchés avec `?view=`.
story = st.empty()  # l'affiche, tout en haut ; le choix de la place juste dessous
# Un seul bouton pour la zone et le tri du film (étape 44) : sur téléphone, deux rangées de choix prenaient l'écran
film_zone = st.session_state.get("story_place") or place_from_url(st.query_params.get("place"))
film_sort = st.session_state.get("film_sort") or "jour"
with st.container(horizontal=True, vertical_alignment="center", gap="small", key="fvplace"):
    with st.popover(f"{theme.FILM_ZONES[film_zone][0]} : {theme.FILM_SORTS[film_sort].lower()}", icon=":material/public:",
                    help="Choisir la zone et le classement des entreprises du jour"):
        choice = st.segmented_control(
            "Zone", options=list(theme.FILM_ZONES), format_func=lambda key: theme.FILM_ZONES[key][0],
            key="story_place", default=place_from_url(st.query_params.get("place")), on_change=keep_place,
        )
        sort = st.segmented_control(
            "Classement", options=list(theme.FILM_SORTS), format_func=lambda key: theme.FILM_SORTS[key],
            key="film_sort", default="jour", on_change=keep_sort,
        ) or "jour"
place = choice or "monde"  # on ne peut pas désélectionner : le monde revient
if st.query_params.get("place") != (None if place == "monde" else place):  # le monde est la zone par défaut
    if place == "monde":
        del st.query_params["place"]
    else:
        st.query_params["place"] = place

# --- Barre d'outils : recherche, filtres, actualisation -----------------------------------------
with st.container(horizontal=True, vertical_alignment="center", gap="small", key="fvtoolbar"):
    query = st.text_input(
        "Rechercher", key="feed_query", label_visibility="collapsed", icon=":material/search:", width="stretch",
        placeholder='Rechercher : inflation, Nvidia, "banque centrale", -crypto, source:cnbc…',
        help='Mots-clés (tous doivent apparaître), "expression exacte", -mot pour exclure, source:nom pour une source',
    )
    # les filtres du fil, rassemblés : régions, rubriques, sources, affichage (le nombre de filtres actifs sur le bouton)
    wanted = (st.session_state.get("feed_region") not in (None, "tout")) + len(st.session_state.get("feed_categories") or []) \
        + bool(st.session_state.get("feed_sources"))
    with st.popover(f"Filtres ({wanted})" if wanted else "Filtres", icon=":material/tune:"):
        region = st.segmented_control(
            "Région", options=["tout", *REGIONS], format_func=lambda key: "Tout" if key == "tout" else REGIONS[key],
            default="tout", key="feed_region",
        ) or "tout"  # on ne peut pas désélectionner : « Tout » revient
        categories = st.pills(
            "Rubriques", options=list(CATEGORIES), format_func=lambda key: CATEGORIES[key], selection_mode="multi",
            default=setting(user, "default_categories", []), key="feed_categories",
        )
        sources = st.multiselect("Sources", options=sorted({a.source for a in articles}),
                                 placeholder="Toutes les sources", key="feed_sources")
        hide_read = st.toggle("Cacher les articles lus", value=setting(user, "hide_read", False), disabled=not user)
        show_hidden = st.toggle("Voir les articles masqués", disabled=not user)
        compact = st.toggle("Vue compacte", value=setting(user, "density", "confort") == "compact",
                            help="Une ligne par article, sans chapeau : idéal pour parcourir vite.")
        pictures_on = st.toggle("Photos des articles", value=setting(user, "show_images", True))
        if not user:
            st.caption("Connecte-toi pour garder des articles, les marquer comme lus ou les masquer.")
        active = sum(1 for name in API_KEYS if keys[name])
        st.caption(f"{active} API {"actives" if active > 1 else "active"} sur {len(API_KEYS)}, "
                   + (f"{theme._plural(len(errors), 'source indisponible')} : " + " ; ".join(errors) if errors else
                      "toutes les sources répondent"))
        st.page_link("views/settings.py", label="Clés API et réglages", icon=":material/settings:")
    french = st.toggle("En français", value=st.query_params.get("langue") == "fr" or setting(user, "french_only", False),
                       key="feed_french")
    if st.button("Actualiser", icon=":material/refresh:", help="Interroger les sources maintenant"):
        load_articles.clear()
        st.rerun()

if french != (st.query_params.get("langue") == "fr"):   # le choix reste dans l'adresse : page rechargée, lien gardé en favori
    if french:
        st.query_params["langue"] = "fr"
    else:
        del st.query_params["langue"]

# --- Tendances : les sujets qui montent, cliquables ------------------------------------------------
if trends := load_trends(fetched_at, french)[:6]:  # calculées une fois par collecte, pour tous les visiteurs
    with st.container(horizontal=True, vertical_alignment="center", gap="small", key="fvtrends"):
        st.html('<span class="fv-trends-label">Tendances</span>', width="content")
        for term, count, before in trends:
            st.button(term[:1].upper() + term[1:], key=f"trend_{term}", type="tertiary", on_click=search_for, args=(term,),
                      help=f"{count} dépêches en 24 h ({'nouveau sujet' if before == 0 else f'{before} la veille'})")


def pick_tiles(candidates, photo, count=3, lead=None):
    """Les autres titres : des dépêches avec une vraie photo, de rubriques différentes si possible.

    Une rangée de vignettes reste homogène : avec au moins 2 photos, on ne garde que des vignettes illustrées ;
    sinon, toutes passent en version texte (aucune image de remplacement).
    """
    illustrated = []
    # parmi les dernières, les sujets qui comptent d'abord (banque centrale, grande entreprise…), puis les plus récentes
    for article in sorted(candidates[:40], key=analytics.weighty, reverse=True):  # photos du flux RSS sur 40, de partage sur 15
        # une histoire n'occupe qu'une place : ni celle de la une, ni deux vignettes sur le même sujet
        if photo(article) and not any(photo(article) == photo(other) or analytics.same_story(article, other)
                                      for other in ([lead] if lead else []) + illustrated):
            illustrated.append(article)
    chosen, categories = [], set()
    for article in illustrated:  # d'abord une par rubrique…
        if article.category not in categories:
            chosen.append(article)
            categories.add(article.category)
        if len(chosen) == count:
            return chosen
    chosen += [a for a in illustrated if a not in chosen][: count - len(chosen)]  # … puis les autres photos
    if len(chosen) >= 2:
        return chosen
    return candidates[:count]


def pick_lead(filtered):
    """La une : l'histoire reprise par le plus de sources depuis 12 h (sinon 24 h, sinon 48 h).

    Renvoie (article, nombre d'autres sources qui la reprennent, explication affichée sous le titre).
    """
    now = datetime.now(timezone.utc)
    for hours in (12, 24, 48):
        ranked = analytics.most_covered([a for a in filtered[:150] if a.published >= now - timedelta(hours=hours)])
        if ranked and ranked[0][1] > 0:
            lead, echoes = prefer_french(ranked)
            return lead, echoes, f"l'histoire la plus reprise depuis {hours} h"
    # Aucune histoire reprise (nuit, week-end) : la dernière dépêche qui a un vrai chapeau
    lead = next((a for a in filtered[:10] if len(a.summary or "") > 80), filtered[0])
    return lead, 0, "la dernière dépêche"


@st.cache_data(ttl=600, max_entries=64, show_spinner=False)
def lead_for(ids: tuple[str, ...]) -> tuple[str, int, str]:
    """La une d'une liste d'articles (comparer les titres deux à deux coûte cher) : calculée une seule fois pour
    tous les visiteurs qui voient la même liste, c'est-à-dire presque tous (sans filtre)."""
    by_id = {a.id: a for a in load_articles(keys)[0]}
    lead, echoes, why = pick_lead([by_id[i] for i in ids if i in by_id])
    return lead.id, echoes, why


# --- Le corps de la page : se met à jour tout seul toutes les 5 minutes --------------------
@st.fragment(run_every="5min")
def body(region, query, categories, sources, hide_read, show_hidden, compact, pictures_on, french):
    with capacity.QUEUE.slot():  # la mise à jour automatique passe aussi par la file d'attente (core/capacity.py)
        render_body(region, query, categories, sources, hide_read, show_hidden, compact, pictures_on, french)


def render_body(region, query, categories, sources, hide_read, show_hidden, compact, pictures_on, french):
    flush_toast()
    current, _, collected = load_articles(keys)  # la dernière collecte, refaite en fond toutes les 15 min
    statuses = storage.get_statuses(user) if user else {}

    def is_visible(article) -> bool:
        status = statuses.get(article.id, NO_STATUS)
        if status["is_hidden"]:
            return show_hidden  # un article masqué n'apparaît que si on le demande
        return not (hide_read and status["is_read"])

    pool = only_french(current) if french else current
    filtered = filter_articles(filter_region(pool, region), categories=categories, sources=sources, query=query)
    filtered = [article for article in filtered if is_visible(article)]

    with st.container():  # la une, sur toute la largeur
        if not filtered:
            theme.section("Aucun résultat")
            st.info("Aucun article ne correspond à ces filtres. Essaie un autre mot-clé ou retire un filtre.")
            return
        lead_id, echoes, why = lead_for(tuple(a.id for a in filtered[:150]))
        lead = next((a for a in filtered if a.id == lead_id), filtered[0])
        others = [a for a in filtered if a is not lead]
        # Les photos : celle du flux RSS, sinon l'image de partage de la page de l'article (og:image), cherchée
        # pour la une et les candidats aux vignettes. Sans photo, l'article s'affiche sans image.
        pictures = {}
        if pictures_on:
            wanted = [a.url for a in [lead, *others[:15]] if not a.image]
            waiting = st.empty()
            if not images.all_known(wanted):  # vraie attente (pages jamais lues) : un squelette plutôt qu'un vide
                waiting.html(theme.feed_skeleton())
            with capacity.QUEUE.released():  # attente réseau : on laisse sa place dans la file
                pictures = images.share_images(wanted)
            waiting.empty()

        def photo(article):
            return (article.image or pictures.get(article.url)) if pictures_on else None

        tiles = pick_tiles(others, photo, 5, lead) if not compact else []
        tiles = tiles if len(tiles) == 5 else tiles[:2]  # deux rangées pleines, ou une seule
        theme.section("À la une", why)
        with st.container(key="fvmosaic" if len(tiles) >= 2 else "fvalone"):
            article_card(lead, statuses.get(lead.id, NO_STATUS), key_prefix="feed", lead=True, user=user,
                         echoes=echoes, show_image=pictures_on, image=photo(lead))
            for article in tiles:
                article_card(article, statuses.get(article.id, NO_STATUS), key_prefix="feed", tile=True,
                             user=user, show_image=pictures_on, image=photo(article))

    if not user:
        st.html(theme.first_steps_html())  # montré par le navigateur, aux premières visites seulement (installStart)

    main, rail = st.columns([2.6, 1], gap="large")
    with rail:
        rail_blocks(filtered, collected)
    with main:
        rest = [a for a in others if a not in tiles]
        theme.section("En continu", f"{len(filtered)} dépêches")
        with st.container(key="fvpanel_feed"):
            for article in rest[: st.session_state.visible_count]:
                article_card(article, statuses.get(article.id, NO_STATUS), key_prefix="feed", compact=compact,
                             user=user, show_image=pictures_on)
        if len(rest) > st.session_state.visible_count:
            st.button("Afficher plus", on_click=show_more, width="stretch")


def rail_blocks(filtered, collected):
    """La colonne de droite : le fil en chiffres."""
    by_category = Counter(article.category for article in filtered)
    top = max(by_category.values(), default=1)
    total = sum(by_category.values()) or 1
    bars = "".join(
        f'<li title="{esc(label)} : {by_category[key]} dépêches ({by_category[key] / total:.0%})">'
        f'{theme.category_tag(key, label)}'
        f'<span class="fv-track"><i style="--c:{theme.CATEGORY_COLORS[key]};width:{by_category[key] / top:.0%}"></i></span>'
        f'<span class="fv-num">{by_category[key]}</span></li>'
        for key, label in CATEGORIES.items()
    )
    sources = Counter(article.source for article in filtered).most_common(8)
    domains = {article.source: article.url for article in filtered}
    icons = favicons(domains[name] for name, _ in sources)  # logos récupérés par le serveur, en parallèle
    source_rows = "".join(
        f'<li><img src="{theme.favicon_url(domains[name], icons)}" alt="" loading="lazy"><span>{esc(name)}</span>'
        f"<span>{count}</span></li>"
        for name, count in sources
    )
    st.html(
        theme.card(f'<ul class="fv-bars">{bars}</ul>', "Par rubrique", f"{total} dépêches")
        + theme.card(f'<ul class="fv-sources">{source_rows}</ul>', "Sources les plus actives")
        + f'<p class="fv-note" style="margin-top:.9rem">Collecte de {theme.clock(collected)}. La page vérifie les '
        "nouveautés toutes les 5 minutes ; les sources sont interrogées au plus toutes les 15 minutes.</p>"
    )


def known_place(key: str):
    """Les cours d'une place (indice, valeurs) déjà en mémoire (aucun appel réseau), ou None si personne ne les a
    demandés. Même clé que `ui.load_place`."""
    return LAST_GOOD.get(f"place|{(key,)!r}")


def tell(place: str, index, quotes) -> None:
    """L'affiche de la place (theme.poster_html), avec la une du moment (la même que dans le fil, calculée une fois pour tous les
    visiteurs). Au Canada, la une est cherchée parmi les dépêches canadiennes, aux États-Unis parmi celles du monde."""
    # L'indice et ses valeurs viennent de deux téléchargements : on les ramène à la même séance
    if place not in ("monde", "afrique"):  # monde, Afrique : chaque valeur garde sa dernière séance (Tokyo ferme avant New York)
        index, quotes, _ = align_session(index, list(quotes or []))
    region = {"canada": "ca", "usa": "monde"}.get(place)
    pool = (filter_region(articles, region) if region else articles) or articles
    lead = echoes = None
    if pool:
        lead_id, echoes, _ = lead_for(tuple(a.id for a in pool[:150]))
        lead = next((a for a in pool if a.id == lead_id), pool[0])
    with story:
        markets = hero_quotes("^GSPC", "^STOXX50E", "BTC-USD", "EURUSD=X", "GC=F")
        film = theme.film_html(index, quotes, place=place, sort=sort, markets=markets)  # les titres : la mosaïque, juste dessous
        if film:
            st.html(film)
        elif place in ("monde", "afrique"):  # les cours arrivent (load_world, load_africa, plus bas)
            st.html('<div class="fv-story-wait" role="status"><p>Chargement des cours…</p></div>')
        else:  # sans les cours des valeurs : l'affiche, qui se contente de l'indice
            others = hero_quotes(*theme.POSTER_OTHERS.get(place, theme.POSTER_OTHERS["france"]))
            st.html(theme.poster_html(index, quotes, others, lead, echoes or 0, place=place))


if place == "monde":
    tell(place, None, known_world())
elif place == "afrique":
    tell(place, None, known_africa()[1])
elif place == "france":
    tell(place, next(iter(hero_quotes("^FCHI")), None), known_cac40())
elif (known := known_place(place)) is not None:
    tell(place, *known)
else:  # première visite de cette place : le récit garde sa hauteur pendant que les cours arrivent
    with story:
        st.html('<div class="fv-story-wait" role="status"><p>Chargement des cours : '
                f"{esc(PLACES[place][0])}…</p></div>")
body(region, query, categories, sources, hide_read, show_hidden, compact, pictures_on, french)

# Une fois la page affichée, les cours de la place, frais : le récit et les couleurs des tours suivent les séances.
# Avant, les cours déjà en mémoire étaient repris tels quels pendant 24 h (LAST_GOOD) : le récit donnait le
# pourcentage de la veille. load_cac40 et load_place sont en cache (1 et 15 minutes) : le réseau n'est appelé qu'à
# leur expiration, et le récit n'est redessiné que si les cours ont changé.
def _sessions(quotes) -> list:
    return [(q.symbol, q.last, q.previous, str(q.history.index[-1])) for q in quotes or [] if q is not None]


if place == "monde":
    known = known_world()
    with capacity.QUEUE.released():
        with st.container(key="fvquiet"):
            world = load_world()
    if world and _sessions(world) != _sessions(known):
        tell(place, None, world)
elif place == "afrique":
    known = known_africa()[1]
    with capacity.QUEUE.released():
        with st.container(key="fvquiet"):
            africa_stocks = load_africa()[1]
    if africa_stocks and _sessions(africa_stocks) != _sessions(known):
        tell(place, None, africa_stocks)
elif place == "france":
    known = known_cac40()
    with capacity.QUEUE.released():  # attente réseau : on laisse sa place dans la file
        cac40 = warm_cac40()
    if cac40 and _sessions(cac40) != _sessions(known):
        tell(place, next(iter(hero_quotes("^FCHI")), None), cac40)
else:
    known = known_place(place)
    with capacity.QUEUE.released():
        with st.container(key="fvquiet"):  # le conteneur « fvquiet » cache l'indicateur de chargement (theme.py)
            data = load_place(place)
    if known is None or _sessions([data[0], *data[1]]) != _sessions([known[0], *known[1]]):
        tell(place, *data)

# Où aller ensuite : les pages du site, chacune avec son objet (étape 63)
theme.section("Explorer FinVeille")
st.html(theme.shortcuts_html(("markets", "brief", "assistant", "crypto", "simulators", "quiz")))

# En bas de page, discret : recevoir le brief du matin par e-mail (rien n'est affiché sans service d'envoi d'e-mails)
newsletter_form("feed")
