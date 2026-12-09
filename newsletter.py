"""Le brief du matin par e-mail, envoyé par le serveur lui-même : abonnés sans compte (double opt-in) et comptes.

L'envoi ne dépend plus d'une tâche planifiée extérieure (GitHub Actions, qui ne tourne pas quand le site est hébergé
sur Railway) : un fil d'arrière-plan, lancé une seule fois par serveur comme celui des pages publiques
(public_pages.start), regarde toutes les 10 minutes s'il est l'heure d'envoyer. Il se sert de ce que le serveur a déjà
en mémoire (dépêches et cours : ui.ARTICLES, ui.LAST_GOOD), donc aucun appel réseau de plus.

- `newsletter_form(key)` : le formulaire d'inscription (pages « Le brief » et « Le fil ») ;
- `handle_links()` : les liens des e-mails (`/brief?abonnement=…` confirme, `/brief?desabonnement=…` désabonne) ;
- `send_daily_brief(now)` : l'envoi du jour, une fois par destinataire et par jour (même avec deux serveurs pendant un
  déploiement, grâce à `storage.claim_brief` et `storage.claim_setting`) ;
- `start()` : lance le fil.

Les tests mettent `ENABLED` à False (conftest) : le fil ne tourne jamais pendant les tests.
"""

from __future__ import annotations

import smtplib
import threading
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import streamlit as st

import theme
import ui
from core import accounts, notify, storage
from core.legal import DEFAULT_SITE_URL
from scripts import send_notifications as script

ENABLED = True  # les tests le mettent à False : aucun fil d'arrière-plan
PARIS = ZoneInfo("Europe/Paris")
EVERY = 10 * 60  # le fil regarde toutes les 10 minutes s'il y a un brief à envoyer
FIRST_DELAY = 60  # secondes d'attente au démarrage : le temps que les données arrivent
SEND_HOUR = 7  # pas d'envoi avant 7 h 00 à Paris, du lundi au vendredi
FALLBACK_HOUR = 9  # à partir de 9 h, on envoie avec ce qu'on a même sans les cours
MAX_TRIES = 3  # un envoi qui échoue pour une raison passagère est retenté, 3 essais au plus par jour

CONFIRM_EVERY = 10 * 60  # au plus un e-mail de confirmation par adresse toutes les 10 minutes
CONFIRM_PER_HOUR = 100  # et au plus 100 pour tout le site, quel que soit le nombre de sessions ouvertes par un robot
_lock = threading.Lock()
_confirmed_at: dict[str, float] = {}  # adresse → heure du dernier e-mail de confirmation
_confirm_log: list[float] = []  # heures des e-mails de confirmation de la dernière heure
_failed: dict[str, int] = {}  # « jour|destinataire » → échecs d'envoi du jour (en mémoire seulement)
_failed_day = [""]

CSS = '<style>[class*="st-key-fvnews"] { max-width: 34rem; }</style>'
PROMISE = "Gratuit, un e-mail par jour de Bourse, désabonnement en un clic."


def site_url() -> str:
    """L'adresse du site, pour les liens des e-mails (secret SITE_URL, « https://finveille.com » par défaut)."""
    return (ui.get_secret("SITE_URL") or DEFAULT_SITE_URL).rstrip("/")


def _paris(now: datetime | None) -> datetime:
    """L'heure donnée (ou maintenant) à Paris ; une heure sans fuseau est lue comme une heure de Paris."""
    if now is None:
        return datetime.now(PARIS)
    return now.astimezone(PARIS) if now.tzinfo else now.replace(tzinfo=PARIS)


# --- L'envoi du jour -----------------------------------------------------------------------------------------


def _memory() -> tuple[list, dict]:
    """Ce que le serveur a déjà en mémoire : (dépêches, {symbole: cotation}). Rien n'est demandé au réseau."""
    found = ui.ARTICLES.get(ui._articles_key(ui.api_keys()))
    articles = list(found[1][0]) if found else []
    quotes = {q.symbol: q for q in ui.LAST_GOOD.get("quotes|()") or []}
    return articles, quotes


def _may_retry(day: str, who: str, error: Exception) -> bool:
    """Faut-il retenter plus tard ? Non si l'adresse est refusée pour de bon, ou après MAX_TRIES échecs ce jour-là."""
    if isinstance(error, smtplib.SMTPRecipientsRefused) or (
            isinstance(error, smtplib.SMTPDataError) and error.smtp_code >= 500):
        return False
    with _lock:
        if _failed_day[0] != day:
            _failed.clear()
            _failed_day[0] = day
        _failed[who] = _failed.get(who, 0) + 1
        return _failed[who] < MAX_TRIES


