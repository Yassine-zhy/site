"""Envoi d'e-mails : le brief du matin et les alertes de cours déclenchées.

Le protocole d'envoi du courrier électronique s'appelle SMTP. Il faut un compte chez un service d'envoi :
Gmail (avec un « mot de passe d'application »), Brevo (300 e-mails par jour gratuits)… Les réglages sont lus
dans les variables d'environnement, jamais écrits dans le code :

    SMTP_HOST=smtp.gmail.com  SMTP_PORT=587  SMTP_USER=…  SMTP_PASSWORD=…  SMTP_FROM="FinVeille <…>"

Certains hébergeurs coupent le SMTP (Railway le réserve à son forfait Pro). Brevo accepte aussi les e-mails par une simple
requête HTTPS (étape 75) : une seule clé suffit, et elle passe avant les réglages SMTP.

    BREVO_API_KEY=xkeysib-…        MAIL_FROM="FinVeille <…>" (facultatif : l'adresse de contact du site)
"""

from __future__ import annotations

import html
import os
import smtplib
from dataclasses import dataclass, field
from email.message import EmailMessage
from email.utils import parseaddr

import requests

from core.alerts import describe
from core.legal import CONTACT

BREVO_URL = "https://api.brevo.com/v3/smtp/email"


@dataclass(frozen=True)
class SmtpSettings:
    host: str
    port: int
    user: str
    password: str
    sender: str  # « FinVeille <moi@gmail.com> »

    @classmethod
    def from_env(cls, env=None) -> SmtpSettings | None:
        """Les réglages SMTP, ou None s'ils ne sont pas renseignés."""
        env = os.environ if env is None else env
        if not env.get("SMTP_HOST") or not env.get("SMTP_USER"):
            return None
        return cls(
            host=env["SMTP_HOST"],
            port=int(env.get("SMTP_PORT") or 587),
            user=env["SMTP_USER"],
            password=env.get("SMTP_PASSWORD", ""),
            sender=env.get("SMTP_FROM") or env["SMTP_USER"],
        )


@dataclass(frozen=True)
class BrevoSettings:
    """L'envoi par l'API HTTPS de Brevo. Pas de repr de la clé : elle ne doit jamais finir dans un journal."""
    key: str = field(repr=False)
    sender: str  # « FinVeille <adresse> », une adresse confirmée dans Brevo

    @property
    def user(self) -> str:
        return parseaddr(self.sender)[1]


def mail_settings(env=None) -> BrevoSettings | SmtpSettings | None:
    """Le service d'envoi configuré : Brevo (BREVO_API_KEY) d'abord, SMTP sinon, ou None."""
    env = os.environ if env is None else env
    if key := (env.get("BREVO_API_KEY") or "").strip():
        return BrevoSettings(key, env.get("MAIL_FROM") or f"FinVeille <{env.get('CONTACT_EMAIL') or CONTACT}>")
    return SmtpSettings.from_env(env)


def make_message(sender: str, to: str, subject: str, text: str, html_body: str,
                 unsubscribe: str = "") -> EmailMessage:
    """Un e-mail en deux versions : texte brut (lu par toutes les messageries) et HTML (mis en forme).
    `unsubscribe` : l'adresse de la page où l'on ne reçoit plus ces e-mails ; elle va dans l'en-tête List-Unsubscribe,
    qui fait apparaître un bouton « Se désabonner » dans Gmail ou Apple Mail (brief et alertes, pas les codes)."""
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = sender, to, subject
    if unsubscribe:
        message["List-Unsubscribe"] = f"<{unsubscribe}>"
    message.set_content(text)
    message.add_alternative(html_body, subtype="html")
    return message


