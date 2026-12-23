"""FinVeille — point d'entrée de l'application.

Lancer avec :  streamlit run app.py

Ce fichier configure la page, applique l'identité visuelle, prépare la base de données,
affiche le bandeau des cours, les alertes déclenchées et le menu de navigation. Chaque
page vit dans son propre fichier, dans le dossier views/.
"""

from pathlib import Path

import streamlit as st

import search
import theme
from core import alerts, capacity, storage
from newsletter import start as start_newsletter
from public_pages import start as start_public_pages
from ui import (PageEnd, accounts_at_risk, count_visit, current_user, get_secret, is_admin, load_quotes, quotes_ready, load_symbol_quotes,
                local_mode, start_warmers, sync_cookie)
from views import legal

# Le logo : un « F » dont la barre du milieu est une courbe qui monte (tools/make_logo.py) ; le nom
# « FinVeille » est écrit à côté en CSS, pour suivre le thème clair ou sombre (theme.py)
LOGO = str(Path(__file__).parent / "assets" / "logo.svg")

st.set_page_config(page_title="FinVeille", page_icon=LOGO, layout="wide")
st.logo(LOGO, size="large")
theme.inject_css()


def _int_setting(name: str, default: int) -> int:
    try:
        return int(get_secret(name) or default)
    except ValueError:
        return default


if database_url := get_secret("DATABASE_URL"):  # base PostgreSQL en ligne (guide 20) ; sinon SQLite
    storage.configure(database_url, pool_size=_int_setting("DB_POOL_SIZE", 10))
storage.init_db()
sync_cookie()  # pose ou efface le cookie « rester connecté » après une connexion ou une déconnexion


def account_bar() -> None:
    """Dans la barre du haut, à droite : « Rechercher », puis « Se connecter » ou le prénom de l'utilisateur connecté.

    Le lien du compte n'existe pas en mode local. Le conteneur porte la clé « fvaccount » : theme.py le place dans la
    barre du haut. Le raccourci clavier du bouton (touche « / », Ctrl+K) est dans static/fv3d/engine.js.
    """
    st.html(search.CSS)
    user = None if local_mode() else current_user()
    with st.container(horizontal=True, vertical_alignment="center", key="fvaccount"):
        if st.button("Rechercher", icon=":material/search:", key="fvsearch_open", type="tertiary"):
            search.open_dialog()
        if local_mode():
            return
        if user:
            name = (storage.get_user(user) or {}).get("name") or "Mon compte"
            st.page_link("views/account.py", label=name.split()[0] if name.split() else name,
                         icon=":material/account_circle:")
        else:
            st.page_link("views/account.py", label="Se connecter", icon=":material/login:")


@st.fragment(run_every="2min")
def tape():
    """Le bandeau des cours et les alertes déclenchées, en haut de chaque page, rafraîchis toutes les 2 minutes."""
    theme.ticker_tape(load_quotes())
    user = current_user()
    if user and (my_alerts := storage.list_alerts(user)):
        quotes = load_symbol_quotes(tuple(sorted({a["symbol"] for a in my_alerts})))
        if fired := alerts.check(my_alerts, quotes):
            theme.alert_banner(fired)


