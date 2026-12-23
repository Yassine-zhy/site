# Étape 68 — L'aspect du site : une seule matière, des pages mieux remplies

La direction artistique ne change pas : bleu nuit, bleu FinVeille, menthe, Inter. Ce qui change, c'est la rigueur. Les gris neutres
ont disparu, les blocs plats posés sur la page sont devenus des panneaux, et les pages d'ordinateur utilisent toute leur largeur.

| Où | Maintenant |
| --- | --- |
| Tout le site | les gris sont teintés de bleu ; en sombre, la page est bleu nuit et non plus noire |
| Tout le site | des panneaux sans bordure en clair, un pied de page bleu nuit avec le nom du site en grand |
| Fiches d'entreprise | un seul panneau pour la variation, la période, le graphique et sa légende |
| Fiches | les performances en une bande, avec des barres à la même échelle ; « En clair » à côté de la fourchette sur un an |
| Fiche d'une crypto | la période à droite du prix ; les dépêches dans un panneau |
| Le brief | la date, le nombre de dépêches et le temps de lecture dans l'en-tête ; la séance et les cours avant la grande histoire ; le mot du jour en bleu |
| Marchés | un panneau par famille d'indices ; la valeur de l'indice en grand sur chaque place ; une carte des performances sur toute la largeur |
| Accueil | les cinq cours dans un panneau ; la colonne de droite commence à la hauteur de la liste |
| Simulateurs | tous les réglages dans un panneau, sur une ligne |
| Glossaire | la lettre à gauche, les définitions sur deux colonnes : la page est deux fois plus courte |
| Comparer | le classement dans un panneau |
| Assistant | sans clé d'IA, une phrase pour le visiteur, et non plus une consigne technique |

## Une couleur se change à un seul endroit

Les couleurs sont des jetons, dans `theme.py` : `--fv-bg` (la page), `--fv-surface` (un panneau), `--fv-sunken` (un creux),
`--fv-line` (un trait), `--fv-text`, `--fv-muted`, `--fv-brand`, `--fv-up`, `--fv-down`. Chacun donne sa valeur claire et sa valeur
sombre avec `light-dark(…)`.

Trois endroits ne lisent pas ces jetons et doivent suivre à la main :

- `.streamlit/config.toml` : les champs, menus et tableaux de Streamlit ;
- `core/pages.py` : les pages que lit Google ;
- `terminal_panels.py` et `deploy/brand_index.py` : l'écran du terminal et l'écran d'attente.

`tests/test_aspect.py` échoue si le fond de Streamlit ou des pages Google s'écarte de celui du site, ou si un texte devient trop pâle
(rapport de contraste d'au moins 4,5).

## Deux petits outils

- `theme.moves_html(rows, unit)` : la bande des variations (fiches et cryptos). La plus forte donne la longueur 100 %, les autres suivent.
- `theme.page_header(…, extra="…")` : un complément dans l'en-tête, comme les chiffres de l'édition sur le brief.

## Pour vérifier

| Contrôle | Commande |
| --- | --- |
| Couleurs, contrastes, bande des variations | `pytest tests/test_aspect.py` |
| Pages entières | `pytest tests/test_app.py tests/test_pages.py` |
