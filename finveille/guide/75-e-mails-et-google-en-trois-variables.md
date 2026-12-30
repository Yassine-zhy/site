# Étape 75 : les e-mails et Google en trois variables

## Le problème

- Le guide 21 envoie les e-mails en **SMTP**. Or Railway réserve le SMTP à son forfait Pro : sur le forfait Hobby, la
  connexion est coupée, même avec les bons réglages.
- La connexion Google demandait un fichier `secrets.toml` complet dans une seule variable : facile à casser.

## Ce qui change

| Service | Variables à créer chez l'hébergeur |
| --- | --- |
| Envoi d'e-mails | `BREVO_API_KEY` |
| Continuer avec Google | `GOOGLE_CLIENT_ID` et `GOOGLE_CLIENT_SECRET` |

- `core/notify.py` : `mail_settings()` choisit Brevo si la clé existe, SMTP sinon. `send()` remet alors le message à Brevo
  par une requête HTTPS. Un refus lève les mêmes erreurs que SMTP, sans la clé ni l'adresse du destinataire.
- `deploy/google_login.py`, lancé au démarrage par `entrypoint.sh` : écrit la section `[auth]` à partir des deux variables.
  Une section `[auth]` déjà présente n'est jamais modifiée.
- La page *Outils → Configuration* donne les étapes, avec les liens et l'adresse de retour à copier.
- Les textes légaux citent Brevo et Google dès qu'ils sont actifs.
- Sécurité : si Google ou Auth0 ne garantit pas l'adresse d'une personne, cette adresse n'est plus enregistrée. Sinon,
  quelqu'un pourrait déclarer celle de l'administrateur et obtenir ses droits.

## À savoir

- L'expéditeur est l'adresse de contact du site ; `MAIL_FROM` la remplace. Elle doit être confirmée dans Brevo.
- Avec une adresse Gmail, Brevo remplace l'adresse d'envoi affichée par une des siennes, et les messages risquent plus
  d'arriver dans les indésirables. La vraie solution : une adresse `@finveille.com`, avec le domaine authentifié dans Brevo.
- Brevo peut bloquer un serveur inconnu après 30 jours. Railway change d'adresse IP : il faut désactiver ce blocage dans la
  page Sécurité de Brevo.
- Facebook passe toujours par Auth0 et le fichier de secrets complet (guide 14).

## Vérifier

`python -m pytest tests/test_notify.py tests/test_deploy.py tests/test_legal.py`, puis en ligne le bouton
« M'envoyer un e-mail de test » de la page Configuration.