# Un dictionnaire {section: pages} : dans le menu du haut, chaque section devient un menu déroulant.
pages = {
    "Actualité": [
        st.Page("views/feed.py", title="Le fil", icon=":material/newspaper:", default=True),
        st.Page("views/brief.py", title="Le brief", icon=":material/summarize:"),
        st.Page("views/assistant.py", title="Assistant IA", icon=":material/forum:"),
        st.Page("views/stats.py", title="En chiffres", icon=":material/monitoring:"),
    ],
    "Marchés": [
        st.Page("views/markets.py", title="Marchés", icon=":material/candlestick_chart:"),
        st.Page("views/terminal.py", title="Terminal", icon=":material/terminal:", url_path="terminal"),
        st.Page("views/economy.py", title="Économie", icon=":material/account_balance:"),
        st.Page("views/crypto.py", title="Crypto", icon=":material/currency_bitcoin:"),
        st.Page("views/compare.py", title="Comparer", icon=":material/compare_arrows:"),
        # Les fiches (une par valeur, une par cryptomonnaie) : hors du menu, on y arrive en cliquant sur une valeur
        st.Page("views/quote.py", title="Fiche", icon=":material/query_stats:", url_path="fiche", visibility="hidden"),
        st.Page("views/coin.py", title="Fiche crypto", icon=":material/currency_bitcoin:", url_path="fiche-crypto",
                visibility="hidden"),
    ],
    "Mon espace": [
        st.Page("views/following.py", title="Mes suivis", icon=":material/star:"),
        st.Page("views/portfolio.py", title="Portefeuille", icon=":material/account_balance_wallet:"),
        st.Page("views/alerts.py", title="Alertes", icon=":material/notifications:"),
        st.Page("views/favorites.py", title="Favoris", icon=":material/bookmark:"),
    ],
    "Outils": [
        st.Page("views/simulators.py", title="Simulateurs", icon=":material/calculate:"),
        st.Page("views/quiz.py", title="Quiz", icon=":material/quiz:"),
        st.Page("views/glossary.py", title="Glossaire", icon=":material/menu_book:"),
        st.Page("views/settings.py", title="Réglages", icon=":material/settings:"),
        st.Page("views/account.py", title="Mon compte", icon=":material/account_circle:"),
        st.Page("views/about.py", title="À propos", icon=":material/info:"),
        # Les pages légales : hors du menu, on y arrive par le pied de page et par la recherche
        st.Page(legal.mentions_page, title="Mentions légales", icon=":material/gavel:", url_path="mentions-legales",
                visibility="hidden"),
        st.Page(legal.privacy_page, title="Confidentialité", icon=":material/privacy_tip:", url_path="confidentialite",
                visibility="hidden"),
        st.Page(legal.cookies_page, title="Cookies", icon=":material/cookie:", url_path="cookies", visibility="hidden"),
        st.Page(legal.terms_page, title="Conditions d'utilisation", icon=":material/description:",
                url_path="conditions", visibility="hidden"),
    ],
}
if is_admin(current_user()):  # l'assistant de configuration n'est visible que par l'administrateur
    pages["Outils"].append(st.Page("views/setup.py", title="Configuration", icon=":material/admin_panel_settings:"))
page = st.navigation(pages, position="top")
start_warmers()  # les données de toutes les pages, rechargées en continu par le serveur (étape 64)
count_visit(page.url_path)  # fréquentation anonyme (étape 48) : jour, appareil, page
try:
    start_public_pages()  # les pages HTML statiques pour les moteurs de recherche (bourse/, glossaire/, resume/)
except Exception:  # le site ne doit jamais s'arrêter à cause d'elles
    pass
try:
    start_newsletter()  # le brief du matin par e-mail, envoyé par le serveur lui-même (newsletter.py)
except Exception:  # le site ne doit jamais s'arrêter à cause de lui
    pass
# La rubrique de la page ouverte, soulignée dans le menu du haut (theme.nav_active)
theme.nav_active(next(i for i, entries in enumerate(pages.values())
                      if any(entry.url_path == page.url_path for entry in entries)))
account_bar()  # après st.navigation : st.page_link a besoin que les pages soient déclarées
if accounts_at_risk() and is_admin(current_user()):  # visible par l'administrateur seulement
    st.error("**Les comptes ne sont pas conservés.** Sans base de données en ligne (secret `DATABASE_URL`), ils sont "
             "effacés à chaque mise à jour du site. Marche à suivre : menu Outils, page Configuration.",
             icon=":material/database:")

# La file d'attente (core/capacity.py) : quelques pages s'affichent à la fois, les autres attendent leur tour
# sans ralentir tout le serveur (le menu du haut, lui, s'affiche tout de suite).
capacity.configure(_int_setting("RENDER_SLOTS", capacity.DEFAULT_SLOTS))
with capacity.QUEUE.slot(on_wait=lambda: st.toast(
        "Beaucoup de visiteurs en ce moment : ta page arrive dans quelques secondes…", icon=":material/hourglass_top:")):
    # Le bandeau des cours (le Terminal a le sien, dans son cadre noir). Juste après un redémarrage, les cours ne sont pas
    # encore connus : la page passe devant et le bandeau prend sa place ensuite, au lieu de tout faire attendre (étape 67).
    top = st.container() if page.url_path != "terminal" else None
    ready = quotes_ready()
    if top and ready:
        with top:
            tape()
    try:
        page.run()
    except PageEnd:  # la page s'est arrêtée tôt (connexion requise, quiz pas commencé…) : rien à signaler
        pass
    if top and not ready:
        with top:
            tape()
    theme.footer()
