"""Le brief du matin par e-mail : abonnés sans compte (double opt-in), envoi par le serveur, liens des e-mails."""

import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pandas as pd
import pytest

import newsletter
import ui
from conftest import make_article
from core import capacity, notify
from core.market import Quote
from core.models import Article
from test_app import app  # noqa: F401  (la fixture qui lance l'application complète, avec des données factices)

PARIS = ZoneInfo("Europe/Paris")
SETTINGS = notify.SmtpSettings("smtp.example.com", 587, "moi@example.com", "secret", "FinVeille <moi@example.com>")
WEDNESDAY = datetime(2026, 12, 9, 8, 0, tzinfo=PARIS)  # un mercredi, 8 h à Paris
DAY = "2026-12-09"


# --- Le stockage -------------------------------------------------------------------------------------------


def test_ajout_idempotent_et_adresse_normalisee(store):
    token = store.add_subscriber("  Alice@Example.COM ")
    assert store.add_subscriber("alice@example.com") == token  # la même adresse garde son jeton
    assert len(token) >= 24
    assert store.add_subscriber("bob@example.com") != token
    with store.connect() as conn:
        rows = conn.execute("SELECT email, confirmed, last_sent FROM subscribers ORDER BY email").fetchall()
    assert [(r["email"], r["confirmed"], r["last_sent"]) for r in rows] == [
        ("alice@example.com", 0, ""), ("bob@example.com", 0, "")]


def test_confirmation_et_desabonnement(store):
    token = store.add_subscriber("alice@example.com")
    assert store.confirm_subscriber("inconnu") is None and store.confirm_subscriber("") is None
    assert store.confirmed_subscribers() == []  # pas confirmée : jamais servie
    assert store.confirm_subscriber(token) == "alice@example.com"
    assert store.confirm_subscriber(token) == "alice@example.com"  # le lien peut être rouvert
    assert [s["email"] for s in store.confirmed_subscribers()] == ["alice@example.com"]
    assert store.remove_subscriber("inconnu") is False
    assert store.remove_subscriber(token) is True and store.remove_subscriber(token) is False
    assert store.confirmed_subscribers() == []


def test_le_brief_se_reserve_une_seule_fois_par_jour(store):
    token = store.add_subscriber("alice@example.com")
    assert store.claim_brief("alice@example.com", DAY) is False  # jamais pour une adresse non confirmée
    store.confirm_subscriber(token)
    assert store.claim_brief("alice@example.com", DAY) is True
    assert store.claim_brief("alice@example.com", DAY) is False  # déjà servie ce jour-là
    assert store.confirmed_subscribers()[0]["last_sent"] == DAY
    assert store.claim_brief("alice@example.com", "2026-12-10") is True  # le lendemain, elle l'est de nouveau
    store.release_brief("alice@example.com", "2026-12-10")
    assert store.claim_brief("alice@example.com", "2026-12-10") is True  # l'envoi avait échoué : place rendue


def test_un_compte_ne_reserve_son_brief_qu_une_fois(store):
    assert store.claim_setting("alice", "brief_sent", DAY) is True  # le réglage n'existait pas
    assert store.claim_setting("alice", "brief_sent", DAY) is False
    assert store.get_setting("alice", "brief_sent") == DAY
    assert store.claim_setting("alice", "brief_sent", "2026-12-10") is True
    assert store.claim_setting("bob", "brief_sent", DAY) is True  # chacun le sien
    assert store.get_setting("alice", "brief_sent") == "2026-12-10"


def test_les_inscriptions_jamais_confirmees_sont_effacees(store):
    store.add_subscriber("alice@example.com")
    confirmed = store.add_subscriber("bob@example.com")
    store.confirm_subscriber(confirmed)
    assert store.purge_subscribers(datetime.now(timezone.utc) - timedelta(days=1)) == 0  # trop récente
    assert store.purge_subscribers(datetime.now(timezone.utc) + timedelta(days=1)) == 1
    assert [s["email"] for s in store.confirmed_subscribers()] == ["bob@example.com"]


def test_l_abonnement_suit_l_export_et_la_suppression_du_compte(store):
    store.touch_user("alice", "Alice@Example.com", "Alice")
    token = store.add_subscriber("alice@example.com")
    store.confirm_subscriber(token)
    store.add_subscriber("bob@example.com")
    export = store.export_user_data("alice")
    assert export["subscriber"]["email"] == "alice@example.com" and export["subscriber"]["confirmed"] == 1
    assert "token" not in export["subscriber"]
    store.delete_user_data("alice")
    assert store.confirmed_subscribers() == []
    assert store.confirm_subscriber(token) is None
    assert store.add_subscriber("bob@example.com")  # l'abonné d'un autre n'a pas bougé
    assert store.export_user_data("bob")["subscriber"] is None  # Bob n'a pas de compte : rien dans cet export


