# Étape 44 — Les bourses africaines, un accueil cliquable, le téléphone d'abord

## Les bourses africaines (`core/africa.py`)

FinVeille se distingue par les marchés africains. Toutes les sources sont gratuites et sans clé :

| Bourse | Pays | Source | Ce qu'on a |
| --- | --- | --- | --- |
| Johannesburg (JSE) | Afrique du Sud | Yahoo Finance (différé) | JSE All Share, JSE Top 40, 13 grandes valeurs (cotées en cents, converties en rands) |
| Le Caire (EGX) | Égypte | Yahoo Finance | EGX 30 (redemandé seul si le téléchargement groupé le perd), 6 valeurs |
| Lagos (NGX) | Nigeria | service JSON public de la bourse (`doclib.ngxgroup.com`) | 11 grandes valeurs, dernière séance |
| BRVM (Abidjan) | Côte d'Ivoire, Sénégal, Burkina Faso, Bénin, Mali, Niger, Togo | page des cours de `brvm.org` | BRVM Composite, BRVM 30, BRVM Prestige, ~48 valeurs dont Sonatel |
| Nairobi (NSE) | Kenya | page des statistiques de `nse.co.ke` | NSE All Share, NSE 20, NSE 25 |

Chaque source est interrogée en parallèle ; une source en panne est simplement omise (`fetch_africa`). Les cours sont
gardés 15 minutes (`ui.load_africa`). Pour Lagos, la BRVM et Nairobi, on ne connaît que la dernière séance : pas de
courbe ni de variation sur un mois (plutôt qu'un faux chiffre), et pas encore de fiche détaillée (le lien mène à la vue
Afrique). La variation BRVM est la variation publiée (la colonne « cours veille » de la page ne lui correspond pas
toujours).

Pas encore couverts : Casablanca (le site de la bourse refuse la connexion sécurisée depuis l'environnement de
développement) et la République démocratique du Congo, qui n'a pas de bourse.

Où les voir : la vue **Afrique** de Marchés (`markets?view=afrique`), et la zone **Afrique** des entreprises du jour
sur l'accueil (`?place=afrique`).

## L'accueil cliquable

Plus de lecture automatique : la maquette montre l'entreprise qu'on choisit (pastille ou immeuble). Elle ne se
redessine que quand on choisit : ni voitures qui roulent, ni caméra qui se balance, ni suivi de la souris
(0 image dessinée au repos, mesuré).

## Le téléphone d'abord

- La zone et le classement des entreprises du jour : un seul bouton (« Monde : le mix du jour »).
- Les régions, rubriques et sources du fil : dans le panneau **Filtres**, qui affiche le nombre de filtres actifs.
- Les sélecteurs à plusieurs choix tiennent sur une ligne qu'on fait glisser ; les tuiles de cours vont par deux.

## Un piège corrigé

Streamlit (DOMPurify) retire toute balise style dont le texte contient « < » suivi d'une lettre : un commentaire CSS
qui citait la balise html faisait perdre tous les styles du site. Un test le garde (`tests/test_privacy.py`).
