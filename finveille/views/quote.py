"""Page « Fiche » : une valeur (action, indice, devise, matière première, taux), par son symbole Yahoo Finance.

Adresse : fiche?s=MC.PA. Sans symbole, ou avec un symbole que Yahoo ne connaît pas, la page propose de chercher une valeur.
"""

import json
from dataclasses import replace

import streamlit as st

import scene3d
import sheet
import theme
from core import company
from core.config import COMPANIES
from ui import api_keys, current_user, end_page, load_articles, load_history, load_symbol_quotes

st.html(sheet.STYLE)
_raw = st.query_params.get("s") or ""
if ":" in str(_raw):  # une valeur de Lagos, de la BRVM, de Nairobi ou de Casablanca : sa fiche africaine (étape 50)
    import africa_sheet

    africa_sheet.show(str(_raw))
    end_page()
symbol = company.normalize_symbol(st.query_params.get("s"))
user = current_user()
if symbol in theme.CRYPTO_IDS:  # les grandes cryptomonnaies ont leur page, avec la variation sur 24 h de tout le site
    st.switch_page("views/coin.py", query_params={"c": theme.CRYPTO_IDS[symbol]})

if symbol:
    sheet.prepare_quote(symbol)
    overview = sheet.load_overview(symbol)
    history = load_history(symbol, "5y")
    known = bool(overview) or (history is not None and not history.empty)
else:
    overview, known = {}, False

if not known:  # pas de symbole, ou un symbole inconnu de Yahoo : on propose de chercher
    theme.page_header("Chercher une valeur", "Une action, un indice, une devise, une matière première : tape un nom ou "
                      "un symbole pour ouvrir sa fiche (cours, graphique, indicateurs, performances).",
                      eyebrow="Marchés", accent="", scene="markets")
    if symbol:
        st.warning(f"Yahoo Finance ne connaît pas {theme.md_code(symbol)}, ou ne répond pas pour le moment. Vérifie le symbole "
                   "ou cherche la valeur par son nom.", icon=":material/search_off:")
    sheet.search_box()
    theme.section("Quelques fiches")
    st.html(sheet.shortcuts_html())
    end_page()

kind = company.quote_type(symbol, overview)
stock = company.is_stock(kind)
if stock:
    sheet.prepare_stock(symbol)
name = company.known_name(symbol) or company.tidy_name(overview) or symbol
currency = overview.get("currency", "")
unit = "pb" if symbol in company.RATE_SYMBOLS else "%"

# Le titre de l'onglet du navigateur : le nom de la valeur (st.set_page_config n'est permis qu'une fois, dans app.py)
# json.dumps n'échappe pas « </script> » : on remplace < > & par leur écriture \\u pour ne pas fermer la balise
title = json.dumps(f"{name}, FinVeille").replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
st.html(f"<script>document.title = {title};</script>", unsafe_allow_javascript=True)

crumbs, finder = st.columns([3, 2], gap="large", vertical_alignment="center")
crumbs.html(sheet.breadcrumb(symbol, name, kind))
with finder:
    sheet.search_box()

if stock:
    dek = ", ".join(part for part in (overview.get("longName"), symbol, overview.get("fullExchangeName"), company.SECTORS_FR.get(overview.get("sector"), overview.get("sector")),
                                      company.COUNTRIES_FR.get(overview.get("country"), overview.get("country"))) if part)
else:
    dek = f"Cours, graphique et performances de {name}, d'après Yahoo Finance (cours différés)."
# Le cours le plus frais (Finnhub en temps réel pour une action américaine, sinon Yahoo) : sa fraîcheur est dite sous
# le titre, et c'est lui qui s'affiche dans l'en-tête (l'historique, lui, s'arrête parfois une séance plus tôt)
fresh = load_symbol_quotes((symbol,), {symbol: name}, "Fiche").get(symbol)
header = [replace(fresh, unit=unit)] if fresh is not None else sheet.quote_for_header(symbol, name, unit)
theme.page_header(f"{name},", dek, eyebrow="Marchés", accent="la fiche complète." if stock else "en détail.",
                  quotes=header, scene="company" if stock else "markets",
                  obj_data=scene3d.company_data(symbol, name, header[0].change if header else None, company.sector_peers(symbol))
                  if stock else None)
if fresh is not None:
    small = {"GBp": " Il est en pence : 100 pence font 1 livre.", "ZAc": " Il est en cents : 100 cents font 1 rand."}.get(currency, "")
    st.caption(f"Cours : {theme.freshness(fresh).rstrip('.')}.{small}")
sheet.actions_row(symbol, name, user, stock)

if stock:
    names = [name, overview.get("shortName"), overview.get("longName"), *COMPANIES.get(symbol, ("", "", []))[2]]
    feed, _, _ = load_articles(api_keys())
    articles = company.related_news(feed, sheet.load_ticker_news(symbol), symbol, [n for n in names if n], limit=40)
    sheet.company_sheet(symbol, name, articles, user)
    sheet.performance_section(symbol)
    results, analysts = st.columns([1.5, 1], gap="large")
    with results:
        sheet.results_section(symbol, sheet.accounts_currency(symbol, overview))
    with analysts:
        sheet.analysts_section(symbol, overview, currency)
    sheet.dividends_section(symbol, overview, currency)
    sheet.news_section(articles[:8], symbol, user)
    sheet.peers_section(symbol)
else:
    unit = sheet.market_sheet(symbol, name, overview, kind)
    sheet.performance_section(symbol, unit)
    sheet.index_movers(symbol)