def _send_brevo(message: EmailMessage, settings: BrevoSettings) -> None:
    """Remet l'e-mail à Brevo par HTTPS. Un refus lève la même famille d'erreurs que SMTP : le reste du code n'y voit pas de
    différence, et le texte de l'erreur ne contient ni la clé ni l'adresse du destinataire."""
    name, address = parseaddr(str(message["From"]))
    body = {
        "sender": {"name": name or "FinVeille", "email": address},
        "to": [{"email": parseaddr(str(message["To"]))[1]}],
        "subject": str(message["Subject"]),
        "textContent": message.get_body(("plain",)).get_content(),
        "htmlContent": message.get_body(("html",)).get_content(),
    }
    if message["List-Unsubscribe"]:
        body["headers"] = {"List-Unsubscribe": str(message["List-Unsubscribe"])}
    answer = requests.post(BREVO_URL, json=body, headers={"api-key": settings.key, "accept": "application/json"}, timeout=20)
    if answer.status_code in (401, 403):  # clé refusée, ou serveur inconnu de Brevo (« Authorized IPs »)
        raise smtplib.SMTPAuthenticationError(535, "Brevo refuse la clé ou l'adresse du serveur")
    if not answer.ok:
        raise smtplib.SMTPDataError(450, f"Brevo a répondu {answer.status_code}")


def send(message: EmailMessage, settings: SmtpSettings | BrevoSettings) -> None:
    """Envoie un e-mail : par l'API de Brevo, ou en SMTP. Port 465 : connexion chiffrée d'emblée ; sinon (587) :
    chiffrement demandé avec STARTTLS."""
    if isinstance(settings, BrevoSettings):
        _send_brevo(message, settings)
        return
    if settings.port == 465:
        with smtplib.SMTP_SSL(settings.host, settings.port, timeout=30) as server:
            server.login(settings.user, settings.password)
            server.send_message(message)
        return
    with smtplib.SMTP(settings.host, settings.port, timeout=30) as server:
        server.starttls()  # la suite (mot de passe compris) circule chiffrée
        server.login(settings.user, settings.password)
        server.send_message(message)


def _price(value: float) -> str:
    decimals = 4 if value < 10 else 2
    return f"{value:,.{decimals}f}".replace(",", " ").replace(".", ",")


def _change(value: float) -> str:
    """« +1,20 % », « −0,24 % » (vrai signe moins)."""
    return f"{value:+.2f}".replace("-", "\u2212").replace(".", ",") + "\u202f%"


def alerts_email(fired: list[tuple[dict, object]], site_url: str = "") -> tuple[str, str, str]:
    """(objet, texte, HTML) de l'e-mail qui annonce des alertes déclenchées. `fired` : [(alerte, cotation)]."""
    plural = "s" if len(fired) > 1 else ""
    subject = f"FinVeille · {len(fired)} alerte{plural} déclenchée{plural}"
    lines = [f"{describe(alert)} : cours {_price(quote.last)} ({_change(quote.change)} sur la séance)"
             for alert, quote in fired]
    text = "Alertes déclenchées :\n\n" + "\n".join(f"- {line}" for line in lines)
    text += f"\n\nGérer mes alertes : {site_url}/alerts" if site_url else ""
    text += ("\n\nPour ne plus recevoir ces e-mails : " +
             (f"{site_url}/settings (Réglages, rubrique Notifications par e-mail)." if site_url
              else "Réglages, rubrique Notifications par e-mail."))
    items = "".join(f'<li style="margin:0 0 8px">{html.escape(line)}</li>' for line in lines)
    link = (f'<p><a href="{html.escape(site_url)}/alerts" style="color:#1f4ed8">Gérer mes alertes</a></p>'
            if site_url else "")
    settings = (f'<a href="{html.escape(site_url)}/settings" style="color:#1f4ed8">Réglages, rubrique Notifications par '
                'e-mail</a>' if site_url else "Réglages, rubrique Notifications par e-mail")
    html_body = (
        '<div style="max-width:600px;margin:0 auto;padding:24px 20px;font-family:Arial,Helvetica,sans-serif;'
        'color:#0f1724"><p style="font-size:12px;letter-spacing:1px;text-transform:uppercase;color:#a66300;margin:0">'
        f'FinVeille · alerte{plural}</p><h1 style="font-size:22px;margin:6px 0 14px">{html.escape(subject[12:])}</h1>'
        f'<ul style="padding-left:18px;font-size:15px;line-height:1.5">{items}</ul>{link}'
        '<p style="color:#5b6677;font-size:13px;margin-top:24px">Cours différés (Yahoo Finance). Chaque alerte est '
        f"envoyée au plus une fois par jour. Pour ne plus recevoir ces e-mails : {settings}.</p></div>"
    )
    return subject, text, html_body


