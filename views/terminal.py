"""Page « Terminal » : le poste de marché. Dense et toujours noir, comme un terminal financier professionnel : une
barre de commande (recherche, heures des places), le bandeau des indices, puis des panneaux numérotés par un code
court (IDX, FX, AFR, CRY, NWS) autour de la carte des marchés (MAP), une carte de chaleur rectangulaire (« treemap »)
où chaque valeur est un rectangle dont la surface suit la capitalisation et la couleur la séance du jour
(static/fv3d/marketmap.js).

Les panneaux chiffrés, les dépêches et la carte se rafraîchissent chaque minute (`st.fragment`). La carte est du DOM,
sans contexte WebGL : quand son conteneur est remplacé, marketmap.js la redessine dans le nouveau, sur le même onglet,
et les couleurs changent en douceur. Chaque panneau lit les mêmes fonctions de `ui` que les autres pages (cache, repli
sur les dernières valeurs connues) et affiche « — données indisponibles » quand sa source ne répond pas. Le style et le
HTML des panneaux sont dans terminal_panels.py."""

from datetime import datetime, timezone

import streamlit as st

import scene3d
from terminal_panels import (
    MAP_LOADER,
    MAP_VERSION,
    NEWS_ROWS,
    STYLE,
    africa_html,
    clocks_html,
    coins_html,
    crypto_html,
    directory,
    fx_html,
    globe_html,
    head_html,
    hits_html,
    indices_html,
    market_map_data,
    market_map_html,
    news_html,
    tape_html,
)
from ui import (
    api_keys,
    load_africa,
    load_articles,
    load_cac40,
    load_crypto,
    load_euro_rates,
    load_place,
    load_quotes,
    load_world,
)


@st.fragment(run_every=60)
def tape() -> None:
    if markup := tape_html(load_quotes()):
        st.html(markup)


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
def map_panel() -> None:
    """La carte des marchés : les cours sont ceux, en cache, des autres panneaux. Ses six marchés se chargent ici, dans
    le fragment, et non plus avant la page : les panneaux de gauche, la barre de commande et les dépêches s'affichent
    sans les attendre. Le conteneur change, marketmap.js le redessine (même onglet, couleurs en transition)."""
    st.html(market_map_html(market_map_data(
        load_world(), load_cac40(), load_africa()[1], load_crypto()[0], load_place("usa")[1], load_place("canada")[1]
    )))


@st.fragment(run_every=60)
def news_panel() -> None:
    st.html(news_html(load_articles(api_keys())[0]))


# --- La page --------------------------------------------------------------------------------------------------------

scene3d.page("terminal")  # charge le moteur des maquettes (le globe et les pièces)
# Charge static/fv3d/marketmap.js, qui dessine les cartes de la page (un composant sans élément visible)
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
        st.html(clocks_html(datetime.now(timezone.utc)), width="content")
    hits = st.container()  # rempli plus bas, une fois les valeurs chargées (la barre s'affiche sans les attendre)
    tape()
    coins = load_crypto()[0]
    if len(query.strip()) >= 2:  # hors de tout fragment : la recherche trouve les valeurs de la carte (cours en cache)
        known = directory(
            load_world(), load_cac40(), load_africa()[1], coins, load_place("usa")[1], load_place("canada")[1]
        )
        hits.html(hits_html(query, known))

    with st.container(key="tm_grid"):
        with st.container(key="tm_left"):
            with st.container(key="tm_p_idx"):
                st.html(head_html("IDX", "Indices monde", "séance"))
                st.html(globe_html(scene3d.markers()))
                indices_panel()
            with st.container(key="tm_p_fx"):
                st.html(head_html("FX", "Devises", "pour 1 unité"))
                fx_panel()
        with st.container(key="tm_center"):
            with st.container(key="tm_p_map"):
                st.html(head_html("MAP", "Carte des marchés", "séance du jour · surface : capitalisation"))
                map_panel()
        with st.container(key="tm_right"):
            with st.container(key="tm_p_afr"):
                st.html(head_html("AFR", "Afrique", "hausses et baisses"))
                africa_panel()
            with st.container(key="tm_p_cry"):
                st.html(head_html("CRY", "Crypto", "en euros"))
                st.html(coins_html(coins))
                crypto_panel()
    with st.container(key="tm_p_nws"):
        st.html(head_html("NWS", "Dépêches", f"les {NEWS_ROWS} dernières"))
        news_panel()
