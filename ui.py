"""Éléments d'interface partagés par plusieurs pages."""

from __future__ import annotations

import base64
from pathlib import Path
import functools
import hashlib
import math
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import contextmanager, nullcontext
from datetime import date, datetime, timezone

import streamlit as st
import streamlit.components.v1 as components
from streamlit.runtime.scriptrunner import add_script_run_ctx, get_script_run_ctx

import theme
import requests

from core import accounts, analytics, assistant, capacity, crypto, images, macro, market, notify, realtime, relevance, storage
from core.aggregator import collect_articles, collect_followed, only_french
from core.market import fetch_quotes
from core.config import AI_KEYS, API_KEYS, CATEGORIES, COMPANIES
from core.models import Article
from core.summarizer import summarize
from theme import esc, safe_url

NO_STATUS = {flag: False for flag in storage.FLAGS}


_NO_SECRETS_FILE = {"until": 0.0}  # sans fichier secrets.toml, Streamlit le recherche à chaque lecture : on s'en souvient


def get_secret(name: str) -> str | None:
    """Lit une clé dans .streamlit/secrets.toml, ou à défaut dans les variables d'environnement (Docker, guide 25)."""
    value = None
    if time.monotonic() >= _NO_SECRETS_FILE["until"]:
        try:
            value = st.secrets.get(name)
        except FileNotFoundError:  # pas de fichier secrets.toml : ce n'est pas une erreur, on revérifie dans 1 min
            _NO_SECRETS_FILE["until"] = time.monotonic() + 60
    return value or os.environ.get(name) or None


def api_keys() -> dict[str, str | None]:
    """Toutes les clés API connues, None pour celles qui ne sont pas renseignées."""
    return {name: get_secret(name) for name in API_KEYS}


def ai_keys() -> dict[str, str | None]:
    """Clés (et modèles, facultatifs) des moteurs de résumé par IA."""
    return {name: get_secret(name) for name in [*AI_KEYS, "GEMINI_MODEL", "GROQ_MODEL"]}


# --- Intelligence artificielle (étape 24) -------------------------------------------------------------
# Les offres gratuites de Gemini et Groq limitent les appels : un quota par personne, un limiteur pour tout le site
# et une mémoire des réponses partagée (core/assistant.py). Les trois réglages sont modifiables dans les secrets.


def _int_secret(name: str, default: int) -> int:
    try:
        return int(get_secret(name) or default)
    except ValueError:
        return default


def ai_enabled() -> bool:
    return bool(assistant.available_engines(ai_keys()))


def ai_quota(user: str | None) -> tuple[int, int]:
    """(questions restantes, limite) : par jour pour un compte, par session pour un visiteur, large en mode local."""
    if user is None:
        limit = _int_secret("AI_VISITOR_LIMIT", 5)
        return max(limit - st.session_state.get("fv_ai_used", 0), 0), limit
    limit = _int_secret("AI_DAILY_LIMIT", 200 if local_mode() else 30)
    return assistant.quota_left(storage.get_setting(user, "ai_usage"), limit, date.today()), limit


def ai_count(user: str | None) -> None:
    """Compte une question posée à l'IA (les réponses en mémoire et les réponses sans IA ne comptent pas)."""
    if user is None:
        st.session_state["fv_ai_used"] = st.session_state.get("fv_ai_used", 0) + 1
    else:
        storage.set_setting(user, "ai_usage", assistant.count_use(storage.get_setting(user, "ai_usage"), date.today()))


def _ai_stream(messages: list[dict], max_tokens: int):
    """Ouvre le flux de la réponse ; (moteur, flux) ou (None, raison) si l'IA ne peut pas répondre maintenant."""
    assistant.LIMITER.per_minute = _int_secret("AI_PER_MINUTE", 10)
    if wait := assistant.LIMITER.try_acquire():
        return None, f"l'IA est très demandée en ce moment, réessaie dans {math.ceil(wait)} s"
    try:
        return assistant.open_stream(messages, ai_keys(), max_tokens)
    except assistant.AssistantError as error:
        return None, f"IA indisponible : {error}"


def stream_ai(messages: list[dict], sources: list[assistant.Source], placeholder, max_tokens: int = 1500) -> dict:
    """Affiche la réponse au fur et à mesure qu'elle arrive. {"text": … ou None, "engine": …, "note": …}"""
    with capacity.QUEUE.released():  # l'IA rédige : une attente réseau, on laisse sa place dans la file
        engine, stream = _ai_stream(messages, max_tokens)
        if engine is None:
            return {"text": None, "engine": "", "note": stream}
        text, note = "", None
        try:
            for piece in stream:
                text += piece
                placeholder.markdown(assistant.linkify(text, sources) + " ▌")
        except requests.RequestException as error:  # coupure en cours de route : on garde le début
            note = f"réponse interrompue ({type(error).__name__})"
        except assistant.Truncated as error:  # gardée à l'écran, mais jamais mise en mémoire (note)
            note = str(error)
    if not text.strip():
        return {"text": None, "engine": engine, "note": note or "réponse vide"}
    placeholder.markdown(assistant.linkify(text, sources))
    return {"text": text, "engine": engine, "note": note}


def complete_ai(messages: list[dict], max_tokens: int = 1500) -> dict:
    """La réponse complète, sans affichage progressif (édito du brief, analyse d'entreprise)."""
    with capacity.QUEUE.released():
        engine, stream = _ai_stream(messages, max_tokens)
        if engine is None:
            return {"text": None, "engine": "", "note": stream}
        try:
            text = "".join(stream).strip()
        except requests.RequestException as error:
            return {"text": None, "engine": engine, "note": f"réponse interrompue ({type(error).__name__})"}
        except assistant.Truncated as error:  # un édito coupé ne doit pas rester affiché 6 heures
            return {"text": None, "engine": engine, "note": str(error)}
    return {"text": text or None, "engine": engine, "note": None if text else "réponse vide"}


# --- Comptes utilisateurs ---------------------------------------------------------------------
# Trois façons de se connecter (étapes 14 et 22) :
# - e-mail + mot de passe, géré par FinVeille (toujours disponible, rien à configurer) ;
# - Google, ou d'autres comptes (Facebook…) via Auth0, avec st.login, si [auth] est configuré dans les secrets ;
# - « mode local » (LOCAL_MODE = true) : un seul utilisateur, sans connexion, pour un usage personnel.
COOKIE = "fv_session"  # le cookie qui garde la connexion e-mail 30 jours

# Libellé et icône du bouton de connexion pour chaque service (nom de la section [auth.xxx] de secrets.toml)
PROVIDERS = {
    "google": ("Continuer avec Google", None),  # le logo « G » est ajouté en CSS (theme.py)
    "auth0": ("Facebook et autres comptes", ":material/group:"),
    "microsoft": ("Continuer avec Microsoft", ":material/account_circle:"),
    None: ("Se connecter avec mon compte", ":material/login:"),
}
SMTP_KEYS = ("SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASSWORD", "SMTP_FROM", "BREVO_API_KEY", "MAIL_FROM", "CONTACT_EMAIL")


def local_mode() -> bool:
    """Vrai si l'appli tourne pour une seule personne, sans comptes (LOCAL_MODE = true dans les secrets)."""
    return str(get_secret("LOCAL_MODE") or "").strip().lower() in ("1", "true", "oui", "yes")


def smtp_settings() -> notify.SmtpSettings | notify.BrevoSettings | None:
    """Le service d'envoi d'e-mails (codes de confirmation, mot de passe oublié), s'il est configuré."""
    return notify.mail_settings({name: get_secret(name) for name in SMTP_KEYS})


def auth_providers() -> list[str | None]:
    """Les services de connexion configurés dans secrets.toml : ["google", "auth0"], [None] ou []."""
    try:
        auth = st.secrets.get("auth")
    except FileNotFoundError:
        return []
    if not auth:
        return []
    providers = [name for name, value in auth.items() if hasattr(value, "keys")]  # sous-sections [auth.xxx]
    if not providers and "client_id" in auth:
        return [None]  # un seul service, décrit directement dans [auth]
    return providers


def _oidc_user() -> str | None:
    """L'utilisateur connecté avec Google ou Auth0 (st.login), ou None."""
    if not auth_providers() or not st.user.get("is_logged_in", False):  # st.user est vide sans [auth]
        return None
    email = st.user.get("email")
    # Un e-mail non vérifié ne doit pas donner accès aux données d'un compte qui a la même adresse : on utilise
    # alors l'identifiant unique du service (« sub »).
    user = email if email and st.user.get("email_verified", False) else st.user.get("sub") or email
    if st.session_state.get("fv_known_user") != user:  # une fois par session : on enregistre la visite
        # une adresse non vérifiée n'est pas rangée : elle donnerait les droits d'administrateur à qui la déclare (is_admin)
        storage.touch_user(user, email if st.user.get("email_verified", False) else None, st.user.get("name"))
        st.session_state["fv_known_user"] = user
    return user


