"""Page « Simulateurs » : épargne, investissement (en une fois ou chaque mois), crédit immobilier et inflation."""

from datetime import date

import altair as alt
import streamlit as st

import showpieces
import theme
from core import simulators as sim
from core.macro import real_rate
from ui import company_choices, current_user, load_closes, load_macro

BLUE, ORANGE = theme.SERIES_COLORS[0], theme.SERIES_COLORS[1]  # palette validée (couleurs des séries, theme.py)
DCA_ASSETS = {
    "^GSPC": "S&P 500",
    "URTH": "MSCI World (ETF)",
    "^IXIC": "Nasdaq",
    "^FCHI": "CAC 40",
    "GC=F": "Or",
    "BTC-EUR": "Bitcoin",
}


def euros(value: float) -> str:
    return f"{theme.fr_number(value, 0)} €"


def kpis(items: list[tuple[str, str, str]]) -> None:
    """Les chiffres clés : (titre, valeur, précision). Le premier, le résultat, s'affiche en géant."""
    st.html(showpieces.STYLE + showpieces.big_number_html(items))


def chart(layer, key: str) -> None:
    with st.container(key=f"fvchart_{key}"):
        st.altair_chart(theme.french(layer.properties(background="transparent")), width="stretch")


# --- Épargne à intérêts composés -----------------------------------------------------------------


def inputs(*widths) -> list:
    """Les réglages d'un simulateur, côte à côte dans un seul panneau."""
    return st.container(key="fvbox_inputs").columns(list(widths), gap="medium")


def savings_view() -> None:
    a, b, c, d, e = inputs(1, 1, 1, 1, 1)
    initial = a.number_input("Capital de départ (€)", min_value=0, value=1_000, step=500)
    monthly = b.number_input("Versement mensuel (€)", min_value=0, value=200, step=50)
    rate = c.slider("Rendement annuel (%)", 0.0, 12.0, 5.0, 0.5, format="localized",
                    help="Ordres de grandeur historiques, avant inflation : livret 1 à 3 %, obligations 2 à 4 %, "
                         "actions mondiales 6 à 8 % (avec de fortes variations d'une année à l'autre).")
    years = d.slider("Durée (années)", 1, 40, 20)
    fees = e.slider("Frais annuels (%)", 0.0, 3.0, 0.5, 0.1, format="localized",
                    help="Frais de gestion d'un contrat d'assurance vie, d'un fonds ou d'un ETF, retirés chaque année.")

    plan = sim.savings_plan(initial, monthly, rate, years, fees)
    final = plan.iloc[-1]
    without_fees = sim.savings_plan(initial, monthly, rate, years)["valeur"].iloc[-1]
    rule, exact = sim.doubling_time(rate - fees)
    kpis([
        ("Valeur finale", euros(final["valeur"]), f"au bout de {years} an{'s' if years > 1 else ''}"),
        ("Total versé", euros(final["versé"]), f"{euros(initial)} + {euros(monthly)} × {years * 12} mois"),
        ("Intérêts gagnés", euros(final["intérêts"]),
         f"{final['intérêts'] / final['valeur']:.0%} de la valeur finale" if final["valeur"] else "—"),
        ("Coût des frais", euros(without_fees - final["valeur"]), f"{theme.fr_number(fees, 1)} % par an"),
    ])
    long = plan.melt("année", value_vars=["versé", "intérêts"], var_name="part", value_name="montant")
    long["ordre"] = long["part"].map({"versé": 0, "intérêts": 1})  # les sommes versées en bas, les intérêts au-dessus
    # Deux aires empilées, chacune bordée de son trait de 2 px (méthode dataviz : formes nettes, séparées)
    layer = alt.Chart(long).mark_area(opacity=0.85, line={"strokeWidth": 2}).encode(
        order=alt.Order("ordre:Q", sort="ascending"),
        x=alt.X("année:Q", title="Années", axis=alt.Axis(tickMinStep=1, grid=False, domainOpacity=0.4)),
        y=alt.Y("montant:Q", title=None, stack="zero", axis=alt.Axis(format=",.0f", gridOpacity=0.18, domain=False)),
        color=alt.Color("part:N", scale=alt.Scale(domain=["versé", "intérêts"], range=[theme.NEUTRAL, BLUE]),
                        legend=alt.Legend(title=None, orient="top", labelExpr="datum.label == 'versé' ? "
                                          "'Sommes versées' : 'Intérêts composés'")),
        tooltip=[alt.Tooltip("année:Q", title="Année"), alt.Tooltip("part:N", title="Part"),
                 alt.Tooltip("montant:Q", title="Montant (€)", format=",.0f")],
    ).properties(height=380)
    chart(layer, "savings")
    if rate - fees > 0:
        st.caption(f"À {theme.fr_number(rate - fees, 1)} % net par an, un capital double en "
                   f"{theme.fr_number(exact, 1)} ans (règle de 72 : 72 ÷ {theme.fr_number(rate - fees, 1)} = "
                   f"{theme.fr_number(rule, 1)} ans). Les intérêts produisent eux-mêmes des intérêts : c'est l'effet "
                   "boule de neige des intérêts composés.")
    with st.expander("Voir le tableau année par année", icon=":material/table:"):
        st.dataframe(plan.set_index("année").round(0), column_config={
            col: st.column_config.NumberColumn(format="%.0f €") for col in ["versé", "intérêts", "valeur"]})