# --- L'e-mail de confirmation ----------------------------------------------------------------------------------


def test_e_mail_de_confirmation_avec_le_lien_echappe():
    link = 'https://finveille.example/brief?abonnement=abc&x="><script>'
    subject, text, html = notify.confirm_email(link)
    assert "confirme" in subject
    assert link in text  # en texte brut, le lien tel quel
    assert 'href="https://finveille.example/brief?abonnement=abc&amp;x=&quot;&gt;&lt;script&gt;"' in html
    assert "<script>" not in html


def test_un_seul_e_mail_de_confirmation_par_adresse_toutes_les_10_minutes(monkeypatch):
    monkeypatch.setattr(newsletter, "_confirmed_at", {})
    monkeypatch.setattr(newsletter, "_confirm_log", [])
    assert newsletter.confirm_allowed("a@example.com", now=1000.0) is True
    assert newsletter.confirm_allowed("a@example.com", now=1100.0) is False
    assert newsletter.confirm_allowed("b@example.com", now=1100.0) is True  # une autre adresse n'est pas gênée
    assert newsletter.confirm_allowed("a@example.com", now=1000.0 + newsletter.CONFIRM_EVERY) is True


def test_le_site_limite_les_e_mails_de_confirmation_par_heure(monkeypatch):
    monkeypatch.setattr(newsletter, "_confirmed_at", {})
    monkeypatch.setattr(newsletter, "_confirm_log", [])
    monkeypatch.setattr(newsletter, "CONFIRM_PER_HOUR", 2)
    assert newsletter.confirm_allowed("a@example.com", now=0.0) and newsletter.confirm_allowed("b@example.com", now=1.0)
    assert newsletter.confirm_allowed("c@example.com", now=2.0) is False  # trop de demandes pour tout le site
    assert newsletter.confirm_allowed("c@example.com", now=3700.0) is True  # une heure plus tard


# --- L'envoi du jour -------------------------------------------------------------------------------------------


def article(title, hours_ago=2, category="macro"):
    return Article(title, f"https://example.com/{abs(hash(title))}", "CNBC", WEDNESDAY.astimezone(timezone.utc)
                   - timedelta(hours=hours_ago), "Résumé.", category)


def sp500(change=1.0):
    history = pd.Series([100.0, 100.0 + change], index=pd.date_range("2026-12-08", periods=2, freq="D"))
    return Quote("^GSPC", "S&P 500", "Amériques", "%", 100.0 + change, 100.0, history)


@pytest.fixture
def server(db, monkeypatch):
    """Un serveur qui a déjà des dépêches et des cours en mémoire, un SMTP configuré et un faux envoi."""
    monkeypatch.setattr(ui, "smtp_settings", lambda: SETTINGS)
    monkeypatch.setattr(ui, "LAST_GOOD", capacity.Memory())
    ui.LAST_GOOD.put("quotes|()", [sp500()])
    collected = (time.monotonic(), ([article("La Fed reste prudente")], [], WEDNESDAY))
    ui.ARTICLES.put(ui._articles_key(ui.api_keys()), collected)
    monkeypatch.setattr(newsletter, "_failed", {})
    monkeypatch.setattr(newsletter, "_failed_day", [""])
    sent = []
    monkeypatch.setattr(notify, "send", lambda message, settings: sent.append(message))
    return sent


def subscribe(db, email, confirmed=True):
    token = db.add_subscriber(email)
    if confirmed:
        db.confirm_subscriber(token)
    return token


def test_pas_d_envoi_le_week_end(server, db):
    subscribe(db, "alice@example.com")
    saturday, sunday = WEDNESDAY + timedelta(days=3), WEDNESDAY + timedelta(days=4)
    assert newsletter.send_daily_brief(saturday) == 0 and newsletter.send_daily_brief(sunday) == 0
    assert server == []


def test_pas_d_envoi_avant_7_heures(server, db):
    subscribe(db, "alice@example.com")
    assert newsletter.send_daily_brief(WEDNESDAY.replace(hour=6, minute=59)) == 0
    assert server == []
    assert newsletter.send_daily_brief(WEDNESDAY.replace(hour=7, minute=0)) == 1  # 7 h 00 pile : c'est l'heure


def test_l_heure_est_celle_de_paris(server, db):
    subscribe(db, "alice@example.com")
    assert newsletter.send_daily_brief(datetime(2026, 12, 9, 5, 30, tzinfo=timezone.utc)) == 0  # 6 h 30 à Paris
    assert newsletter.send_daily_brief(datetime(2026, 12, 9, 6, 30, tzinfo=timezone.utc)) == 1  # 7 h 30 à Paris