def _cookie_token() -> str | None:
    """Le jeton de session lu dans le cookie du navigateur (ou None)."""
    try:
        token = st.context.cookies.get(COOKIE)
    except Exception:  # hors d'une vraie page (tests, script) : pas de cookie
        return None
    return token if isinstance(token, str) and token else None


def current_user() -> str | None:
    """Qui utilise l'application ? L'identifiant du compte connecté, LOCAL_USER en mode local, sinon None."""
    if local_mode():
        return storage.LOCAL_USER
    if user := _oidc_user():
        return user
    if user := st.session_state.get("fv_user"):
        return user
    token = _cookie_token()
    if token and st.session_state.get("fv_cookie_checked") != token:  # une seule lecture de la base par session
        st.session_state["fv_cookie_checked"] = token
        if user := accounts.session_user(token):
            st.session_state["fv_user"], st.session_state["fv_token"] = user, token
            profile = storage.get_user(user) or {}
            storage.touch_user(user, profile.get("email"), profile.get("name"))  # visite d'un compte déjà connecté
            return user
        st.session_state["fv_cookie_set"] = ""  # jeton expiré ou inconnu : on efface le cookie
    return None


def sign_in(user: str) -> None:
    """Ouvre une session de 30 jours ; le cookie est posé par sync_cookie() au prochain affichage."""
    token = accounts.create_session(user)
    st.session_state["fv_user"], st.session_state["fv_token"] = user, token
    st.session_state["fv_cookie_set"] = token
    profile = storage.get_user(user) or {}
    storage.touch_user(user, profile.get("email"), profile.get("name"))  # date de dernière visite


def sign_out() -> None:
    """Callback « Se déconnecter » : ferme la session e-mail (et la session Google ou Auth0)."""
    accounts.end_session(st.session_state.get("fv_token") or _cookie_token())
    for key in ("fv_user", "fv_token", "fv_known_user"):
        st.session_state.pop(key, None)
    st.session_state["fv_cookie_set"] = ""
    if auth_providers() and st.user.get("is_logged_in", False):
        st.logout()


def sync_cookie() -> None:
    """Pose (ou efface) le cookie de session dans le navigateur, via un petit script.

    Streamlit ne sait pas écrire de cookie depuis Python : on affiche un composant HTML invisible dont le script
    écrit `document.cookie` de la page (le cadre du composant a la même origine que la page).
    """
    if "fv_cookie_set" not in st.session_state:
        return
    token = st.session_state.pop("fv_cookie_set")
    age = accounts.SESSION_DAYS * 86400 if token else 0
    script = (
        "<script>const secure = window.parent.location.protocol === 'https:' ? '; Secure' : '';"
        f"window.parent.document.cookie = '{COOKIE}={token}; path=/; max-age={age}; SameSite=Lax' + secure;</script>"
    )
    with st.container(key="fvcookie"):
        components.html(script, height=0)


def login_buttons(key: str) -> None:
    """Un bouton par service de connexion configuré (Google, Auth0…)."""
    for provider in auth_providers():
        label, icon = PROVIDERS.get(provider, (f"Continuer avec {str(provider).capitalize()}", ":material/login:"))
        st.button(label, icon=icon, key=f"{key}_{provider}", width="stretch",
                  on_click=st.login, args=(provider,) if provider else ())
    st.caption(f"En te connectant, tu acceptes les [conditions d'utilisation]({TERMS_URL}). Tes données sont traitées "
               f"selon la [politique de confidentialité]({PRIVACY_URL}).")


def _attempt_allowed() -> bool:
    """Au plus 20 tentatives (connexions, codes) par session : freine les robots, même sur plusieurs adresses."""
    st.session_state["fv_attempts"] = st.session_state.get("fv_attempts", 0) + 1
    if st.session_state["fv_attempts"] > 20:
        st.error("Trop de tentatives depuis ce navigateur. Réessaie plus tard.")
        return False
    return True


def _send_code(email: str, purpose: str) -> bool:
    """Envoie un code à 6 chiffres par e-mail. Renvoie False (avec un message) si l'envoi échoue."""
    settings = smtp_settings()
    subject, text, html_body = notify.code_email(accounts.issue_code(email, purpose), purpose)
    try:
        notify.send(notify.make_message(settings.sender, email, subject, text, html_body), settings)
    except Exception:  # serveur d'envoi injoignable : on n'affiche pas le détail (il peut contenir des secrets)
        st.error("Impossible d'envoyer l'e-mail pour le moment. Réessaie dans quelques minutes.")
        return False
    return True


def _login_form(key: str) -> None:
    with st.form(f"{key}_login", border=False):
        email = st.text_input("E-mail", autocomplete="email", key=f"{key}_login_email")
        password = st.text_input("Mot de passe", type="password", autocomplete="current-password",
                                 key=f"{key}_login_password")
        if st.form_submit_button("Se connecter", type="primary", width="stretch") and _attempt_allowed():
            try:
                user = accounts.authenticate(email, password)
            except accounts.AccountError as error:
                if error.needs_verification and smtp_settings() and _send_code(accounts.normalize_email(email), "verify"):
                    st.session_state["fv_verify_email"] = accounts.normalize_email(email)
                    st.rerun()
                st.error(str(error))
            else:
                sign_in(user)
                st.rerun()


TERMS_URL, PRIVACY_URL = "./conditions", "./confidentialite"
CONSENT_LABEL = (f"J'accepte les [conditions d'utilisation]({TERMS_URL}) et j'ai lu la "
                 f"[politique de confidentialité]({PRIVACY_URL})")
CONSENT_MISSING = "Pour créer ton compte, coche la case ci-dessus : tu acceptes les conditions d'utilisation."


def _signup_form(key: str) -> None:
    with st.form(f"{key}_signup", border=False):
        name = st.text_input("Prénom ou pseudo", max_chars=40, autocomplete="given-name", key=f"{key}_signup_name")
        email = st.text_input("E-mail", autocomplete="email", key=f"{key}_signup_email")
        password = st.text_input("Mot de passe", type="password", autocomplete="new-password",
                                 help="Au moins 8 caractères, avec des lettres et des chiffres.",
                                 key=f"{key}_signup_password")
        confirm = st.text_input("Confirme le mot de passe", type="password", autocomplete="new-password",
                                key=f"{key}_signup_confirm")
        consent = st.checkbox(CONSENT_LABEL, key=f"{key}_signup_consent")  # décochée par défaut, obligatoire (RGPD)
        if st.form_submit_button("Créer mon compte", type="primary", width="stretch") and _attempt_allowed():
            if not consent:
                st.error(CONSENT_MISSING)
                return
            if password != confirm:
                st.error("Les deux mots de passe sont différents.")
                return
            verify = smtp_settings() is not None  # sans service d'envoi, on ne peut pas confirmer l'adresse
            try:
                user = accounts.register(email, password, name, verified=not verify)
            except accounts.AccountError as error:
                st.error(str(error))
                return
            if verify:
                st.session_state["fv_verify_email"] = accounts.normalize_email(email)
                _send_code(accounts.normalize_email(email), "verify")
            else:
                sign_in(user)
            st.rerun()


def _verify_form(key: str, email: str) -> None:
    st.info(f"Un code à 6 chiffres vient d'être envoyé à {email}. Saisis-le pour activer ton compte.",
            icon=":material/mark_email_read:")
    with st.form(f"{key}_verify", border=False):
        code = st.text_input("Code reçu par e-mail", max_chars=6, key=f"{key}_verify_code")
        if st.form_submit_button("Activer mon compte", type="primary", width="stretch") and _attempt_allowed():
            try:
                user = accounts.confirm_email(email, code)
            except accounts.AccountError as error:
                st.error(str(error))
            else:
                st.session_state.pop("fv_verify_email", None)
                sign_in(user)
                st.rerun()
    left, right = st.columns(2)
    if left.button("Renvoyer le code", key=f"{key}_resend", type="tertiary") and _attempt_allowed():
        if _send_code(email, "verify"):
            st.toast("Nouveau code envoyé")
    if right.button("Annuler", key=f"{key}_cancel_verify", type="tertiary"):
        st.session_state.pop("fv_verify_email", None)
        st.rerun()


def _reset_forms(key: str) -> None:
    if smtp_settings() is None:
        st.caption("Le site n'a pas encore de service d'envoi d'e-mails : la réinitialisation du mot de passe n'est "
                   "pas disponible. Contacte l'administrateur du site.")
        return
    email = st.session_state.get("fv_reset_email")
    if not email:
        with st.form(f"{key}_reset_ask", border=False):
            address = st.text_input("E-mail de ton compte", autocomplete="email", key=f"{key}_reset_email")
            if st.form_submit_button("Recevoir un code", width="stretch") and _attempt_allowed():
                try:
                    address = accounts.normalize_email(address)
                except accounts.AccountError as error:
                    st.error(str(error))
                    return
                if storage.get_credentials(address):  # on n'envoie qu'aux comptes existants…
                    _send_code(address, "reset")
                st.session_state["fv_reset_email"] = address  # … mais on répond pareil dans tous les cas
                st.rerun()
        return
    st.info(f"Si un compte existe pour {email}, un code vient d'y être envoyé.", icon=":material/mail:")
    with st.form(f"{key}_reset", border=False):
        code = st.text_input("Code reçu par e-mail", max_chars=6, key=f"{key}_reset_code")
        password = st.text_input("Nouveau mot de passe", type="password", autocomplete="new-password",
                                 key=f"{key}_reset_password")
        if st.form_submit_button("Changer mon mot de passe", type="primary", width="stretch") and _attempt_allowed():
            try:
                user = accounts.reset_password(email, code, password)
            except accounts.AccountError as error:
                st.error(str(error))
            else:
                st.session_state.pop("fv_reset_email", None)
                sign_in(user)
                st.rerun()
    if st.button("Utiliser une autre adresse", key=f"{key}_reset_other", type="tertiary"):
        st.session_state.pop("fv_reset_email", None)
        st.rerun()


