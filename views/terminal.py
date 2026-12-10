"""Page « Terminal » : le poste de marché. Dense et toujours noir, comme un terminal financier professionnel : une
barre de commande (recherche, heures des places), le bandeau des indices, puis des panneaux numérotés par un code
court (IDX, FX, AFR, CRY, NWS) autour du cosmos des marchés (ORB), la scène 3D où chaque marché est une étoile et ses
entreprises des planètes en orbite (static/fv3d/cosmos.js).

Les panneaux chiffrés et les dépêches se rafraîchissent chaque minute (`st.fragment`) ; le cosmos reste hors des
fragments : sinon son contexte WebGL serait recréé à chaque rafraîchissement. Chaque panneau lit les mêmes fonctions
de `ui` que les autres pages (cache, repli sur les dernières valeurs connues) et affiche « — données indisponibles »
quand sa source ne répond pas. Le style et le HTML des panneaux sont dans terminal_panels.py."""

from datetime import datetime, timezone

import streamlit as st

import scene3d
from terminal_panels import (
    LEGEND,
    NEWS_ROWS,
    STYLE,
    africa_html,
    clocks_html,
    coins_html,
    cosmos_data,
    cosmos_html,
    crypto_html,
    directory,
    fx_html,
    globe_html,
    head_html,
    hits_html,
    indices_html,
    news_html,
    tape_html,
)
from ui import api_keys, load_africa, load_articles, load_cac40, load_crypto, load_euro_rates, load_quotes, load_world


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
def news_panel() -> None:
    st.html(news_html(load_articles(api_keys())[0]))


# --- La page --------------------------------------------------------------------------------------------------------

scene3d.page("terminal")  # charge le moteur des maquettes
st.html(STYLE)
with st.container(key="fvterm"):
    with st.container(horizontal=True, vertical_alignment="center", key="tm_cmd"):
        st.html('<span class="tm-prompt" aria-hidden="true">FINV›</span>', width="content")
        query = st.text_input(
            "Rechercher une valeur",
            key="tm_query",
            label_visibility="collapsed",
            max_chars=60,
            placeholder="Rechercher une valeur : LVMH, Sonatel, BTC…",
        )
        st.html(clocks_html(datetime.now(timezone.utc)), width="content")
    hits = st.container()  # rempli plus bas, une fois les valeurs chargées (la barre s'affiche sans les attendre)
    tape()
    # Hors de tout fragment : ces cours alimentent le cosmos (les mêmes, en cache, que ceux des panneaux)
    world, cac40, (_, africa_stocks), (coins, _) = load_world(), load_cac40(), load_africa(), load_crypto()
    if len(query.strip()) >= 2:
        hits.html(hits_html(query, directory(world, cac40, africa_stocks, coins)))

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
            with st.container(key="tm_p_orb"):
                st.html(head_html("ORB", "Le cosmos des marchés", "glisser : tourner"))
                st.html(cosmos_html(cosmos_data(world, cac40, africa_stocks, coins)))
                st.html(LEGEND)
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