def code_email(code: str, purpose: str) -> tuple[str, str, str]:
    """(objet, texte, HTML) de l'e-mail qui contient un code à 6 chiffres."""
    action = "confirmer ton adresse" if purpose == "verify" else "choisir un nouveau mot de passe"
    subject = f"FinVeille · ton code : {code}"
    text = (f"Ton code pour {action} : {code}\n\nIl est valable 15 minutes. Si tu n'as rien demandé, ignore cet "
            "e-mail : personne ne peut se connecter sans ce code.")
    html_body = (
        '<div style="max-width:480px;margin:0 auto;padding:24px 20px;font-family:Arial,Helvetica,sans-serif;'
        'color:#0f1724"><p style="font-size:12px;letter-spacing:1px;text-transform:uppercase;color:#1f4ed8;margin:0">'
        f'FinVeille</p><p style="font-size:16px">Ton code pour {action} :</p>'
        f'<p style="font-size:34px;font-weight:bold;letter-spacing:8px;margin:8px 0 16px">{html.escape(code)}</p>'
        '<p style="color:#5b6677;font-size:13px">Il est valable 15 minutes. Si tu n\'as rien demandé, ignore cet '
        "e-mail : personne ne peut se connecter sans ce code.</p></div>"
    )
    return subject, text, html_body


def confirm_email(link: str) -> tuple[str, str, str]:
    """(objet, texte, HTML) de l'e-mail qui demande de confirmer l'inscription au brief (double opt-in). `link` :
    l'adresse de confirmation, propre à la personne ; sans clic dessus, rien ne lui est envoyé."""
    subject = "FinVeille · confirme ton inscription au brief"
    text = ("Pour recevoir le brief FinVeille chaque matin de Bourse, confirme ton adresse en ouvrant ce lien :"
            f"\n\n{link}\n\nSi tu n'as rien demandé, ignore cet e-mail : tu ne recevras rien.")
    safe = html.escape(link)
    html_body = (
        '<div style="max-width:480px;margin:0 auto;padding:24px 20px;font-family:Arial,Helvetica,sans-serif;'
        'color:#0f1724"><p style="font-size:12px;letter-spacing:1px;text-transform:uppercase;color:#1f4ed8;margin:0">'
        'FinVeille</p><p style="font-size:16px">Pour recevoir le brief chaque matin de Bourse, confirme ton '
        'adresse :</p>'
        f'<p style="margin:18px 0"><a href="{safe}" style="display:inline-block;background:#1f4ed8;color:#ffffff;'
        'font-weight:bold;text-decoration:none;padding:10px 18px;border-radius:8px">Confirmer mon inscription</a></p>'
        '<p style="color:#5b6677;font-size:13px">Le bouton ne marche pas ? Copie ce lien dans ton navigateur : '
        f'{safe}</p>'
        '<p style="color:#5b6677;font-size:13px">Si tu n\'as rien demandé, ignore cet e-mail : tu ne recevras '
        "rien.</p></div>"
    )
    return subject, text, html_body


def not_yet_sent(fired: list[tuple[dict, object]], sent: dict[str, str], today: str) -> list[tuple[dict, object]]:
    """Les alertes déclenchées qui n'ont pas encore été envoyées aujourd'hui (une alerte = un e-mail par jour)."""
    return [(alert, quote) for alert, quote in fired if sent.get(str(alert["id"])) != today]