def login_panel(key: str, title: str, text: str, preview: str = "") -> None:
    """La carte de connexion : services configurés (Google…), puis e-mail et mot de passe, inscription, oubli.
    À droite, une illustration de ce que le compte apporte (masquée sur téléphone) ; avec `preview` (le HTML d'un exemple de
    la page, étape 66), l'exemple prend toute la largeur au-dessus et remplace l'illustration."""
    if preview:
        st.html(preview)
        with st.container(horizontal_alignment="center"):
            form_column = st.container(width=640)
    else:
        form_column, picture_column = st.columns([5, 6], gap="large")
        with picture_column:
            st.html(theme.showcase_html())
    with form_column, st.container(key=f"fvbox_{key}"):
        st.html(f'<h3 class="fv-box-title">{esc(title)}</h3><p class="fv-box-text">{esc(text)}</p>')
        if email := st.session_state.get("fv_verify_email"):
            _verify_form(key, email)
            return
        login_tab, signup_tab, reset_tab = st.tabs(["Se connecter", "Créer un compte", "Mot de passe oublié"])
        with login_tab:
            if auth_providers():
                login_buttons(key)
                st.html('<div class="fv-or"><span>ou avec ton e-mail</span></div>')
            _login_form(key)
        with signup_tab:
            _signup_form(key)
        with reset_tab:
            _reset_forms(key)
        st.caption("Ton mot de passe n'est jamais enregistré en clair (empreinte scrypt). FinVeille ne garde que ton "
                   "nom et ton e-mail, et tu peux tout supprimer depuis « Mon compte ».")


class PageEnd(Exception):
    """Fin anticipée d'une page, à la place de st.stop() : après st.stop(), Streamlit n'affiche plus rien, pas même le
    pied de page. app.py attrape cette exception, puis dessine le pied de page comme sur les autres pages."""


def end_page():
    """Arrête la page ici (connexion requise, quiz pas commencé…) ; le pied de page s'affiche quand même."""
    raise PageEnd


def require_user(preview=None) -> str:
    """Renvoie l'utilisateur, ou affiche la carte de connexion et arrête la page. `preview` : une fonction qui renvoie le
    HTML d'un exemple de la page (ou une chaîne vide si ses données manquent) ; elle n'est appelée que sans compte."""
    user = current_user()
    if user is None:
        login_panel("require", "Connecte-toi pour accéder à ton espace",
                    "Cette page contient tes données personnelles : favoris, suivis, portefeuille, alertes. "
                    "Elles sont enregistrées dans ton compte et toi seul y as accès.", preview() if preview else "")
        end_page()
    return user


def on_this_computer() -> bool:
    """Vrai si le visiteur ouvre le site sur l'ordinateur qui le fait tourner."""
    host = (st.context.headers.get("Host") or "").split(":")[0]
    return host in ("localhost", "127.0.0.1")


def accounts_at_risk() -> bool:
    """Vrai si le site, en ligne avec des comptes, les enregistre dans un fichier SQLite : sur un hébergement gratuit,
    ce fichier est effacé à chaque mise à jour, et les comptes avec lui (il faut DATABASE_URL, guide 20)."""
    return storage.backend() == "sqlite" and not local_mode() and not on_this_computer()


# L'auteur du site, reconnu sans réglage chez l'hébergeur (étape 74) : l'empreinte SHA-256 de son e-mail, jamais l'adresse.
OWNER = "d02b95431ad1f0e35c134b45a57310e784d1f0a055b1f1557c9f5978de0c3991"


def is_admin(user: str | None) -> bool:
    """Administrateur : l'auteur du site, un e-mail listé dans ADMIN_EMAILS, ou une visite depuis l'ordinateur qui fait
    tourner le site. L'auteur n'est reconnu qu'avec une base en ligne : elle garde son compte, donc personne d'autre ne peut
    s'inscrire avec son adresse (un fichier SQLite effacé à une mise à jour la libérerait)."""
    if on_this_computer():
        return True
    admins = {a.strip().lower() for a in str(get_secret("ADMIN_EMAILS") or "").split(",") if a.strip()}
    email = ((storage.get_user(user) or {}).get("email") or "").lower() if user else ""
    owner = storage.backend() == "postgres" and hashlib.sha256(email.encode()).hexdigest() == OWNER
    return bool(email) and (email in admins or owner)


def setting(user: str | None, key: str, default=None):
    """Une préférence de l'utilisateur, ou la valeur par défaut pour un visiteur non connecté."""
    return storage.get_setting(user, key, default) if user else default


# --- Chargement des données : en cache, bornées, et résistantes aux pannes (étapes 6 et 25) -----------------
# - chaque fonction est en cache (st.cache_data) : une source n'est interrogée qu'une fois pour tous les visiteurs,
#   et Streamlit garantit qu'un seul visiteur la recharge quand le cache expire (les autres attendent son résultat) ;
# - max_entries borne les caches qui dépendent d'un paramètre (un symbole, une recherche…) : sans limite, des
#   milliers de visiteurs les feraient grossir jusqu'à saturer la mémoire du serveur ;
# - une erreur n'est jamais mise en cache : on montre la dernière réponse réussie (LAST_GOOD) et on réessaie
#   au prochain affichage, au lieu de garder une page vide pour tout le monde pendant toute la durée du cache ;
# - pendant l'attente du réseau, le visiteur rend sa place dans la file d'attente (@_network).

LAST_GOOD = capacity.Memory(max_entries=600, ttl=24 * 3600)  # une fiche d'entreprise en remplit environ huit
# Cache négatif : un symbole ou un identifiant inconnu (réponse vide) est retenu 5 minutes, sans rappeler le réseau
# à chaque rerun ; mémoire bornée, séparée de LAST_GOOD (qui ne reçoit jamais d'inconnu).
UNKNOWN = capacity.Memory(max_entries=1000, ttl=300)


def _network(func):
    """Pendant un appel réseau (lent, mais sans calcul), la place dans la file d'attente est rendue."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        with capacity.QUEUE.released():
            return func(*args, **kwargs)
    return wrapper


def _resilient(name: str, fetch, *args, empty=None):
    """Appelle `fetch(*args)` (une fonction en cache) ; en cas d'échec, la dernière réponse réussie, sinon `empty`."""
    key = f"{name}|{args!r}"
    if (known := UNKNOWN.get(key)) is not None:  # déjà vu inconnu il y a moins de 5 minutes
        return known[0]
    if LIVE["on"]:  # étape 64 : la réponse connue tout de suite, sa mise à jour en arrière-plan
        if visitor := get_script_run_ctx(suppress_warning=True) is not None:
            LIVE["seen"] = time.monotonic()
        value, age = LAST_GOOD.get(key), _age(key)
        if value is not None and age is not None and age < max(3600, 8 * _ttl(name)):
            if age > _ttl(name):
                _behind(key, lambda: _remember(key, _raw(fetch)(*args)))
            return _own(value)
        # rien de connu : un seul téléchargement à la fois, partagé par le visiteur et le fil d'arrière-plan
        with (st.spinner(SPINNERS[name]) if visitor and name in SPINNERS else nullcontext()), \
                capacity.QUEUE.released(), _flight(key):
            if (value := LAST_GOOD.get(key)) is not None and (_age(key) or 1e9) < _ttl(name):
                return _own(value)
            return _own(_fetch_now(key, _raw(fetch), args, empty))
    return _fetch_now(key, fetch, args, empty)


def _fetch_now(key: str, fetch, args, empty):
    try:
        value = fetch(*args)
    except LookupError:  # réponse vide : inconnu, sauf si on a déjà eu mieux ; retenu 5 minutes
        found = LAST_GOOD.get(key)
        if found is None:
            UNKNOWN.put(key, (empty,))
        return empty if found is None else found
    except Exception:  # réseau, quota (429), format inattendu… : rien n'est mis en cache, on réessaiera
        found = LAST_GOOD.get(key)
        return empty if found is None else found
    if value is None:  # inconnu confirmé (ex. identifiant CoinGecko) : pas de None dans LAST_GOOD
        UNKNOWN.put(key, (None,))
        return None
    return _remember(key, value)


