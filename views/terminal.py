"""Page « Terminal » : le poste de marché. Dense et toujours noir, comme un terminal financier professionnel : une
barre de commande (recherche), la barre des places (huit horloges, l'état des séances, l'indice de chaque place), le
moniteur (dix-huit mini-graphiques), puis des panneaux numérotés par un code court : la carte des marchés (MAP), les
secteurs (SEC) et les mouvements (MOV) du jour, le grand graphique (GRP) et les dépêches (NWS), et quatre tableaux
(IDX, FX, AFR, CRY).

La carte est une carte de chaleur rectangulaire (« treemap ») où chaque valeur est un rectangle dont la surface suit la
capitalisation (compressée) et la couleur la séance du jour (static/fv3d/marketmap.js). Elle est du DOM, sans contexte
WebGL : quand son conteneur est remplacé, marketmap.js la redessine dans le nouveau, sur le même onglet, et les couleurs
changent en douceur.

Chaque panneau est un fragment rafraîchi chaque minute (`st.fragment`). Chacun lit les mêmes fonctions de `ui` que les
autres pages (cache, repli sur les dernières valeurs connues) : aucun appel de plus à Yahoo, sauf l'historique du grand
graphique (`load_history`, gardé 15 minutes). Un panneau dont la source ne répond pas affiche « — données
indisponibles ». Le style et le HTML des panneaux sont dans terminal_panels.py."""

from datetime import datetime, timezone

import streamlit as st

from terminal_panels import (
    CHART_HISTORY,
    CHART_PERIODS,
    EMPTY,
    MAP_LOADER,
    MAP_VERSION,
    NEWS_ROWS,
    STYLE,
    africa_html,
    chart_frame,
    crypto_html,
    date_html,
    directory,
    every_stock,
    fx_html,
    graph_stats_html,
    head_html,
    hits_html,
    indices_html,
    market_map_data,
    market_map_html,
    monitor_html,
    monitor_items,
    movers_html,
    news_html,
    places_html,
    price_chart,
    sectors_html,
)
from ui import (
    api_keys,
    load_africa,
    load_articles,
    load_cac40,
    load_crypto,
    load_euro_rates,
    load_history,
    load_place,
    load_quotes,
    load_world,
)

DEFAULT_INSTRUMENT = "S&P 500"
DEFAULT_PERIOD = "6M"


@st.fragment(run_every=60)
def places_panel() -> None:
    st.html(places_html(datetime.now(timezone.utc), load_quotes(), load_africa()[0]))


@st.fragment(run_every=60)
def monitor_panel() -> None:
    st.html(monitor_html(load_quotes()))


@st.fragment(run_every=60)
def sectors_panel() -> None:
    st.html(sectors_html(load_place("usa")[1]))


@st.fragment(run_every=60)
def movers_panel() -> None:
    st.html(movers_html(every_stock(
        load_world(), load_place("usa")[1], load_place("canada")[1], load_cac40(), load_africa()[1]
    )))


@st.fragment(run_every=60)
def chart_panel() -> None:
    """Le grand graphique : un instrument du moniteur et une période. Les deux réglages ne relancent que ce fragment ; les
    quatre périodes viennent du même historique de cinq ans (un seul appel, gardé 15 minutes)."""
    items = monitor_items(load_quotes())
    if not items:
        st.html(EMPTY)
        return
    codes = {quote.name: code for code, quote in items}
    quotes = {quote.name: quote for _, quote in items}
    names = list(codes)
    with st.container(horizontal=True, vertical_alignment="center", key="tm_chart_ctl"):
        name = st.selectbox(
            "Instrument", names, index=names.index(DEFAULT_INSTRUMENT) if DEFAULT_INSTRUMENT in names else 0,
            format_func=lambda n: f"{codes[n]}  {n}", key="tm_chart_name", label_visibility="collapsed",
        )
        period = st.segmented_control(
            "Période", [label for label, _ in CHART_PERIODS], default=DEFAULT_PERIOD, key="tm_chart_period",
            label_visibility="collapsed",
        ) or DEFAULT_PERIOD
    quote = quotes[name]
    frame = chart_frame(load_history(quote.symbol, CHART_HISTORY), period)
    if frame is None:
        st.html(EMPTY)
        return
    st.html(graph_stats_html(name, quote, frame, period))
    st.altair_chart(
        price_chart(frame, name), theme=None, width="stretch",
        alt=f"Cours de {name} sur {period} avec sa moyenne mobile à 50 jours : de {frame['close'].iloc[0]:.2f} à "
            f"{frame['close'].iloc[-1]:.2f}.",
    )


