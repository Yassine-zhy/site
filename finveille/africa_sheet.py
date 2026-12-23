"""La fiche d'une valeur de Lagos, de la BRVM, de Nairobi ou de Casablanca (étape 50) : adresse fiche?s=BRVM:SNTS.

Ces bourses ne publient que la dernière séance (core/africa.py) : la fiche montre ce dernier cours, la courbe des
clôtures que le site enregistre jour après jour (storage.closes), et, pour un indice, ses valeurs.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

import scene3d
import theme
from core import storage
from theme import esc
from ui import load_africa

EXCHANGES = {  # préfixe du symbole : (nom de la bourse, devise, adresse officielle)
    "BRVM": ("BRVM (Abidjan)", "FCFA", "https://www.brvm.org"),
    "NGX": ("Bourse de Lagos (NGX)", "naira", "https://ngxgroup.com"),
    "NSE": ("Bourse de Nairobi (NSE)", "points", "https://www.nse.co.ke"),
    "CSE": ("Bourse de Casablanca", "MAD", "https://www.casablanca-bourse.com"),
}


def _rows(quotes) -> str:
    return "".join(
        f'<tr><td><a class="mk-link" href="{theme.fiche_url(q.symbol)}" target="_self">{esc(q.name)}</a></td>'
        f"<td>{theme.price(q.last)}</td><td>{theme.change(q.change, q.unit)}</td></tr>" for q in quotes)


def show(raw: str) -> None:
    symbol = raw.strip().upper()[:40]
    prefix = symbol.split(":", 1)[0]
    indices, stocks = load_africa()
    quote = next((q for q in indices + stocks if q.symbol == symbol), None)
    exchange, currency, site = EXCHANGES.get(prefix, ("Bourse africaine", "", ""))
    if quote is None:
        theme.page_header("Valeur introuvable", "Cette valeur n'est pas (ou plus) publiée par sa bourse, ou la source ne "
                          "répond pas pour le moment.")
        st.page_link("views/markets.py", label="Retour aux marchés africains", icon=":material/arrow_back:",
                     query_params={"view": "afrique"})
        return
    is_index = quote in indices
    if is_index:  # le niveau d'un indice est en points, pas dans la devise de la place
        currency = "points"
    session = quote.history.index[-1]
    theme.page_header(quote.name, f"{'Indice' if is_index else 'Action'} de la {exchange}, {esc(quote.group)}. "
                      f"Dernière séance publiée par la bourse, cours en {currency}.", scene="markets" if is_index else "company",
                      obj_data=None if is_index else scene3d.company_data(symbol, quote.name, quote.change))
    st.html('<div class="fv-kpis">'
            f'<div class="fv-kpi"><div class="fv-kpi-label">Dernier cours</div><div class="fv-kpi-value">{theme.price(quote.last)}</div>'
            f'<div class="fv-kpi-sub">{esc(currency)}</div></div>'
            f'<div class="fv-kpi"><div class="fv-kpi-label">Séance</div><div class="fv-kpi-value">{theme.change(quote.change, quote.unit)}</div>'
            f'<div class="fv-kpi-sub">veille : {theme.price(quote.previous)}</div></div>'
            f'<div class="fv-kpi"><div class="fv-kpi-label">Date de la séance</div><div class="fv-kpi-value">{session:%d/%m/%Y}</div>'
            f'<div class="fv-kpi-sub">{esc(exchange)} · cours : {esc(theme.freshness(quote))}</div></div></div>')

    days = storage.closes(symbol)
    theme.section("L'évolution", "clôtures enregistrées par FinVeille")
    if len(days) >= 3:
        frame = pd.DataFrame({"Cours": [c for _, c in days]}, index=pd.to_datetime([d for d, _ in days]))
        st.line_chart(frame, height=260)
    else:
        st.info(f"La {exchange} ne publie que la dernière séance : FinVeille enregistre le cours chaque jour, et la "
                f"courbe apparaîtra ici dès trois séances ({len(days)} pour l'instant).", icon=":material/timeline:")

    if is_index:
        members = sorted((q for q in stocks if q.symbol.startswith(prefix + ":")), key=lambda q: -q.change)
        if members:
            theme.section("Les valeurs de la bourse", f"{len(members)} valeurs, de la plus forte hausse à la plus forte baisse")
            st.html(theme.table(["Valeur", "Cours", "Séance"], _rows(members)))
    else:
        peers = [q for q in stocks if q.group == quote.group and q.symbol != symbol][:10]
        if peers:
            theme.section(f"Les autres valeurs : {quote.group}")
            st.html(theme.table(["Valeur", "Cours", "Séance"], _rows(peers)))
    left, right = st.columns(2)
    left.page_link("views/markets.py", label="Tous les marchés africains", icon=":material/arrow_back:",
                   query_params={"view": "afrique"})
    if site:
        right.link_button(f"Site de la {exchange}", site, icon=":material/open_in_new:")