# --- Étape 64 : le site toujours prêt ---------------------------------------------------------------------------------
# Un cache qui expire fait attendre le visiteur suivant : 10 s sur l'accueil, 47 s sur le Terminal quand personne n'était
# venu depuis longtemps. Deux règles à la place :
# 1. une réponse connue s'affiche tout de suite, même un peu ancienne ; si elle a dépassé son âge (`TTLS`), elle est
#    redemandée en arrière-plan pour l'affichage suivant (jamais plus d'une heure de retard, ou 8 fois son âge normal) ;
# 2. un fil recharge sans arrêt ce que les pages montrent (`_warm_list`), à son rythme quand il y a du monde, cinq fois
#    moins souvent quand il n'y a personne depuis dix minutes, pour ménager les quotas.
# Tout est éteint tant que `start_warmers` n'a pas été appelée (app.py), donc aussi pendant les tests.
LIVE = {"on": False, "seen": 0.0}
TTLS = {"quotes": 60, "world": 120, "cac40": 120, "place": 900, "africa": 300, "crypto_markets": 300, "crypto_spot": 20,
        "crypto_overview": 300, "euro_rates": 600, "fear_greed": 3600, "macro": 6 * 3600, "yield_curves": 6 * 3600,
        "calendar": 6 * 3600, "profile": 6 * 3600, "search": 3600, "overview": 6 * 3600, "ratios": 6 * 3600, "income": 6 * 3600,
        "dividends": 6 * 3600, "analysts": 6 * 3600, "coin": 600, "coin_texts": 6 * 3600, "coin_chart": 600,
        "coin_search": 3600}
SPINNERS = {"place": "Chargement des cours de la place…", "cac40": "Chargement des 40 valeurs du CAC 40…",
            "crypto_markets": "Cours des cryptomonnaies…", "macro": "Statistiques officielles (BCE, Réserve fédérale)…",
            "closes": "Téléchargement des historiques…", "followed": "Récupération de tes fils dédiés…"}
_FLIGHTS: dict[str, list] = {}  # clé → [verrou, nombre de fils qui s'en servent]
# clé → (heure de la réponse, la réponse) ; la même taille que LAST_GOOD, sinon elle retient ce que LAST_GOOD a oublié
_STAMPS = capacity.Memory(max_entries=600, ttl=24 * 3600)
_BEHIND: dict[str, float] = {}  # clé → heure du dernier essai en arrière-plan
_BEHIND_LOCK = threading.Lock()
_BEHIND_SLOTS = threading.Semaphore(4)  # au plus quatre rechargements à la fois


def _ttl(name: str) -> float:
    return TTLS.get(name, 900)


def _raw(fetch):
    """La fonction sans le cache de Streamlit (qui la ferait attendre ou répondre une valeur ancienne)."""
    return getattr(fetch, "__wrapped__", fetch)


def _own(value):
    """Une copie légère pour la page : la trier ou la compléter ne change pas la réponse gardée pour tout le monde."""
    if isinstance(value, tuple) and type(value) is tuple:
        return tuple(_own(part) for part in value)
    if type(value) in (list, dict) or type(value).__name__ in ("DataFrame", "Series"):
        return value.copy()
    return value


def _remember(key: str, value):
    LAST_GOOD.put(key, value)
    # des indicateurs manquent (statistiques officielles, ou fiche minimale d'une action) : nouvel essai dans cinq minutes
    partial = (key.startswith("macro|") and value[1]) or (
        key.startswith("overview|") and value.get("quoteType") == "EQUITY" and value.get("marketCap") is None)
    _STAMPS.put(key, (time.monotonic() - (6 * 3600 - 300 if partial else 0), value))
    return value


def _age(key: str) -> float | None:
    """L'âge en secondes de la réponse gardée, ou None si elle ne vient pas de `_remember`."""
    stamp = _STAMPS.get(key)
    return time.monotonic() - stamp[0] if stamp and stamp[1] is LAST_GOOD.get(key) else None


@contextmanager
def _flight(key: str):
    """Le verrou d'une donnée ; oublié quand plus personne ne s'en sert."""
    with _BEHIND_LOCK:
        entry = _FLIGHTS.setdefault(key, [threading.Lock(), 0])
        entry[1] += 1
    try:
        with entry[0]:
            yield
    finally:
        with _BEHIND_LOCK:
            entry[1] -= 1
            if not entry[1]:
                _FLIGHTS.pop(key, None)


def _behind(key: str, job) -> None:
    """Lance `job` en arrière-plan ; une seule fois à la fois par clé, et pas plus d'un essai toutes les 20 secondes."""
    now = time.monotonic()
    with _BEHIND_LOCK:
        if now - _BEHIND.get(key, -1e9) < 20:
            return
        if len(_BEHIND) > 3000:  # les vieilles clés (une par symbole visité) ne s'accumulent pas
            for old in [k for k, at in _BEHIND.items() if now - at > 600]:
                del _BEHIND[old]
        _BEHIND[key] = now + 120  # en cours : personne d'autre (au plus deux minutes)

    def run():
        try:
            with _BEHIND_SLOTS:
                job()
        except Exception:  # réseau, quota, réponse vide : la valeur connue reste, on réessaiera
            pass
        finally:
            with _BEHIND_LOCK:
                _BEHIND[key] = time.monotonic()

    threading.Thread(target=run, name="fv-behind", daemon=True).start()


def prepare(*jobs: tuple[str, object]) -> None:
    """Lance ensemble, en arrière-plan, ce qu'une page va demander l'un après l'autre : (clé, chargement). La page attend
    ensuite chaque réponse déjà en route (`_flight`), au lieu de la commander à son tour. Rien pendant les tests."""
    if LIVE["on"]:
        for key, load in jobs:
            _behind(f"avance|{key}", load)


def _warm_list() -> list[tuple]:
    """Ce que les pages montrent : (nom, chargement, intervalle en secondes). L'accueil d'abord."""
    year = date.today().year
    return [
        ("quotes", load_quotes, 60), ("world", load_world, 120), ("cac40", load_cac40, 180),
        ("usa", lambda: load_place("usa"), 600), ("crypto", load_crypto, 120), ("africa", load_africa, 600),
        ("canada", lambda: load_place("canada"), 600), ("euro", load_euro_rates, 900),
        ("sp500", lambda: load_history("^GSPC", "5y"), 900), ("peur", load_fear_greed, 3600),
        ("comparer", lambda: load_closes(("AAPL", "MC.PA", "TTE.PA", "AIR.PA"), "1y"), 900),
        ("macro", lambda: load_macro(f"{year - 10}-01-01"), 300),
        ("taux", lambda: load_yield_curves(f"{year - 2}-01-01"), 3 * 3600),
    ]


def _warm_loop() -> None:
    done: dict[str, float] = {}
    if ARTICLES.get(_articles_key(api_keys())) is None:
        threading.Thread(target=refresh_articles, args=(api_keys(),), name="fv-articles-0", daemon=True).start()
    while True:
        now = time.monotonic()
        quiet = 5 if done and now - LIVE["seen"] > 600 else 1  # personne depuis dix minutes : cinq fois moins souvent
        for name, load, every in _warm_list():
            if now - done.get(name, -1e9) >= every * quiet:
                done[name] = now
                _behind(f"warm|{name}", load)
        time.sleep(10)


@st.cache_resource(show_spinner=False)
def _warmers() -> threading.Thread:
    LIVE["on"] = True
    LIVE["seen"] = time.monotonic()
    thread = threading.Thread(target=_warm_loop, name="fv-warm", daemon=True)
    thread.start()
    return thread


def start_warmers() -> None:
    """Lance le rechargement continu, une fois par serveur (app.py)."""
    _warmers()


def _not_empty(value):
    """Une réponse vide est traitée comme une panne : elle ne doit pas rester en cache."""
    if value is None or (hasattr(value, "__len__") and len(value) == 0):
        raise LookupError("réponse vide")
    return value


# Les dépêches, toujours prêtes. Le serveur reste allumé (Railway, guide 25) : un fil d'arrière-plan recollecte les
# 43 sources toutes les 15 minutes, même sans visiteur, et chaque visiteur reçoit aussitôt la dernière collecte
# réussie. Avant, le cache expirait au bout de 15 minutes et le premier visiteur suivant attendait 10 à 15 s la
# collecte (« Récupération des actualités… »). Seul le premier visiteur après un redémarrage attend encore, et ceux
# qui arrivent en même temps attendent la même collecte (verrou). Une collecte ratée garde la précédente.
ARTICLES_EVERY = int(os.environ.get("FINVEILLE_ARTICLES_EVERY", 900))  # 15 min, pour ménager les quotas des API
ARTICLES = capacity.Memory(max_entries=4, ttl=7 * 86400)  # clé des API → (heure de la collecte, résultat)
_ARTICLES_LOCK = threading.Lock()  # une seule collecte à la fois
_NO_ARTICLES = ["Aucune source ne répond pour le moment"]


def _articles_key(keys: dict[str, str | None]) -> str:
    return repr(sorted(keys.items()))


def _collect(keys: dict[str, str | None]) -> None:
    """Collecte les dépêches et range le résultat ; à appeler avec le verrou. Rien n'est rangé si tout est en panne."""
    articles, errors = collect_articles(keys)
    _not_empty(articles)
    ARTICLES.put(_articles_key(keys), (time.monotonic(), (articles, errors, datetime.now(timezone.utc))))


