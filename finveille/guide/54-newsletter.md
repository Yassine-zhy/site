# Étape 54 : le brief par e-mail, sans compte

## Pourquoi

Une liste d'abonnés fait revenir les lecteurs chaque jour, et elle t'appartient. Jusqu'ici, il fallait un compte
pour recevoir le brief, et l'envoi dépendait d'une tâche GitHub Actions qui ne tournait pas (les tâches programmées
ne s'exécutent que sur la branche principale d'un dépôt).

## Ce qui change

- **S'abonner avec une simple adresse** : un formulaire en bas du brief (`/brief#newsletter`) et de l'accueil.
  Un e-mail de confirmation arrive avec un lien (`/brief?abonnement=…`) : sans clic, rien n'est envoyé, et
  l'inscription est effacée au bout de 7 jours (double opt-in, comme l'exige le RGPD). Un compte connecté coche
  simplement son réglage « Recevoir le brief ».
- **Le serveur envoie lui-même**, du lundi au vendredi dès 7 h à Paris (`newsletter.py`, un fil qui regarde toutes
  les 10 minutes). Chaque envoi est « réservé » en base avant de partir (`claim_brief`) : jamais deux briefs le même
  jour, même pendant un déploiement où deux serveurs tournent.
- **Désabonnement en un clic** : lien en bas de chaque e-mail et bouton « Se désabonner » de Gmail ou Apple Mail.
- Les pages pour Google invitent à s'abonner.

## Réglages sur Railway

`SMTP_HOST` et `SMTP_USER` sont obligatoires (sans eux, le formulaire est masqué) ; `SMTP_PORT` (587 par défaut),
`SMTP_PASSWORD`, `SMTP_FROM`, `SITE_URL` (`https://finveille.com` par défaut). Les abonnés sont gardés dans la base
PostgreSQL (`DATABASE_URL`), table `subscribers`.

## Vérifier

`pytest tests/test_newsletter.py` ; puis s'abonner avec sa propre adresse et cliquer le lien. Le journal Railway
affiche `brief : N e-mails envoyés` le matin.