def _deliver(message, settings, day: str, who: str, release) -> bool:
    """Envoie un message. En cas d'échec, `release()` rend sa place au destinataire s'il vaut la peine de réessayer ;
    le journal ne reçoit jamais d'adresse."""
    try:
        notify.send(message, settings)
    except Exception as error:  # un destinataire en échec n'arrête pas les autres
        print(f"brief : échec de l'envoi ({type(error).__name__})")
        if _may_retry(day, who, error):
            release()
        return False
    return True


def send_daily_brief(now: datetime | None = None) -> int:
    """Envoie le brief du jour, s'il est l'heure : du lundi au vendredi, dès 7 h 00 à Paris. Les abonnés confirmés
    reçoivent le contenu commun, les comptes qui ont coché « email_brief » le même brief avec leurs entreprises.
    Chacun n'est servi qu'une fois par jour. Renvoie le nombre d'e-mails envoyés (0 sans SMTP)."""
    local = _paris(now)
    if local.weekday() >= 5 or local.hour < SEND_HOUR:
        return 0
    settings = ui.smtp_settings()
    if settings is None:
        return 0
    day = local.date().isoformat()
    users = [u for u in storage.users_with_setting("email_brief") if u["email"]]
    # un abonné qui a aussi un compte avec le réglage ne reçoit qu'un seul brief : celui du compte
    by_account = {u["email"].strip().lower() for u in users}
    subscribers = [s for s in storage.confirmed_subscribers() if s["last_sent"] != day and s["email"] not in by_account]
    users = [u for u in users if storage.get_setting(u["user_id"], "brief_sent") != day]
    if not subscribers and not users:
        return 0

    articles, quotes = _memory()
    base = script.common_brief(local, articles, quotes)  # le contenu commun, calculé une seule fois
    if not base.headlines:  # aucune dépêche récente en mémoire : on réessaiera dans 10 minutes
        return 0
    if not quotes and local.hour < FALLBACK_HOUR:  # les cours n'ont pas encore été lus : on leur laisse jusqu'à 9 h
        return 0

    site = site_url()
    sent = 0
    for subscriber in subscribers:
        email = subscriber["email"]
        if storage.claim_brief(email, day):  # réservé avant l'envoi : deux serveurs ne l'envoient pas deux fois
            message = script.subscriber_email(base, settings.sender, subscriber, site)
            sent += _deliver(message, settings, day, email, lambda email=email: storage.release_brief(email, day))
    try:
        accounts_mail = script.brief_emails(local, settings.sender, site, articles, quotes) if users else []
    except Exception as error:  # les comptes n'empêchent pas les abonnés d'être servis, et inversement
        print(f"brief : les e-mails des comptes n'ont pas pu être préparés ({type(error).__name__})")
        accounts_mail = []
    for user, message in accounts_mail:
        if storage.claim_setting(user, "brief_sent", day):
            sent += _deliver(message, settings, day, user,
                             lambda user=user: storage.set_setting(user, "brief_sent", ""))
    print(f"brief : {sent} e-mails envoyés")
    return sent


def _loop() -> None:
    """Le fil d'arrière-plan : toutes les 10 minutes, nettoie les inscriptions jamais confirmées et envoie le brief."""
    time.sleep(FIRST_DELAY)
    while True:
        try:
            tick()
        except Exception as error:  # le fil ne s'arrête jamais
            print(f"brief : passage échoué ({type(error).__name__})")
        time.sleep(EVERY)


def tick(now: datetime | None = None) -> int:
    """Un passage du fil. Si l'heure d'envoi est venue et que le serveur n'a encore aucune dépêche (personne n'a ouvert
    le site depuis son démarrage), il les collecte lui-même, comme le fait le fil des dépêches."""
    local = _paris(now)
    storage.purge_subscribers(datetime.now(timezone.utc) - timedelta(days=storage.UNCONFIRMED_DAYS))
    if local.weekday() < 5 and local.hour >= SEND_HOUR and not _memory()[0]:
        ui.refresh_articles(ui.api_keys())
    return send_daily_brief(local)


@st.cache_resource(show_spinner=False)
def start() -> threading.Thread | None:
    """Lance, une seule fois par serveur, le fil qui envoie le brief du matin (rien pendant les tests)."""
    if not ENABLED:
        return None
    thread = threading.Thread(target=_loop, name="fv-newsletter", daemon=True)
    thread.start()
    return thread


# --- Le formulaire d'inscription -----------------------------------------------------------------------------


def confirm_allowed(email: str, now: float | None = None) -> bool:
    """Vrai si on peut envoyer un e-mail de confirmation à cette adresse : pas plus d'un toutes les 10 minutes par
    adresse, ni plus de 100 par heure pour tout le site (en mémoire du serveur). Réserve la place si oui."""
    now = time.time() if now is None else now
    with _lock:
        _confirm_log[:] = [t for t in _confirm_log if now - t < 3600]
        if len(_confirmed_at) > 1000:  # la mémoire reste bornée
            for known in [a for a, t in _confirmed_at.items() if now - t >= CONFIRM_EVERY]:
                del _confirmed_at[known]
        if now - _confirmed_at.get(email, -CONFIRM_EVERY) < CONFIRM_EVERY or len(_confirm_log) >= CONFIRM_PER_HOUR:
            return False
        _confirmed_at[email] = now
        _confirm_log.append(now)
        return True