def refresh_articles(keys: dict[str, str | None]) -> None:
    """Recollecte en arrière-plan ; ne fait rien si une collecte est déjà en cours."""
    if not _ARTICLES_LOCK.acquire(blocking=False):
        return
    try:
        _collect(keys)
    except Exception:  # réseau, toutes les sources en panne… : on garde la collecte précédente, on réessaiera
        return
    finally:
        _ARTICLES_LOCK.release()
    # les logos des nouvelles sources aussi (hors du verrou), pour que le visiteur suivant ne les attende pas
    if found := ARTICLES.get(_articles_key(keys)):
        warm_favicons((article.url for article in found[1][0]), deadline=30)
        _warm_pictures(found[1][0])


def _warm_pictures(articles) -> None:
    """Les photos de la une et des vignettes du fil, lues d'avance : ce sont des pages d'autres sites, parfois lentes."""
    now = datetime.now(timezone.utc)
    front = relevance.front_rank(relevance.group_stories(only_french(articles)), now)
    wanted = [a for a, _ in front[:16]] + list(articles[:24])
    images.share_images(list(dict.fromkeys(a.url for a in wanted if not a.image)))


@st.cache_resource(show_spinner=False)
def _articles_warmer() -> threading.Thread:
    """Le fil d'arrière-plan, lancé une seule fois par serveur, à la première visite."""
    def loop():
        while True:
            time.sleep(ARTICLES_EVERY)
            refresh_articles(api_keys())
    thread = threading.Thread(target=loop, name="fv-articles", daemon=True)
    thread.start()
    return thread


def load_articles(keys: dict[str, str | None]):
    """La dernière collecte des dépêches, sans attendre : (articles, erreurs, heure de la collecte)."""
    _articles_warmer()
    found = ARTICLES.get(_articles_key(keys))
    if found is None:  # rien encore depuis le démarrage : on attend la collecte (la même pour tous)
        with st.spinner("Récupération des actualités…"), capacity.QUEUE.released(), _ARTICLES_LOCK:
            if ARTICLES.get(_articles_key(keys)) is None:
                try:
                    _collect(keys)
                except Exception:
                    pass
        found = ARTICLES.get(_articles_key(keys))
        if found is None:
            return [], _NO_ARTICLES, datetime.now(timezone.utc)
    elif time.monotonic() - found[0] > ARTICLES_EVERY and not _ARTICLES_LOCK.locked():
        # le fil d'arrière-plan a pris du retard (ou s'est arrêté) : on relance une collecte sans faire attendre
        threading.Thread(target=refresh_articles, args=(keys,), daemon=True).start()
    loaded = found[1]
    warm_favicons(article.url for article in loaded[0])  # les logos des sources, avant d'afficher le fil
    return loaded


def _clear_articles() -> None:
    """Bouton « Actualiser » du fil : la prochaine lecture attend une collecte neuve (celle en cours, s'il y en a une)."""
    ARTICLES.clear()


load_articles.clear = _clear_articles


@st.cache_data(ttl=900, max_entries=8, show_spinner=False)
def load_trends(collected: datetime, french: bool = False) -> list[tuple[str, int, int]]:
    """Les sujets qui montent, calculés une fois par collecte (`collected` sert de clé) au lieu d'une fois par
    visiteur : le calcul parcourt toutes les dépêches. `french` : d'après les seules sources en français."""
    articles, _, _ = load_articles(api_keys())
    return analytics.distinct_topics(only_french(articles) if french else articles, datetime.now(timezone.utc), minimum=2 if french else 3)


def realtime_note() -> str:
    """La légende des cours (temps réel ou différés) : les actions américaines le sont avec la clé Finnhub."""
    return theme.quotes_note(bool(get_secret("FINNHUB_API_KEY")))


def _known(name: str, *args):
    """Les derniers cours connus d'un chargement (ceux que `_resilient` a rangés dans LAST_GOOD), ou None."""
    return LAST_GOOD.get(f"{name}|{args!r}")


def _realtime(quotes: list) -> list:
    """Les actions américaines au prix temps réel de Finnhub, si la clé FINNHUB_API_KEY existe (sinon : inchangés)."""
    try:
        return realtime.apply_finnhub(quotes, get_secret("FINNHUB_API_KEY"))
    except Exception:  # Finnhub ne doit jamais priver la page des cours de Yahoo
        return quotes


@st.cache_data(ttl=60, max_entries=2, show_spinner=False)
@_network
def _quotes():
    return realtime.over_24h(
        _not_empty(market.sane_quotes(market.fetch_quotes_with_fallback(fetch=fetch_quotes), _known("quotes"))))


def quotes_ready() -> bool:
    """Vrai si les cours du bandeau sont déjà en mémoire : les afficher ne fera attendre personne."""
    return _known("quotes") is not None


def load_quotes():
    """Cours des marchés (Yahoo, différés), rafraîchis au plus toutes les 45 secondes ; les derniers connus si Yahoo ne
    répond pas (ou s'il a répondu 429 il y a moins de 2 minutes : core.market.yahoo_paused)."""
    return _resilient("quotes", _quotes, empty=[])


def hero_quotes(*symbols: str) -> list:
    """Les cours qui flottent dans l'en-tête d'une page : les données du bandeau, déjà en mémoire (aucun appel réseau
    de plus). Un symbole absent (source en panne) est simplement omis."""
    by_symbol = {quote.symbol: quote for quote in load_quotes()}
    return [by_symbol[symbol] for symbol in symbols if symbol in by_symbol]


@st.cache_data(ttl=900, max_entries=300, show_spinner="Récupération de tes fils dédiés…")
@_network
def _followed(follows: tuple[tuple[str, str, str], ...], keys: dict[str, str | None]):
    base, _, _ = load_articles(keys)
    rows = [{"kind": kind, "value": value, "label": label} for kind, value, label in follows]
    return collect_followed(rows, keys, base)


def load_followed(follows: tuple[tuple[str, str, str], ...], keys: dict[str, str | None]):
    """Fils dédiés aux suivis. `follows` est un tuple (et pas une liste) pour pouvoir servir de clé de cache."""
    loaded = _resilient("followed", _followed, follows, keys, empty=({}, ["Fils dédiés indisponibles"]))
    warm_favicons(article.url for articles in loaded[0].values() for article in articles)
    return loaded


@st.cache_data(ttl=3600, max_entries=500, show_spinner=False)
@_network
def _search(query: str):
    return market.search_companies(query)


def search_companies(query: str):
    return _resilient("search", _search, query, empty=[])


@st.cache_data(ttl=6 * 3600, max_entries=500, show_spinner=False)
@_network
def _profile(symbol: str) -> dict:
    return _not_empty(market.company_profile(symbol))


def load_profile(symbol: str) -> dict:
    """Fiche d'une entreprise, gardée 6 heures (ces données changent peu)."""
    return _resilient("profile", _profile, symbol, empty={})


@st.cache_data(ttl=900, max_entries=500, show_spinner=False)
@_network
def _history(symbol: str, period: str):
    return _not_empty(market.price_history(symbol, period))


def load_history(symbol: str, period: str):
    return _resilient("history", _history, symbol, period)


# Les cours sont gardés symbole par symbole : deux visiteurs qui suivent LVMH partagent le même cours, même si le
# reste de leurs listes diffère (un cache par liste complète ne servirait presque jamais deux fois).
SYMBOL_QUOTES = capacity.Memory(max_entries=3000, ttl=120)


def load_symbol_quotes(symbols: tuple[str, ...], labels: dict[str, str] | None = None,
                       group: str = "") -> dict:
    """Cotations d'une liste de symboles, rangées par symbole : {"MC.PA": Quote, …}."""
    found = {s: q for s in symbols if (q := SYMBOL_QUOTES.get(f"{group}|{s}")) is not None}
    missing = [s for s in symbols if s not in found]
    if missing and LIVE["on"]:  # connus depuis moins d'une heure : affichés tout de suite, rechargés en arrière-plan
        recent = {s: LAST_GOOD.get(f"symbol|{group}|{s}") for s in missing
                  if (_age(f"symbol|{group}|{s}") or 1e9) < 3600}
        if len(recent) == len(missing):
            _behind(f"symbols|{group}|{sorted(missing)}", lambda: _fetch_symbols(missing, labels, group))
            return found | recent
    if missing:
        with capacity.QUEUE.released(), _flight(f"symbols|{group}|{sorted(missing)}"):  # déjà en route (`prepare`) : on l'attend
            found |= {s: q for s in missing if (q := SYMBOL_QUOTES.get(f"{group}|{s}")) is not None}
            if left := [s for s in missing if s not in found]:
                found |= _fetch_symbols(left, labels, group)
        for symbol in missing:  # pas de réponse : le dernier cours connu, s'il y en a un
            if symbol not in found and (last := LAST_GOOD.get(f"symbol|{group}|{symbol}")) is not None:
                found[symbol] = last
    return found


