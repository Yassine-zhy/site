# Étape 51 : être trouvé sur Google, et relié à son auteur

## Le problème

Streamlit envoie une page presque vide : tout le contenu est dessiné ensuite par JavaScript. Un moteur de recherche
ou un aperçu de lien (WhatsApp, LinkedIn) qui ne lance pas l'application ne voyait que « You need to enable
JavaScript ». Rien ne disait non plus qui a fait le site.

## Ce qui change (`deploy/brand_index.py`, lancé à la construction sur Railway)

- **Un texte en français dans la page de départ** (`crawler_text`) : la description, toutes les rubriques avec leurs
  liens, « Qui fait FinVeille ? » (lien vers À propos et adresse de contact) et les pages légales. Il s'efface dès que
  l'application affiche ses premiers éléments : les visiteurs ne le voient pas.
- **La fiche d'identité schema.org** (`structured_data`) : le site FinVeille et son auteur, Yassine Zouhair, liés
  l'un à l'autre. C'est ce que Google lit pour relier le site à une personne.
- **`robots.txt` et `sitemap.xml`** à la racine du site : tout est ouvert aux moteurs sauf les pages personnelles
  (`/setup`, `/account`, `/settings`), et le plan liste les pages publiques (`PAGES`).
- Adresse canonique, `meta author`, `robots`, `og:url`.

## L'auteur désigné comme créateur

La fiche nomme Yassine Zouhair de toutes les façons que lisent les moteurs : auteur, créateur, éditeur et titulaire des
droits du site (`author`, `creator`, `publisher`, `copyrightHolder`), fondateur du projet FinVeille (`Organization`,
`founder`), avec le titre « Créateur de FinVeille ». La description du site, reprise par Google et les aperçus de lien,
se termine par « Créé par Yassine Zouhair. »

## Relier ses profils

Dans Railway, la variable `AUTHOR_LINKS` (adresses https séparées par des virgules : LinkedIn, GitHub…) remplit le
champ `sameAs` de la fiche : Google comprend alors que ces profils et FinVeille sont la même personne.

## Après la mise en ligne

Déclarer le site dans Google Search Console (propriété « finveille.com »), puis y soumettre
`https://finveille.com/sitemap.xml`. Le référencement prend quelques jours à quelques semaines.

## Vérifier

- `curl https://finveille.com/robots.txt` et `/sitemap.xml` répondent.
- Sans JavaScript, la page d'accueil montre le texte ; avec, il disparaît.
- `pytest tests/test_brand_index.py`.