@st.fragment(run_every=60)
def map_panel() -> None:
    """La carte des marchés : les cours sont ceux, en cache, des autres panneaux. Ses six marchés se chargent ici, dans
    le fragment : la barre de commande, la barre des places et le moniteur s'affichent sans les attendre. Le conteneur
    change, marketmap.js le redessine (même onglet, couleurs en transition)."""
    st.html(market_map_html(market_map_data(
        load_world(), load_cac40(), load_africa()[1], load_crypto()[0], load_place("usa")[1], load_place("canada")[1]
    )))


@st.fragment(run_every=60)
def indices_panel() -> None:
    st.html(indices_html(load_quotes()))


@st.fragment(run_every=60)
def fx_panel() -> None:
    st.html(fx_html(load_quotes(), load_euro_rates()))


@st.fragment(run_every=60)
def africa_panel() -> None:
    st.html(africa_html(load_africa()[1]))


@st.fragment(run_every=60)
def crypto_panel() -> None:
    st.html(crypto_html(load_crypto()[0]))


@st.fragment(run_every=60)
def news_panel() -> None:
    st.html(news_html(load_articles(api_keys())[0]))


# --- La page --------------------------------------------------------------------------------------------------------

# Charge static/fv3d/marketmap.js, qui dessine les cartes de la page et tient les horloges à jour (un composant sans
# élément visible)
st.components.v2.component("fvmap", js=MAP_LOADER, isolate_styles=False)(key="tm_map_loader", data={"v": MAP_VERSION})
st.html(STYLE)
with st.container(key="fvterm"):
    with st.container(horizontal=True, vertical_alignment="center", key="tm_cmd"):
        st.html('<span class="tm-prompt" aria-hidden="true">FINV›</span>', width="content")
        query = st.text_input(
            "Rechercher une valeur",
            key="tm_query",
            label_visibility="collapsed",
            max_chars=60,
            placeholder="Rechercher une valeur : Apple, LVMH, Sonatel, BTC…",
        )
        st.html(date_html(datetime.now(timezone.utc)), width="content")
    hits = st.container()  # rempli plus bas, une fois les valeurs chargées (la barre s'affiche sans les attendre)
    places_panel()
    if len(query.strip()) >= 2:  # hors de tout fragment : la recherche trouve les valeurs de la carte (cours en cache)
        known = directory(
            load_world(), load_cac40(), load_africa()[1], load_crypto()[0], load_place("usa")[1],
            load_place("canada")[1],
        )
        hits.html(hits_html(query, known))

    with st.container(key="tm_p_mon"):
        st.html(head_html("MON", "Moniteur", "dernier mois · pointillés : clôture de la veille"))
        monitor_panel()

    with st.container(key="tm_r_map"):
        with st.container(key="tm_p_map"):
            st.html(head_html("MAP", "Carte des marchés", "séance du jour · surface : capitalisation"))
            map_panel()
        with st.container(key="tm_side"):
            with st.container(key="tm_p_sec"):
                st.html(head_html("SEC", "Secteurs", "États-Unis · moyenne du jour"))
                sectors_panel()
            with st.container(key="tm_p_mov"):
                st.html(head_html("MOV", "Mouvements", "hausses et baisses du jour"))
                movers_panel()

    with st.container(key="tm_r_chart"):
        with st.container(key="tm_p_chart"):
            st.html(head_html("GRP", "Graphique", "clôtures quotidiennes"))
            chart_panel()
        with st.container(key="tm_p_nws"):
            st.html(head_html("NWS", "Dépêches", f"les {NEWS_ROWS} dernières"))
            news_panel()

    with st.container(key="tm_r_tab"):
        with st.container(key="tm_p_idx"):
            st.html(head_html("IDX", "Indices monde", "séance"))
            indices_panel()
        with st.container(key="tm_p_fx"):
            st.html(head_html("FX", "Devises", "pour 1 unité"))
            fx_panel()
        with st.container(key="tm_p_afr"):
            st.html(head_html("AFR", "Afrique", "hausses et baisses"))
            africa_panel()
        with st.container(key="tm_p_cry"):
            st.html(head_html("CRY", "Crypto", "en euros"))
            crypto_panel()
