# Étape 45 — Optimisation, téléphone d'abord

Chaque changement est mesuré (navigateur de test, iPhone 13, accueil) ou contrôlé par `tools/ux_audit.py`.

## Moins de données à chaque clic

| Mesure | Avant | Après |
| --- | --- | --- |
| Chargement de l'accueil (WebSocket) | 377 Ko | 138 Ko |
| Un clic (rubrique « Crypto ») | 177 Ko | 123 Ko |

- **La feuille de style** (150 Ko) est un fichier, `static/fv-theme.css`, écrit au démarrage depuis `theme.py` et gardé
  par le navigateur : avant, elle repartait à chaque clic. Streamlit retirant les balises link de `st.html`, c'est
  un petit script qui la pose dans l'en-tête de la page, une seule fois ; la page attend son chargement (2,5 s au plus).
  Dans ce fichier, les adresses des polices sont relatives à `app/static/`. Si le dossier n'est pas inscriptible, la
  feuille reste dans la page, comme avant.
- **Les logos des sources** sont écrits dans `static/favicons/` et servis comme fichiers (gardés en cache) au lieu
  d'images intégrées à chaque dépêche, à chaque clic.

## Le téléphone

- L'en-tête d'une page se résume au titre et à sa phrase : la maquette 3D décorative prenait le premier écran (470 à
  670 px sur 812). Une maquette cachée ne crée plus de contexte 3D (`vitrines.js`) : moins de batterie. Celle de
  l'accueil reste, puisqu'on la touche pour choisir une entreprise.
- Des cibles de doigt de 44 px au moins (boutons, choix, lignes des marchés de l'accueil, « Toutes les dépêches »).
- Les champs en 16 px : l'iPhone ne zoome plus à la saisie.
- Les tableaux larges glissent dans leur carte ; un panneau ouvert tient dans l'écran et défile.

## Partout

- Le bouton principal garde un contraste de 5,2:1 en thème sombre (3,2:1 avant).
- Un contour visible autour de l'élément choisi au clavier ; aucun mouvement pour qui a demandé moins d'animations.
- Les entreprises du jour n'affichent que l'étiquette de l'entreprise choisie (les voisines se chevauchaient).

## Étape 46 — Rien ne glisse de côté sur téléphone

- Un tableau de quatre colonnes ou plus devient une pile de fiches : le nom en titre, puis chaque valeur précédée du
  titre de sa colonne (`theme.label_cells` pose `data-label` sur chaque case). Le tableau de bord de l'économie, les
  devises, l'Afrique, les cryptomonnaies, la comparaison et le portefeuille se lisent sans faire glisser.
- Les choix (vues de Marchés…) et les onglets (simulateurs…) passent à la ligne, l'onglet ouvert en pastille.
- Mesuré sur sept pages : aucune zone ne déborde de côté.

## Étape 47 — Des graphiques lisibles sur téléphone

- Chaque graphique à plusieurs courbes réservait 150 px fixes à droite pour les étiquettes de fin de courbe : sur un
  écran de 340 px, la courbe tenait dans une bande étroite. Les étiquettes sont maintenant dans le graphique,
  alignées à droite au-dessus du bout de chaque courbe, détourées de la couleur du fond (`theme.end_labels`) ; la
  marge à droite passe à 12 px (économie, comparer, portefeuille, simulateurs).
- Les années de l'axe ne se chevauchent plus (`labelOverlap="greedy"`).
- Les couleurs du texte et du fond des graphiques suivent la palette de l'étape 43, la police est Inter.