def test_un_abonne_confirme_n_est_servi_qu_une_fois(server, db):
    token = subscribe(db, "alice@example.com")
    assert newsletter.send_daily_brief(WEDNESDAY) == 1
    assert newsletter.send_daily_brief(WEDNESDAY + timedelta(minutes=10)) == 0  # le fil repasse 10 minutes plus tard
    assert len(server) == 1
    message = server[0]
    assert message["To"] == "alice@example.com" and message["Subject"].startswith("Le brief FinVeille du ")
    link = f"https://finveille.com/brief?desabonnement={token}"  # SITE_URL absent : l'adresse par défaut
    assert message["List-Unsubscribe"] == f"<{link}>"
    assert link in message.get_body(("plain",)).get_content()
    assert f'href="{link}"' in message.get_body(("html",)).get_content()
    assert "La Fed reste prudente" in message.get_body(("plain",)).get_content()
    assert "Mes entreprises" not in message.get_body(("plain",)).get_content()  # le contenu commun seulement


def test_un_abonne_non_confirme_est_ignore(server, db):
    subscribe(db, "alice@example.com", confirmed=False)
    assert newsletter.send_daily_brief(WEDNESDAY) == 0 and server == []


def test_un_desabonne_n_est_plus_servi(server, db):
    token = subscribe(db, "alice@example.com")
    db.remove_subscriber(token)
    assert newsletter.send_daily_brief(WEDNESDAY) == 0 and server == []


def test_l_adresse_vient_de_la_variable_site_url(server, db, monkeypatch):
    monkeypatch.setenv("SITE_URL", "https://mon-site.example/")
    token = subscribe(db, "alice@example.com")
    newsletter.send_daily_brief(WEDNESDAY)
    assert server[0]["List-Unsubscribe"] == f"<https://mon-site.example/brief?desabonnement={token}>"


def test_une_erreur_d_envoi_n_arrete_pas_les_autres(server, db, monkeypatch, capsys):
    for email in ["a@example.com", "b@example.com", "c@example.com"]:
        subscribe(db, email)

    def flaky(message, settings):
        if message["To"] == "b@example.com":
            raise OSError("serveur injoignable")
        server.append(message)

    monkeypatch.setattr(notify, "send", flaky)
    assert newsletter.send_daily_brief(WEDNESDAY) == 2
    assert [m["To"] for m in server] == ["a@example.com", "c@example.com"]
    out = capsys.readouterr().out
    assert "brief : 2 e-mails envoyés" in out and "b@example.com" not in out  # jamais d'adresse dans le journal
    monkeypatch.setattr(notify, "send", lambda message, settings: server.append(message))
    assert newsletter.send_daily_brief(WEDNESDAY + timedelta(minutes=10)) == 1  # une panne passagère : on réessaie
    assert server[-1]["To"] == "b@example.com"


def test_un_echec_est_retente_trois_fois_au_plus_par_jour(monkeypatch):
    monkeypatch.setattr(newsletter, "_failed", {})
    monkeypatch.setattr(newsletter, "_failed_day", [""])
    assert [newsletter._may_retry(DAY, "a@example.com", OSError()) for _ in range(3)] == [True, True, False]
    assert newsletter._may_retry("2026-12-10", "a@example.com", OSError()) is True  # le lendemain, le compte repart


def test_une_adresse_refusee_n_est_pas_retentee(server, db, monkeypatch):
    import smtplib

    subscribe(db, "a@example.com")

    def refused(message, settings):
        raise smtplib.SMTPRecipientsRefused({"a@example.com": (550, b"inconnu")})

    monkeypatch.setattr(notify, "send", refused)
    assert newsletter.send_daily_brief(WEDNESDAY) == 0
    monkeypatch.setattr(notify, "send", lambda message, settings: server.append(message))
    assert newsletter.send_daily_brief(WEDNESDAY + timedelta(minutes=10)) == 0 and server == []  # elle garde sa place


def test_sans_smtp_rien_ne_part(server, db, monkeypatch):
    subscribe(db, "alice@example.com")
    monkeypatch.setattr(ui, "smtp_settings", lambda: None)
    assert newsletter.send_daily_brief(WEDNESDAY) == 0 and server == []
    assert db.confirmed_subscribers()[0]["last_sent"] == ""  # et personne n'est noté comme servi


