# Étape 74 — L'auteur du site est administrateur, sans réglage

La page *Outils → Configuration* (visites, services actifs) demandait d'ajouter `ADMIN_EMAILS` chez l'hébergeur. L'auteur est maintenant
reconnu dès qu'il se connecte avec son compte.

- `ui.OWNER` contient l'**empreinte SHA-256** de son e-mail, pas l'adresse : le code ne la montre à personne.
- Seulement avec une **base en ligne** (`DATABASE_URL`). Elle garde les comptes, et une adresse ne peut servir qu'une fois. Avec un
  fichier SQLite, effacé à une mise à jour, quelqu'un d'autre pourrait se réinscrire avec cette adresse.
- `ADMIN_EMAILS` marche toujours, pour ajouter d'autres administrateurs.

À ne pas faire : supprimer le compte de l'auteur sans changer `OWNER`. L'adresse redeviendrait libre, et sans service d'envoi d'e-mails
l'inscription ne vérifie pas à qui elle appartient.