def _verified_email(user: str | None) -> str | None:
    """L'adresse d'un compte connecté dont l'e-mail est déjà vérifié (code reçu, ou identifiant Google ou Auth0 qui est
    l'adresse vérifiée), sinon None : un compte dont l'adresse n'est pas vérifiée passe par le double opt-in."""
    if not user:
        return None
    email = ((storage.get_user(user) or {}).get("email") or "").strip().lower()
    return email if email and (user.startswith("mail:") or user.lower() == email) else None


def _activate(user: str) -> None:
    storage.set_setting(user, "email_brief", True)
    st.toast("C'est activé : tu recevras le brief chaque matin de Bourse.")


def _ask_confirmation(email: str, settings: notify.SmtpSettings) -> bool:
    """Inscrit l'adresse (pas encore confirmée) et lui envoie le lien de confirmation. Renvoie False, avec un message,
    si l'envoi échoue. Un envoi trop rapproché est ignoré en silence : la réponse à l'écran reste la même."""
    token = storage.add_subscriber(email)
    if not confirm_allowed(email):
        return True
    subject, text, html_body = notify.confirm_email(f"{site_url()}/brief?abonnement={token}")
    try:
        notify.send(notify.make_message(settings.sender, email, subject, text, html_body), settings)
    except Exception:  # serveur d'envoi injoignable : pas de détail à l'écran (il peut contenir des secrets)
        with _lock:
            _confirmed_at.pop(email, None)
        st.error("Impossible d'envoyer l'e-mail pour le moment. Réessaie dans quelques minutes.")
        return False
    return True


def newsletter_form(key: str) -> None:
    """« Recevoir le brief chaque matin » : une adresse e-mail et un bouton (double opt-in : un lien de confirmation
    part par e-mail). Pour un compte connecté, le bouton active simplement le réglage « email_brief » : son adresse est
    déjà vérifiée. Sans service d'envoi d'e-mails (SMTP), le formulaire n'est pas affiché."""
    settings = ui.smtp_settings()
    if settings is None:
        return
    user = ui.current_user()
    mine = _verified_email(user)
    with st.container(key=f"fvnews_{key}"):
        st.html(CSS)
        theme.section("Recevoir le brief chaque matin")
        if mine:
            if storage.get_setting(user, "email_brief", False):
                st.caption(f"Tu reçois déjà le brief chaque matin de Bourse, à {mine}. "
                           "Tu peux l'arrêter dans les Réglages.")
            else:
                st.button("Recevoir le brief chaque matin", key=f"{key}_news_on", type="primary", width="stretch",
                          on_click=_activate, args=(user,))
                st.caption(f"{PROMISE} Envoyé à {mine}.")
            return
        with st.form(f"{key}_news_form", border=False, clear_on_submit=True):
            address = st.text_input("Ton e-mail", max_chars=254, autocomplete="email", key=f"{key}_news_email")
            submitted = st.form_submit_button("Recevoir le brief chaque matin", type="primary", width="stretch")
            if submitted and ui._attempt_allowed():
                try:
                    email = accounts.normalize_email(address)
                except accounts.AccountError:
                    st.error("Cette adresse e-mail ne semble pas valide.")
                else:
                    if _ask_confirmation(email, settings):
                        st.success("Vérifie ta boîte mail pour confirmer.")
        st.caption(f"{PROMISE} Ton adresse ne sert qu'à cela ([confidentialité](./confidentialite)).")


# --- Les liens des e-mails ---------------------------------------------------------------------------------------


def _param(name: str) -> str | None:
    """Le paramètre d'adresse `name`, lu puis retiré de l'adresse (un rechargement de la page ne le rejoue pas)."""
    value = st.query_params.get(name)
    if value is None:
        return None
    st.query_params.pop(name, None)
    return str(value)[:80]


def handle_links() -> None:
    """À appeler au début de la page « Le brief » : `?abonnement=<jeton>` confirme l'inscription,
    `?desabonnement=<jeton>` l'efface."""
    if (token := _param("abonnement")) is not None:
        if storage.confirm_subscriber(token):
            st.success("C'est confirmé : tu recevras le brief chaque matin de Bourse.",
                       icon=":material/mark_email_read:")
        else:
            st.error("Ce lien est invalide ou expiré : inscris-toi de nouveau ci-dessous.")
    if (token := _param("desabonnement")) is not None:
        if storage.remove_subscriber(token):
            st.success("Tu es désabonné : tu ne recevras plus le brief par e-mail.", icon=":material/unsubscribe:")
        else:
            st.error("Ce lien est invalide ou a déjà servi : tu es peut-être déjà désabonné.")