def test_sans_depeche_en_memoire_on_attend(server, db, monkeypatch):
    subscribe(db, "alice@example.com")
    monkeypatch.setattr(ui, "ARTICLES", capacity.Memory())
    assert newsletter.send_daily_brief(WEDNESDAY) == 0
    assert newsletter.send_daily_brief(WEDNESDAY.replace(hour=10)) == 0  # même après 9 h : pas de titres, pas de brief
    assert server == []
    assert db.confirmed_subscribers()[0]["last_sent"] == ""


def test_sans_les_cours_on_attend_9_heures(server, db, monkeypatch):
    subscribe(db, "alice@example.com")
    monkeypatch.setattr(ui, "LAST_GOOD", capacity.Memory())
    assert newsletter.send_daily_brief(WEDNESDAY) == 0  # 8 h : les cours arrivent peut-être
    assert newsletter.send_daily_brief(WEDNESDAY.replace(hour=9)) == 1  # 9 h : on envoie avec ce qu'on a
    assert "Les marchés" in server[0].get_body(("plain",)).get_content()


def test_les_comptes_avec_le_reglage_sont_servis_une_fois(server, db, monkeypatch):
    db.touch_user("alice@example.com", "alice@example.com", "Alice")
    db.set_setting("alice@example.com", "email_brief", True)
    db.add_follow("alice@example.com", "company", "MC.PA", "LVMH")
    db.touch_user("bob@example.com", "bob@example.com", "Bob")  # Bob n'a rien demandé
    monkeypatch.setattr(newsletter.script, "quotes_for", lambda symbols: {
        s: Quote(s, s, "", "%", 110.0, 100.0, pd.Series([100.0, 110.0],
                 index=pd.date_range("2026-12-08", periods=2, freq="D"))) for s in symbols})
    monkeypatch.setattr(newsletter.script.market, "company_calendar", lambda symbol: {})
    assert newsletter.send_daily_brief(WEDNESDAY) == 1
    assert newsletter.send_daily_brief(WEDNESDAY + timedelta(minutes=10)) == 0
    message = server[0]
    assert message["To"] == "alice@example.com" and "LVMH" in message.get_body(("plain",)).get_content()
    assert message["List-Unsubscribe"] == "<https://finveille.com/settings>"  # les réglages, pas un jeton
    assert db.get_setting("alice@example.com", "brief_sent") == DAY


def test_un_abonne_qui_a_aussi_un_compte_ne_recoit_qu_un_brief(server, db):
    db.touch_user("alice@example.com", "alice@example.com", "Alice")
    db.set_setting("alice@example.com", "email_brief", True)
    subscribe(db, "Alice@example.com")
    assert newsletter.send_daily_brief(WEDNESDAY) == 1
    assert [m["To"] for m in server] == ["alice@example.com"]


def test_un_brief_deja_pris_par_un_autre_serveur_n_est_pas_renvoye(server, db):
    subscribe(db, "alice@example.com")
    db.touch_user("bob@example.com", "bob@example.com", "Bob")
    db.set_setting("bob@example.com", "email_brief", True)
    assert db.claim_brief("alice@example.com", DAY) and db.claim_setting("bob@example.com", "brief_sent", DAY)
    assert newsletter.send_daily_brief(WEDNESDAY) == 0 and server == []  # l'autre serveur s'en est chargé


def test_le_fil_ne_tourne_pas_pendant_les_tests():
    assert newsletter.ENABLED is False and newsletter.start() is None


# --- Dans l'application ------------------------------------------------------------------------------------------


def labels(app):
    return [b.label for b in app.button]


def test_le_formulaire_est_cache_sans_smtp(app):
    app.run()
    app.switch_page("views/brief.py").run()
    assert not app.exception
    assert not any(t.key == "brief_news_email" for t in app.text_input)


def test_inscription_au_brief_par_le_formulaire(app, db, monkeypatch):
    sent = []
    monkeypatch.setattr(ui, "smtp_settings", lambda: SETTINGS)
    monkeypatch.setattr(notify, "send", lambda message, settings: sent.append(message))
    monkeypatch.setattr(newsletter, "_confirmed_at", {})
    monkeypatch.setattr(newsletter, "_confirm_log", [])
    app.run()
    app.switch_page("views/brief.py").run()
    assert not app.exception and "Recevoir le brief chaque matin" in labels(app)
    assert any('id="newsletter"' in h.value for h in app.get("html"))  # l'ancre du lien des pages pour Google
    app.text_input(key="brief_news_email").set_value("pas une adresse")
    next(b for b in app.button if b.label == "Recevoir le brief chaque matin").click().run()
    assert any("ne semble pas valide" in e.value for e in app.error) and sent == []

    app.text_input(key="brief_news_email").set_value("Alice@Example.com")
    next(b for b in app.button if b.label == "Recevoir le brief chaque matin").click().run()
    assert not app.exception
    assert [s.value for s in app.success] == ["Vérifie ta boîte mail pour confirmer."]
    assert [m["To"] for m in sent] == ["alice@example.com"]
    token = db.add_subscriber("alice@example.com")  # le jeton de l'inscription (la même adresse garde le sien)
    assert f"https://finveille.com/brief?abonnement={token}" in sent[0].get_body(("plain",)).get_content()
    assert db.confirmed_subscribers() == []  # pas encore confirmée

    app.text_input(key="brief_news_email").set_value("alice@example.com")  # une deuxième demande, aussitôt
    next(b for b in app.button if b.label == "Recevoir le brief chaque matin").click().run()
    assert len(sent) == 1  # un seul e-mail de confirmation par adresse toutes les 10 minutes