def _fetch_symbols(missing: list[str], labels: dict[str, str] | None, group: str) -> dict:
    """Télécharge les cours de ces symboles et les range ; seuls ceux qui ont répondu sont renvoyés."""
    found = {}
    if missing:
        try:
            with capacity.QUEUE.released():
                fetched = fetch_quotes([(s, (labels or {}).get(s, s), group, "%") for s in missing])
        except Exception:
            fetched = []
        for quote in _realtime(fetched):
            if (quote := market.sanity(quote, LAST_GOOD.get(f"symbol|{group}|{quote.symbol}"))) is None:
                continue  # cours absurde et rien de connu avant
            SYMBOL_QUOTES.put(f"{group}|{quote.symbol}", quote)
            _remember(f"symbol|{group}|{quote.symbol}", quote)
            found[quote.symbol] = quote
    return found


def load_followed_quotes(companies: tuple[tuple[str, str], ...]):
    """Cours des entreprises suivies (même format que la page Marchés)."""
    labels = dict(companies)
    quotes = load_symbol_quotes(tuple(labels), labels, "Mes entreprises")
    return [quotes[symbol] for symbol in labels if symbol in quotes]


@st.cache_data(ttl=120, max_entries=2, show_spinner="Chargement des 40 valeurs du CAC 40…")
@_network
def _cac40():
    quotes = fetch_quotes([(symbol, name, sector, "%") for symbol, name, sector in market.CAC40])
    return _not_empty(market.sane_quotes(quotes, _known("cac40")))


def load_cac40():
    return _resilient("cac40", _cac40, empty=[])


@st.cache_data(ttl=900, max_entries=4, show_spinner="Chargement des cours de la place…")
@_network
def _place(key: str):
    index, members = market.fetch_place(key, fetch=fetch_quotes)
    _not_empty(members)
    known_index, known_members = _known("place", key) or (None, [])
    members = market.sane_quotes(_realtime(members), known_members)
    index = market.sanity(index, known_index) if index else None
    return index, members


def load_place(key: str):
    """Une place de la page Marchés (clé de `market.PLACES`) : (le cours de son indice ou None, les cours de ses
    valeurs), gardés 15 minutes. Sans réponse : (None, [])."""
    return _resilient("place", _place, key, empty=(None, []))


@st.cache_data(ttl=120, max_entries=2, show_spinner=False)
@_network
def _world():
    quotes = fetch_quotes([(symbol, name, country, "%") for symbol, name, country in market.WORLD])
    return _not_empty(market.sane_quotes(_realtime(quotes), _known("world")))


def load_world() -> list:
    """Les cours des géants mondiaux (le film du jour de l'accueil), gardés 1 minute : Yahoo (différé), et Finnhub
    (temps réel) pour les actions américaines si la clé FINNHUB_API_KEY existe."""
    return _resilient("world", _world, empty=[])


def known_world() -> list:
    """Les cours des géants mondiaux déjà en mémoire (aucun appel réseau), ou une liste vide."""
    return LAST_GOOD.get("world|()") or []


@st.cache_data(ttl=300, max_entries=2, show_spinner=False)
@_network
def _africa():
    from core import africa

    indices, stocks = africa.fetch_africa(fetch=fetch_quotes)
    _not_empty(indices + stocks)
    known_indices, known_stocks = _known("africa") or ([], [])
    indices, stocks = market.sane_quotes(indices, known_indices), market.sane_quotes(stocks, known_stocks)
    try:  # étape 50 : la clôture du jour des bourses sans historique, pour construire leur courbe jour après jour
        storage.save_closes([(q.symbol, str(q.history.index[-1].date()), q.last) for q in indices + stocks if ":" in q.symbol])
    except Exception:  # la base indisponible ne doit pas priver la page de ses cours
        pass
    return indices, stocks


def load_africa() -> tuple[list, list]:
    """Les bourses africaines (core/africa.py) : (indices, actions), gardés 5 minutes (leurs bourses publient la
    dernière séance, inutile d'aller plus vite)."""
    return _resilient("africa", _africa, empty=([], []))


def known_africa() -> tuple[list, list]:
    """Les bourses africaines déjà en mémoire (aucun appel réseau), ou deux listes vides."""
    return LAST_GOOD.get("africa|()") or ([], [])


def known_cac40() -> list:
    """Les cours du CAC 40 déjà en mémoire (aucun appel réseau), ou une liste vide si personne ne les a demandés."""
    return LAST_GOOD.get("cac40|()") or []


def warm_cac40() -> list:
    """Cherche les cours du CAC 40 sans indicateur de chargement : le décor 3D du fil peut attendre, le visiteur lit.
    (Le conteneur « fvquiet » est caché par theme.py.)"""
    with st.container(key="fvquiet"):
        return load_cac40()


@st.cache_data(ttl=600, max_entries=2, show_spinner=False)
@_network
def _euro_rates() -> dict[str, float]:
    return _not_empty(market.euro_rates())


def load_euro_rates() -> dict[str, float]:
    return _resilient("euro_rates", _euro_rates, empty={})


@st.cache_data(ttl=300, max_entries=2, show_spinner="Cours des cryptomonnaies…")
@_network
def _crypto_markets() -> list:
    return _not_empty(crypto.sane_coins(crypto.fetch_markets(), _known("crypto_markets")))


def _usd_eur() -> float:
    """Combien vaut un dollar en euros : le taux de Yahoo déjà connu du site, sinon celui de Coinbase."""
    if (rate := load_euro_rates().get("USD")):
        return 1 / rate
    return crypto.fetch_usd_eur()


@st.cache_data(ttl=20, max_entries=4, show_spinner=False)
@_network
def _crypto_spot(symbols: tuple[str, ...]) -> dict:
    spot = realtime.crypto_spot(symbols, usd_eur=_usd_eur)
    if not spot:  # ni LookupError (retenu 5 minutes comme « inconnu ») ni cache : on réessaie à l'affichage suivant
        raise RuntimeError("aucun prix temps réel")
    return spot


@st.cache_data(ttl=300, max_entries=2, show_spinner=False)
@_network
def _crypto_overview() -> dict:
    return _not_empty(crypto.fetch_global())


def load_crypto() -> tuple[list, dict]:
    """Les 20 premières cryptomonnaies et les chiffres du marché. Le classement, la capitalisation et les logos sont
    gardés 5 minutes (quota gratuit de CoinGecko ; CoinPaprika et CoinLore prennent le relais s'il refuse, voir
    core/crypto.py) ; le prix et la variation sur 24 h viennent en temps réel de Coinbase (Binance en secours), gardés
    20 secondes (`live`). Sans temps réel, le prix de la liste reste.

    Une erreur n'est jamais mise en cache : on réessaiera à l'affichage suivant. En attendant, on montre les
    derniers chiffres obtenus, s'il y en a.
    """
    coins = _resilient("crypto_markets", _crypto_markets, empty=[])
    if coins:
        spot = _resilient("crypto_spot", _crypto_spot, tuple(coin.symbol for coin in coins), empty={})
        coins = crypto.with_spot(coins, spot)
    return coins, _resilient("crypto_overview", _crypto_overview, empty={})


@st.cache_data(ttl=3600, max_entries=2, show_spinner=False)
@_network
def _fear_greed() -> list:
    return _not_empty(crypto.fetch_fear_greed(365))


def load_fear_greed() -> list:
    """L'indice peur et avidité sur un an (publié une fois par jour)."""
    return _resilient("fear_greed", _fear_greed, empty=[])


@st.cache_data(ttl=6 * 3600, max_entries=10, show_spinner="Chargement des statistiques officielles (BCE, Réserve fédérale)…")
@_network
def _macro(start: str) -> tuple[dict, list[str]]:
    data, errors = macro.fetch_all(start)
    known = (_known("macro", start) or ({}, []))[0]  # un indicateur en panne garde ses chiffres précédents
    return _not_empty({**known, **data}), errors


def load_macro(start: str) -> tuple[dict, list[str]]:
    """Les indicateurs économiques : publiés au plus une fois par jour, on les garde 6 heures."""
    return _resilient("macro", _macro, start, empty=({}, ["Statistiques officielles indisponibles"]))


@st.cache_data(ttl=6 * 3600, max_entries=10, show_spinner=False)
@_network
def _yield_curves(start: str) -> dict:
    return _not_empty(macro.fetch_yield_curves(start))


def load_yield_curves(start: str) -> dict:
    return _resilient("yield_curves", _yield_curves, start, empty={})  # une source en panne : section masquée


@st.cache_data(ttl=6 * 3600, max_entries=500, show_spinner=False)
@_network
def _calendar(symbol: str) -> dict:
    return market.company_calendar(symbol)


def load_calendar(symbol: str) -> dict:
    return _resilient("calendar", _calendar, symbol, empty={})


@st.cache_data(ttl=900, max_entries=200, show_spinner="Téléchargement des historiques…")
@_network
def _closes(symbols: tuple[str, ...], period: str):
    return _not_empty(market.closes_table(list(symbols), period))


def load_closes(symbols: tuple[str, ...], period: str):
    return _resilient("closes", _closes, symbols, period)


