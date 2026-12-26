# Étape 71 — L'accueil raccourci sur téléphone

Mesuré sur un écran de 390 × 844, avec les mêmes dépêches :

| | Avant | Maintenant |
| --- | --- | --- |
| Hauteur de la page | 11,9 écrans | 5,9 écrans |
| Première dépêche | à 1 526 px (bas du 2ᵉ écran) | à 864 px (le titre « À la une » est sur le premier écran) |

Rien ne change sur ordinateur.

## Ce qui a été resserré

- **La ville** : plus basse, les six entreprises sans leur petite courbe. La liste des cinq marchés est cachée : le bandeau qui
  défile juste au-dessus donne les cours.
- **Les outils** : deux lignes au lieu de trois. « Actualiser » devient une icône, les tendances tiennent sur une rangée.
- **La une** : une grande photo, puis cinq lignes (titre à gauche, photo à droite) au lieu de cinq grandes photos. Rien ne glisse de
  côté, comme décidé à l'étape 46.
- **Le fil** : 10 dépêches puis « Afficher plus », au lieu de 20. Les boutons sont sur la ligne de la source, les titres s'arrêtent
  à quatre lignes. Qui a choisi un autre nombre dans les réglages le garde.
- **Le bas** : trois cases par rangée pour « Tu débutes ? » et « Explorer », un pied de page plus court. « Sources les plus actives »
  reste sur ordinateur seulement.

## Où c'est écrit

- `theme.py`, « Étape 71 » : un seul bloc de styles, pour les écrans de moins de 640 px.
- `ui.on_phone()` reconnaît un téléphone à ce que son navigateur annonce ; `views/feed.py` s'en sert pour le nombre de dépêches.

## Vérifié

Clair et sombre, 390 et 360 px, résumé ouvert dans la une et dans le fil, « Afficher plus » (10 puis 20) : aucune erreur, rien qui
dépasse de l'écran. Pas vérifié : la page d'un membre connecté sur téléphone, qui a plus de boutons par dépêche (ils gardent leur
propre ligne, comme avant).