def test_le_formulaire_est_aussi_sur_l_accueil(app, monkeypatch):
    monkeypatch.setattr(ui, "smtp_settings", lambda: SETTINGS)
    app.run()
    assert not app.exception
    assert any(t.key == "feed_news_email" for t in app.text_input)


def test_un_compte_connecte_active_simplement_le_reglage(app, db, monkeypatch):
    monkeypatch.setattr(ui, "smtp_settings", lambda: SETTINGS)
    monkeypatch.setattr(ui, "current_user", lambda: "mail:alice@example.com")
    db.touch_user("mail:alice@example.com", "alice@example.com", "Alice")
    sent = []
    monkeypatch.setattr(notify, "send", lambda message, settings: sent.append(message))
    app.run()
    app.switch_page("views/brief.py").run()
    assert not any(t.key == "brief_news_email" for t in app.text_input)  # pas de saisie d'adresse
    next(b for b in app.button if b.label == "Recevoir le brief chaque matin").click().run()
    assert db.get_setting("mail:alice@example.com", "email_brief") is True
    assert sent == [] and db.confirmed_subscribers() == []  # ni e-mail de confirmation ni abonné : son compte suffit
    assert "Recevoir le brief chaque matin" not in labels(app)  # le bouton laisse place au message « déjà »


def test_un_compte_a_l_adresse_non_verifiee_passe_par_la_confirmation(app, db, monkeypatch):
    monkeypatch.setattr(ui, "smtp_settings", lambda: SETTINGS)
    monkeypatch.setattr(ui, "current_user", lambda: "sub-12345")  # adresse non vérifiée : identifiant « sub »
    db.touch_user("sub-12345", "alice@example.com", "Alice")
    app.run()
    app.switch_page("views/brief.py").run()
    assert any(t.key == "brief_news_email" for t in app.text_input)


def test_le_lien_de_confirmation_active_l_abonnement(app, db):
    token = db.add_subscriber("alice@example.com")
    app.run()
    app.query_params["abonnement"] = token
    app.switch_page("views/brief.py").run()
    assert not app.exception
    assert any(s.value.startswith("C'est confirmé") for s in app.success)
    assert [s["email"] for s in db.confirmed_subscribers()] == ["alice@example.com"]
    assert "abonnement" not in app.query_params  # le paramètre est retiré de l'adresse


def test_un_lien_de_confirmation_invalide(app, db):
    app.run()
    app.query_params["abonnement"] = "jeton-inconnu"
    app.switch_page("views/brief.py").run()
    assert not app.exception
    assert any("invalide ou expiré" in e.value for e in app.error) and not list(app.success)
    assert "abonnement" not in app.query_params


def test_le_lien_de_desabonnement_efface_l_adresse(app, db):
    token = db.add_subscriber("alice@example.com")
    db.confirm_subscriber(token)
    app.run()
    app.query_params["desabonnement"] = token
    app.switch_page("views/brief.py").run()
    assert not app.exception
    assert any(s.value.startswith("Tu es désabonné") for s in app.success)
    assert db.confirmed_subscribers() == [] and "desabonnement" not in app.query_params
    app.query_params["desabonnement"] = token  # le même lien une deuxième fois
    app.switch_page("views/brief.py").run()
    assert any("invalide" in e.value for e in app.error)


# --- Les pages pour Google ---------------------------------------------------------------------------------------


def test_les_pages_statiques_renvoient_vers_le_formulaire():
    from core import pages

    path, html = pages.glossary_page("PER", "Valorisation", "Prix divisé par bénéfice.", [])
    assert 'href="/brief#newsletter"' in html and "Recevoir le résumé chaque matin" in html
    assert html.index("Recevoir le résumé chaque matin") < html.index("<footer")  # avant le pied de page