def company_choices(user: str | None = None) -> dict[str, str]:
    """Les entreprises proposées dans les listes : mes suivis d'abord, puis les grandes valeurs et le CAC 40."""
    choices = {f["value"]: f["label"] for f in storage.list_follows(user, "company")} if user else {}
    choices |= {symbol: name for symbol, (name, _, _) in COMPANIES.items() if symbol not in choices}
    choices |= {symbol: name for symbol, name, _ in market.CAC40 if symbol not in choices}
    return choices


def _update(user: str, article: Article, flag: str, value: bool, message: str) -> None:
    """Callback des boutons : enregistre le changement et prépare une petite notification.

    On n'appelle pas st.toast ici : un callback qui affiche quelque chose pendant la relance d'un
    fragment n'est pas pris en charge. Le message est affiché par flush_toast() au début de la page.
    """
    storage.set_flag(user, article, flag, value)
    st.session_state["fv_toast"] = message


def flush_toast() -> None:
    """Affiche la notification laissée par le dernier callback, s'il y en a une."""
    if message := st.session_state.pop("fv_toast", None):
        st.toast(message)


def _toggle_summary(article_id: str) -> None:
    key = f"summary_{article_id}"
    st.session_state[key] = not st.session_state.get(key, False)


def summary_html(summary: dict) -> str:
    """Le bloc « L'essentiel » : points clés, portée, moteur utilisé et avertissement."""
    points = "".join(f"<li>{esc(point)}</li>" for point in summary["points"])
    why = (f'<p class="fv-brief-why"><b>Pourquoi c\'est important.</b> {esc(summary["why"])}</p>'
           if summary.get("why") else "")
    note = f", {esc(summary['note'])}" if summary.get("note") else ""
    return (
        f'<aside class="fv-brief"><div class="fv-brief-head"><span>L\'essentiel</span>'
        f'<small>{esc(summary["engine"])}, {esc(summary["based_on"])}{note}</small></div>'
        f"<ul>{points}</ul>{why}"
        f'<p class="fv-brief-note">Résumé automatique : vérifie dans l\'article avant de citer un chiffre.</p></aside>'
    )


def show_summary(article: Article, user: str | None) -> None:
    """Affiche le résumé de l'article ; le calcule (puis l'enregistre) s'il n'existe pas encore."""
    summary = storage.get_summary(article.id)
    if summary is None:
        with st.spinner("Lecture et résumé de l'article…"), capacity.QUEUE.released():
            engine = setting(user, "summary_engine", "auto")
            summary = summarize(article, ai_keys(), engine).to_dict()
        storage.save_summary(article.id, summary)
    st.html(summary_html(summary))


def _save_note(user: str, article_id: str, widget_key: str) -> None:
    storage.save_note(user, article_id, st.session_state.get(widget_key, ""))
    st.session_state["fv_toast"] = "Note enregistrée"


# --- Logos des sources, servis par le site (vie privée) -------------------------------------------------
# Le navigateur du visiteur ne contacte jamais Google : c'est le serveur qui va chercher chaque logo (c'est donc
# l'adresse IP du serveur qui part chez Google, pas celle du visiteur), le garde en mémoire une semaine et l'insère
# dans la page en `data:`. En cas d'échec : une icône neutre (theme.fallback_icon), jamais une adresse externe.
FAVICON_SERVICE = "https://www.google.com/s2/favicons?domain={domain}&sz=64"
FAVICON_MAX_BYTES = 16_000
FAVICON_TYPES = ("image/png", "image/x-icon", "image/vnd.microsoft.icon", "image/jpeg", "image/gif", "image/webp")
_DOMAIN_RE = re.compile(r"[a-z0-9]([a-z0-9.-]{0,251}[a-z0-9])?")
_NO_FAVICON = capacity.Memory(max_entries=500, ttl=600)  # domaines sans logo : pas de nouvel essai avant 10 minutes
_WARM = capacity.Memory(max_entries=2000, ttl=3600)  # domaines déjà chargés : pas besoin de les redemander en parallèle


def _download_favicon(domain: str) -> str:
    """Le logo d'un site, en `data:` (base64). Lève une exception s'il manque, n'est pas une image ou est trop gros."""
    if not _DOMAIN_RE.fullmatch(domain):
        raise ValueError("domaine invalide")
    response = requests.get(FAVICON_SERVICE.format(domain=domain), timeout=4, headers={"User-Agent": "FinVeille"})
    response.raise_for_status()
    kind = response.headers.get("Content-Type", "").split(";")[0].strip().lower()
    if kind not in FAVICON_TYPES or not 0 < len(response.content) <= FAVICON_MAX_BYTES:
        raise ValueError("logo inutilisable")
    return f"data:{kind};base64,{base64.b64encode(response.content).decode()}"


@st.cache_data(ttl=7 * 86400, max_entries=500, show_spinner=False)
@_network
def _favicon(domain: str) -> str:
    return _download_favicon(domain)


# Étape 45 : chaque logo est aussi écrit dans static/favicons/, et la page pointe vers ce fichier, que le navigateur
# garde : en `data:`, les logos repartaient du serveur à chaque clic, une fois par dépêche. None (ou un dossier non
# inscriptible) : le logo reste en `data:`, comme avant.
FAVICON_DIR: Path | None = Path(__file__).resolve().parent / "static" / "favicons"
_FAVICON_EXT = {"image/png": "png", "image/x-icon": "ico", "image/vnd.microsoft.icon": "ico", "image/jpeg": "jpg",
                "image/gif": "gif", "image/webp": "webp"}


def _as_file(domain: str, uri: str) -> str:
    """L'adresse d'un logo servi comme fichier (écrit une fois), ou le `data:` tel quel si c'est impossible."""
    if FAVICON_DIR is None or not uri.startswith("data:") or not _DOMAIN_RE.fullmatch(domain):
        return uri
    kind, _, payload = uri[5:].partition(";base64,")
    ext = _FAVICON_EXT.get(kind)
    if not ext:
        return uri
    path = FAVICON_DIR / f"{domain}.{ext}"
    try:
        if not path.is_file():
            FAVICON_DIR.mkdir(parents=True, exist_ok=True)
            path.write_bytes(base64.b64decode(payload))
    except (OSError, ValueError):
        return uri
    return f"app/static/favicons/{domain}.{ext}"


def favicon(url: str) -> str:
    """Le logo du site d'une adresse (un fichier du site, sinon en `data:`) ; l'icône neutre si le serveur n'a pas pu
    le récupérer."""
    domain = theme.domain_of(url)
    if not domain or _NO_FAVICON.get(domain):
        return theme.fallback_icon(domain)
    try:
        return _as_file(domain, _favicon(domain))
    except Exception:  # service en panne, domaine inconnu, image refusée : rien n'est mis en cache, on réessaiera
        _NO_FAVICON.put(domain, True)
        return theme.fallback_icon(domain)


def warm_favicons(urls, deadline: float = 6.0) -> None:
    """Récupère en parallèle (6 fils) les logos pas encore en mémoire, avant d'afficher une liste, pour ne pas les
    attendre un par un. Au bout de `deadline` secondes, les retardataires sont laissés de côté (icône neutre pendant
    une minute) : un service lent ne doit pas bloquer la page."""
    cold = sorted({d for url in urls if (d := theme.domain_of(url)) and not _WARM.get(d)})
    if len(cold) > 1:
        context = get_script_run_ctx()  # sans lui, un fil ne peut pas lire le cache de Streamlit

        def attach() -> None:
            if context:
                add_script_run_ctx(threading.current_thread(), context)

        pool = ThreadPoolExecutor(max_workers=6, initializer=attach)
        jobs = {pool.submit(favicon, f"https://{domain}"): domain for domain in cold}
        with capacity.QUEUE.released():  # l'attente du réseau ne garde pas la place de ce visiteur dans la file
            _, late = wait(jobs, timeout=deadline)
        pool.shutdown(wait=False, cancel_futures=True)
        for job in late:
            _NO_FAVICON.put(jobs[job], True, ttl=60)
    for domain in cold:
        _WARM.put(domain, True)


def favicons(urls) -> dict[str, str]:
    """Les logos de plusieurs sites : {domaine: data URI}, à passer à `theme.favicon_url` ou `theme.sources_html`."""
    urls = list(urls)
    warm_favicons(urls)
    return {domain: favicon(f"https://{domain}") for url in urls if (domain := theme.domain_of(url))}