# --- Et si j'avais investi ? (étape 67) ---------------------------------------------------------------


SPANS = [1, 2, 3, 5, 10, 15, 20]  # les durées proposées, en années


def what_if_view() -> None:
    choices = {"AAPL": "Apple"} | DCA_ASSETS | {s: n for s, n in company_choices(current_user()).items() if s not in DCA_ASSETS}
    this_year, state, asked = date.today().year, st.session_state, st.query_params
    if "whatif_symbol" not in state:   # un lien partagé rouvre le même calcul
        state.whatif_symbol = asked.get("s") if asked.get("s") in choices else "AAPL"
        state.whatif_amount = min(max(int(asked["m"]), 10), 10_000_000) if asked.get("m", "").isdecimal() else 1_000
        state.whatif_years = int(asked["a"]) if asked.get("a", "") in {str(n) for n in SPANS} else 5
    a, b, c = inputs(1.4, 1, 1)
    symbol = a.selectbox("J'aurais acheté", list(choices), format_func=lambda s: f"{choices[s]}, {s}", key="whatif_symbol")
    amount = b.number_input("Pour (€)", min_value=10, step=100, key="whatif_amount")
    years = c.selectbox("Il y a", SPANS, format_func=lambda n: f"{n} an{'s' if n > 1 else ''}",
                        key="whatif_years")
    asked.from_dict({"sim": "investir", "s": symbol, "m": str(amount), "a": str(years)})

    closes = load_closes((symbol, "^GSPC") if symbol != "^GSPC" else (symbol,), "max")
    if closes is None or closes.empty or symbol not in closes:
        st.warning("Historique indisponible pour le moment.", icon=":material/cloud_off:")
        return
    today = date.today()
    start = date(this_year - years, today.month, min(today.day, 28))
    value = sim.what_if(closes[symbol], amount, start)
    if len(value) < 2:
        st.info("Pas de cours sur cette période : choisis une durée plus courte.")
        return
    if (value.index[0].date() - start).days > 20:   # l'entreprise n'était pas encore en Bourse
        st.info(f"{choices[symbol]} n'a pas de cours avant le {theme.fr_day(value.index[0])} {value.index[0].year} : le calcul part de ce jour-là.")
    now, (low, when) = float(value.iloc[-1]), sim.deepest(value)
    items = [
        ("Aujourd'hui, tu aurais", euros(now), theme.change((now / amount - 1) * 100) + " au total"),
        ("Au pire moment", euros(low), f"le {theme.fr_day(when)} {when.year}" if low < amount else "jamais sous la mise de départ"),
    ]
    if "^GSPC" in closes and symbol != "^GSPC":
        index = sim.what_if(closes["^GSPC"], amount, value.index[0])
        if len(index):
            items.append(("La même somme sur le S&P 500", euros(float(index.iloc[-1])), "les 500 grandes entreprises américaines"))
    kpis(items)
    st.html(theme.share_button("Et si j'avais investi ?", f"{euros(amount)} dans {choices[symbol]} il y a {years} an{'s' if years > 1 else ''} : "
                                                          f"{euros(now)} aujourd'hui."))

    table = value.iloc[::-max(1, len(value) // 260)].iloc[::-1].round(2).rename_axis("date").reset_index(name="valeur")
    color = theme.UP if now >= amount else theme.DOWN
    hover = alt.selection_point(fields=["date"], nearest=True, on="pointerover", empty=False, clear="pointerout")
    base = alt.Chart(table).encode(
        x=alt.X("date:T", title=None, axis=alt.Axis(format="%Y" if years > 2 else "%b %Y", grid=False, labelAngle=0, domainOpacity=0.4,
                                                    tickCount=6, labelOverlap="greedy", labelSeparation=10)),
        y=alt.Y("valeur:Q", title=None, stack=None, axis=alt.Axis(format=",.0f", gridOpacity=0.18, domain=False, ticks=False)))
    rule = base.mark_rule(color=theme.NEUTRAL).encode(
        opacity=alt.condition(hover, alt.value(1), alt.value(0)),
        tooltip=[alt.Tooltip("date:T", title="Date", format="%d/%m/%Y"), alt.Tooltip("valeur:Q", title="Valeur (€)", format=",.0f")],
    ).add_params(hover)
    stake = alt.Chart(table.head(1).assign(mise=float(amount))).mark_rule(color=theme.NEUTRAL, strokeDash=[4, 4]).encode(y="mise:Q")
    chart((base.mark_area(color=theme.area_fill(color)) + stake + base.mark_line(strokeWidth=2, color=color) + rule
           ).properties(height=340), "whatif")
    st.caption("En pointillé, la somme de départ. Cours réels de Yahoo Finance, sans frais ni impôts ; pour un actif coté dans une autre "
               "devise, l'effet de change n'est pas compté. Les performances passées ne préjugent pas des performances futures.")


# --- Investissement programmé (DCA) ----------------------------------------------------------------


def dca_view() -> None:
    choices = DCA_ASSETS | {s: n for s, n in company_choices(current_user()).items() if s not in DCA_ASSETS}
    a, b, c = inputs(1.4, 1, 1)
    symbol = a.selectbox("Actif", list(choices), format_func=lambda s: f"{choices[s]}, {s}")
    monthly = b.number_input("Chaque mois (€)", min_value=10, value=200, step=50)
    start_year = c.selectbox("Depuis", list(range(date.today().year - 1, 1999, -1)), index=9)

    closes = load_closes((symbol,), "max")
    if closes is None or closes.empty or symbol not in closes:
        st.warning("Historique indisponible pour le moment.", icon=":material/cloud_off:")
        return
    series = closes[symbol]
    table = sim.dollar_cost_averaging(series, monthly, f"{start_year}-01-01")
    if table.empty:
        st.info("Pas de cours sur cette période : choisis une date plus récente.")
        return
    first_day = table.index[0]
    invested, value = table["investi"].iloc[-1], table["valeur"].iloc[-1]
    lump = sim.lump_sum(series, invested, first_day)
    gain = value - invested
    kpis([
        ("Valeur aujourd'hui", euros(value), theme.change(gain / invested * 100) + " au total"),
        ("Total investi", euros(invested), f"{int(invested // monthly)} achats depuis le {theme.fr_day(first_day)} "
                                           f"{first_day.year}"),
        ("Plus-value", theme.change(gain, "€", 0), "avant impôts et frais"),
        ("Tout investir au début", euros(lump), "même somme placée en une fois le premier jour"),
    ])
    monthly_table = table.resample("ME").last()  # un point par mois suffit pour le graphique
    year_step = 1 if date.today().year - start_year <= 12 else 2 if date.today().year - start_year <= 25 else 5
    long = monthly_table.reset_index(names="date").melt("date", value_vars=["investi", "valeur"],
                                                        var_name="série", value_name="montant")
    x = alt.X("date:T", title=None, axis=alt.Axis(format="%Y", grid=False, labelAngle=0, domainOpacity=0.4, labelOverlap="greedy", labelSeparation=10,
                                                  tickCount={"interval": "year", "step": year_step}))
    color = alt.Color("série:N", scale=alt.Scale(domain=["investi", "valeur"], range=[theme.REFERENCE, BLUE]),
                      legend=alt.Legend(title=None, orient="top", labelExpr="datum.label == 'investi' ? "
                                        "'Sommes investies' : 'Valeur du placement'"))
    lines = alt.Chart(long).mark_line(strokeWidth=2).encode(
        x=x, y=alt.Y("montant:Q", title=None, axis=alt.Axis(format=",.0f", gridOpacity=0.18, domain=False)),
        color=color,
        tooltip=[alt.Tooltip("date:T", title="Mois", format="%m/%Y"), alt.Tooltip("série:N", title="Série"),
                 alt.Tooltip("montant:Q", title="Montant", format=",.0f")],
    )
    ends = long.sort_values("date").groupby("série").tail(1).assign(
        nom=lambda frame: frame["série"].map({"investi": "Investi", "valeur": "Valeur"}))
    span = float(long["montant"].max() - long["montant"].min()) or 1.0
    labels = theme.end_labels(ends, x, "montant", "nom", color, lambda v: f"{theme.fr_number(v, 0)} €", span)
    layer = (lines + labels).properties(height=380, padding={"left": 5, "top": 22, "bottom": 5, "right": 12})
    chart(layer, "dca")
    st.caption("Investissement programmé (« DCA ») : on investit la même somme chaque mois, quel que soit le cours. "
               "On achète plus de parts quand c'est bas, moins quand c'est haut, et on évite de devoir choisir le bon "
               "moment. Les indices (S&P 500, Nasdaq, CAC 40) sont ici hors dividendes : un fonds qui les réinvestit "
               "aurait fait mieux. Les actifs cotés en dollars sont simulés sans effet de change. Les performances "
               "passées ne préjugent pas des performances futures.")


# --- Crédit immobilier -----------------------------------------------------------------------------


def loan_view() -> None:
    a, b, c, d, e = inputs(1, 1, 1, 1, 1)
    principal = a.number_input("Montant emprunté (€)", min_value=10_000, value=200_000, step=10_000)
    rate = b.number_input("Taux annuel (%)", min_value=0.0, max_value=15.0, value=3.5, step=0.05, format="%.2f")
    years = c.select_slider("Durée (années)", options=[7, 10, 12, 15, 20, 25], value=20)
    insurance = d.number_input("Assurance (% par an)", min_value=0.0, max_value=1.0, value=0.30, step=0.05,
                               format="%.2f", help="Taux annuel de l'assurance emprunteur, appliqué au capital emprunté.")
    income = e.number_input("Revenus du foyer, par mois (€)", min_value=0, value=4_000, step=100,
                             help="Revenus nets, pour calculer le taux d'endettement. Laisse 0 pour l'ignorer.")

    table = sim.amortization(principal, rate, years, insurance)
    payment = sim.loan_payment(principal, rate, years)
    monthly_insurance = principal * insurance / 100 / 12
    total_interest, total_insurance = table["intérêts"].sum(), table["assurance"].sum()
    items = [
        ("Mensualité", euros(payment + monthly_insurance),
         f"dont {theme.fr_number(monthly_insurance, 0)} € d'assurance"),
        ("Coût total du crédit", euros(total_interest + total_insurance),
         f"intérêts {euros(total_interest)}, assurance {euros(total_insurance)}"),
        ("Total remboursé", euros(principal + total_interest + total_insurance),
         f"un coût de {theme.fr_number((total_interest + total_insurance) / principal * 100, 0)} % du montant emprunté"),
    ]
    if income:
        ratio = (payment + monthly_insurance) / income * 100
        verdict = "dans la limite de 35 %" if ratio <= 35 else "au-delà de la limite de 35 %"
        items.append(("Taux d'endettement", f"{theme.fr_number(ratio, 1)} %", verdict))
    kpis(items)

    long = table.melt("année", value_vars=["capital", "intérêts", "assurance"], var_name="part", value_name="montant")
    # Segments empilés séparés par un trait de 2 px de la couleur du fond
    layer = alt.Chart(long).mark_bar(stroke=theme.chart_surface(), strokeWidth=2, cornerRadius=2).encode(
        x=alt.X("année:O", title="Année du crédit", axis=alt.Axis(labelAngle=0)),
        y=alt.Y("montant:Q", title=None, stack="zero", axis=alt.Axis(format=",.0f", gridOpacity=0.18, domain=False)),
        color=alt.Color("part:N", scale=alt.Scale(domain=["capital", "intérêts", "assurance"],
                                                  range=[BLUE, ORANGE, theme.REFERENCE]),
                        legend=alt.Legend(title=None, orient="top", labelExpr="upper(slice(datum.label, 0, 1)) + "
                                          "slice(datum.label, 1)")),
        order=alt.Order("part:N", sort="ascending"),
        tooltip=[alt.Tooltip("année:O", title="Année"), alt.Tooltip("part:N", title="Part"),
                 alt.Tooltip("montant:Q", title="Payé dans l'année (€)", format=",.0f")],
    ).properties(height=280)
    chart(layer, "loan")
    st.caption("Chaque mensualité est la même, mais sa composition change : la part des intérêts est la plus forte "
               "au début (ils portent sur tout le capital restant dû) ; à la fin, on ne rembourse presque plus que du capital.")

    if income:
        theme.section("Combien puis-je emprunter ?", "règle des 35 % du HCSF")
        rows = "".join(
            f"<tr><td>{duration} ans</td><td>{euros(sim.borrowing_capacity(income, rate, duration, insurance))}</td>"
            f"<td>{euros(income * 0.35)}</td></tr>"
            for duration in [15, 20, 25]
        )
        st.html(theme.table(["Durée", "Montant maximal", "Mensualité maximale"], rows))
        st.caption("En France, le Haut Conseil de stabilité financière demande aux banques de limiter la mensualité "
                   "(assurance comprise) à 35 % des revenus nets, sur 25 ans au plus. Simulation indicative.")
    with st.expander("Voir le tableau d'amortissement (par année)", icon=":material/table:"):
        st.dataframe(table.set_index("année").round(0), column_config={
            col: st.column_config.NumberColumn(format="%.0f €") for col in ["capital", "intérêts", "assurance",
                                                                             "restant dû"]})


# --- Inflation ----------------------------------------------------------------------------------


def inflation_view() -> None:
    macro_data, _ = load_macro(f"{date.today().year - 10}-01-01")
    latest = float(macro_data["infl_ea"].iloc[-1]) if "infl_ea" in macro_data else 2.0
    a, b, c, d = inputs(1, 1, 1, 1)
    amount = a.number_input("Somme (€)", min_value=0, value=10_000, step=1_000)
    inflation = b.slider("Inflation annuelle (%)", 0.0, 10.0, round(latest * 2) / 2, 0.5, format="localized",
                         help=f"Par défaut, l'inflation actuelle de la zone euro ({theme.fr_number(latest, 1)} %).")
    years = c.slider("Durée (années)", 1, 40, 10, key="inflation_years")
    nominal = d.slider("Rendement de ton placement (%)", 0.0, 10.0, 3.0, 0.25, format="localized",
                        help="Exemple : le taux d'un livret, d'un fonds en euros ou d'une obligation.")

    table = sim.purchasing_power(amount, inflation, years)
    after = table["pouvoir d'achat"].iloc[-1]
    real = real_rate(nominal, inflation)
    kpis([
        ("Pouvoir d'achat final", euros(after), f"en euros d'aujourd'hui, dans {years} ans"),
        ("Perte de pouvoir d'achat", theme.change((after / amount - 1) * 100 if amount else 0),
         f"il faudra {euros(amount * (1 + inflation / 100) ** years)} pour acheter la même chose"),
        ("Rendement réel du placement", theme.change(real), f"{theme.fr_number(nominal, 2)} % − inflation "
                                                             f"{theme.fr_number(inflation, 1)} % (Fisher)"),
    ])
    # Vega ne lit pas une colonne dont le nom contient une apostrophe : le graphique restait vide
    base = alt.Chart(table.rename(columns={"pouvoir d'achat": "pouvoir"})).encode(
        x=alt.X("année:Q", title="Années", axis=alt.Axis(tickMinStep=1, grid=False, domainOpacity=0.4)),
        y=alt.Y("pouvoir:Q", title=None, scale=alt.Scale(zero=True),
                axis=alt.Axis(format=",.0f", gridOpacity=0.18, domain=False)),
        tooltip=[alt.Tooltip("année:Q", title="Année"),
                 alt.Tooltip("pouvoir:Q", title="Pouvoir d'achat (€)", format=",.0f")],
    )
    layer = (base.mark_area(color=theme.area_fill(ORANGE)) + base.mark_line(strokeWidth=2, color=ORANGE)
             ).properties(height=260)
    chart(layer, "inflation")
    st.caption("Un placement dont le rendement est inférieur à l'inflation fait perdre du pouvoir d'achat, même si "
               "son solde augmente : c'est le rendement réel qui compte.")


# --- La page ----------------------------------------------------------------------------------
theme.page_header("Simulateurs", "Épargne, Bourse, crédit immobilier, inflation : fais tes "
                  "calculs et vois l'effet de chaque paramètre. Simulations pédagogiques, sans conseil.",
                  eyebrow="Outils", accent="d'épargne et de crédit.", art="simulators")
SIMULATORS = {"Épargne": savings_view, "Et si j'avais investi ?": what_if_view, "Investissement programmé": dca_view,
              "Crédit immobilier": loan_view, "Inflation": inflation_view}
if "simulator" not in st.session_state:
    st.session_state.simulator = "Et si j'avais investi ?" if st.query_params.get("sim") == "investir" else "Épargne"
choice = st.segmented_control("Simulateur", list(SIMULATORS), key="simulator", label_visibility="collapsed")
if choice != "Et si j'avais investi ?" and st.query_params.get("sim"):
    st.query_params.clear()


@st.fragment   # étape 67 : bouger un curseur ne recalcule que le simulateur, pas toute la page
def show(name: str) -> None:
    SIMULATORS[name]()


show(choice or "Épargne")