def article_html(article: Article, read: bool, layout: str = "row", echoes: list[str] | tuple = (), image: str | None = None) -> str:
    """Le HTML d'un article, selon sa présentation :

    - « lead » : la une, grande photo à gauche, titre et chapeau à droite ;
    - « tile » : une vignette, photo en haut, titre en dessous (les autres titres) ;
    - « row » : une ligne du fil, avec une petite photo à droite s'il y en a une ;
    - « compact » : une ligne de titre, sans chapeau ni photo.

    Sans vraie photo, rien n'est dessiné à la place : la une et les vignettes passent en version texte, avec un
    liseré à la couleur de la rubrique.
    """
    label = CATEGORIES.get(article.category, article.category)
    kicker = [theme.category_tag(article.category, label)]
    if layout != "tile":
        kicker.append(f'<span class="fv-src"><img src="{favicon(article.url)}" alt="" loading="lazy">'
                      f"{esc(article.source)}</span>")
    moment = [f'<time class="fv-time" datetime="{article.published.isoformat()}">{theme.clock(article.published)}</time>',
              f'<span class="fv-ago">{theme.time_ago(article.published)}</span>']
    if layout != "row":  # sur une ligne du fil, l'heure a sa propre colonne
        kicker += moment
    if echoes:
        kicker.append(f'<span class="fv-echo" title="Aussi dans {esc(", ".join(echoes))}">'
                      f"reprise par {theme._plural(len(echoes), 'autre média')}</span>")
    if read:
        kicker.append('<span class="fv-flag">Lu</span>')
    heading = "h3"  # sous le titre de section (h2) : la une comme les autres, sa taille vient du CSS
    link = f'href="{safe_url(article.url)}" target="_blank" rel="noopener"'
    title = esc(theme.tidy(article.title))
    if layout == "lead":  # la une : les mots du titre apparaissent l'un après l'autre (theme.py)
        title = " ".join(f'<span class="fv-w" style="--i:{i}">{word}</span>' for i, word in enumerate(title.split(" ")))
    with_dek = article.summary and (layout in ("lead", "row") or (layout == "tile" and not image))
    text = (
        f'<div class="fv-kicker">{"".join(kicker)}</div>'
        f'<{heading} class="fv-headline"><a {link}>{title}</a></{heading}>'
        + (f'<p class="fv-dek">{esc(article.summary)}</p>' if with_dek else "")
        + (f'<p class="fv-tile-src"><img src="{favicon(article.url)}" alt="" loading="lazy">'
           f"{esc(article.source)}</p>" if layout == "tile" else "")
    )
    classes = f'fv-item layout-{layout}{" is-read" if read else ""}{" is-compact" if layout == "compact" else ""}'
    color = theme.CATEGORY_COLORS.get(article.category, theme.BRAND)
    if layout in ("lead", "tile"):
        extra = " fv-lead" if layout == "lead" else ""
        if not image:
            return f'<article class="{classes}{extra} no-media" style="--c:{color}"><div class="fv-item-text">{text}</div></article>'
        return (f'<article class="{classes}{extra}"><a class="fv-media" {link} tabindex="-1" aria-hidden="true">'
                f'<img src="{safe_url(image)}" alt="" loading="lazy"></a><div class="fv-item-text">{text}</div></article>')
    if layout == "row" and not image:
        return f'<article class="{classes}"><div class="fv-when">{"".join(moment)}</div><div class="fv-item-text">{text}</div></article>'
    if layout == "row":
        return (f'<article class="{classes} has-thumb"><div class="fv-when">{"".join(moment)}</div><div class="fv-item-text">{text}</div>'
                f'<a class="fv-thumb" {link} tabindex="-1" aria-hidden="true"><img src="{safe_url(image)}" alt="" loading="lazy"></a></article>')
    return f'<article class="{classes}">{text}</article>'


def article_card(
    article: Article,
    status: dict[str, bool],
    key_prefix: str,
    lead: bool = False,
    compact: bool = False,
    note: str | None = None,
    with_note: bool = False,
    user: str | None = None,
    echoes: list[str] | tuple = (),
    show_image: bool = True,
    tile: bool = False,
    image: str | None = None,
) -> None:
    """Affiche un article et ses boutons d'action.

    - `key_prefix` rend les clés des boutons uniques quand le même article apparaît sur plusieurs pages ;
    - `lead` (la une), `tile` (vignette) ou `compact` (une ligne) : la présentation, sinon une ligne avec image ;
    - `note` / `with_note` : affiche la note personnelle et le bouton pour l'écrire (page Favoris) ;
    - `user` : l'utilisateur connecté ; sans utilisateur, seuls « Lire » et « Résumé » sont proposés ;
    - `echoes` : les autres médias qui racontent l'histoire ; `show_image`, `image` : la photo à afficher.
    """
    favorite, read, hidden = status["is_favorite"], status["is_read"], status["is_hidden"]
    key = f"{key_prefix}_{article.id}"
    layout = "lead" if lead else "tile" if tile else "compact" if compact else "row"
    picture = (image or article.image) if show_image and layout != "compact" else None
    picture = images.sized(picture, {"lead": 1200, "tile": 800}.get(layout, 480))

    # La clé du conteneur devient une classe CSS (st-key-fvcard_…) que theme.CSS met en forme.
    summary_open = st.session_state.get(f"summary_{article.id}", False)

    kind = {"lead": "fvlead", "tile": "fvtile", "compact": "fvcompact", "row": "fvcard"}[layout]
    with st.container(key=f"{kind}_{key}", gap="small"):
        st.html(article_html(article, read, layout, echoes, picture))
        if note:
            st.html(f'<blockquote class="fv-note-block"><b>Ma note</b>{esc(note)}</blockquote>')
        if summary_open:
            show_summary(article, user)
        short = layout == "tile"  # vignette étroite : des icônes seules (le texte est dans l'infobulle)
        with st.container(horizontal=True, gap="small", key=f"fvactions_{'open_' if summary_open or note else ''}{key}"):
            st.link_button(
                "" if short else "Lire", article.url, icon=":material/article:", key=f"{key}_open",
                type="tertiary", help="Lire l'article sur le site de la source",
                on_click=_update if user else "ignore",
                args=(user, article, "is_read", True, "Article marqué comme lu") if user else None,
            )
            st.button(
                "" if short else "Fermer le résumé" if summary_open else "Résumé",
                icon=":material/close:" if short and summary_open else ":material/subject:",
                key=f"{key}_sum",
                type="tertiary",
                help="Résumé automatique de l'article en quelques points",
                on_click=_toggle_summary,
                args=(article.id,),
            )
            if user:
                st.button(
                    "" if short else "Retirer" if favorite else "Garder",
                    icon=":material/bookmark:" if favorite else ":material/bookmark_border:",
                    key=f"{key}_fav",
                    type="tertiary",
                    help="Retirer des favoris" if favorite else "Ajouter aux favoris",
                    on_click=_update,
                    args=(user, article, "is_favorite", not favorite, "Favori retiré" if favorite else "Ajouté aux favoris"),
                )
            if user and not short:
                st.button(
                    "Non lu" if read else "Lu",
                    icon=":material/radio_button_unchecked:" if read else ":material/check:",
                    key=f"{key}_read",
                    type="tertiary",
                    on_click=_update,
                    args=(user, article, "is_read", not read, "Marqué comme non lu" if read else "Marqué comme lu"),
                )
                st.button(
                    "Réafficher" if hidden else "Masquer",
                    icon=":material/visibility:" if hidden else ":material/visibility_off:",
                    key=f"{key}_hide",
                    type="tertiary",
                    on_click=_update,
                    args=(user, article, "is_hidden", not hidden, "Article réaffiché" if hidden else "Article masqué"),
                )
            if with_note and user:
                with st.popover("Modifier la note" if note else "Annoter", icon=":material/edit_note:", type="tertiary"):
                    st.text_area("Ma note", value=note or "", key=f"{key}_note", height=110,
                                 placeholder="Pourquoi cet article t'intéresse, à quoi il te servira…")
                    st.button("Enregistrer", key=f"{key}_note_save", type="primary",
                              on_click=_save_note, args=(user, article.id, f"{key}_note"))


# --- Fréquentation (étape 48) ------------------------------------------------------------------------------------
BOTS = ("bot", "spider", "crawl", "slurp", "preview", "headless", "monitor", "curl", "python-requests")


def on_phone(agent: str | None = None) -> bool:
    """La page est demandée par un téléphone (ou une tablette), d'après ce que le navigateur annonce."""
    if agent is None:
        agent = st.context.headers.get("User-Agent") or ""
    return any(word in agent.lower() for word in ("mobi", "android", "iphone"))


def count_visit(page_path: str) -> None:
    """Compte la visite (une fois par session) et la page affichée, de façon anonyme : on ne garde que le jour, la
    sorte d'appareil et le nom de la page. Les robots ne comptent pas. Une panne de la base n'empêche jamais la page
    de s'afficher. Une ligne « visite » part aussi dans les journaux du serveur (Railway)."""
    try:
        agent = (st.context.headers.get("User-Agent") or "").lower()
        if not agent or any(word in agent for word in BOTS):
            return
        day = datetime.now(timezone.utc).date().isoformat()
        page = page_path or "accueil"
        if not st.session_state.get("fv_counted"):
            st.session_state.fv_counted = True
            device = "mobile" if on_phone(agent) else "desktop"
            storage.count_traffic(day, "visit", "all")
            storage.count_traffic(day, "device", device)
            print(f"visite : page={page} appareil={device}", flush=True)
        if st.session_state.get("fv_last_page") != page:
            st.session_state.fv_last_page = page
            storage.count_traffic(day, "page", page)
    except Exception:  # la mesure d'audience ne doit jamais casser le site
        pass
