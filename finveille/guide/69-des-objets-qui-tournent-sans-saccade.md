# Étape 69 — Des objets qui tournent sans saccade

Les objets des en-têtes sont des photos prises dans Blender tous les 3 degrés (5 pour le globe). La page passait d'une photo à la
suivante : à chaque passage, l'objet sautait de 10 à 25 pixels. Il tourne maintenant d'un mouvement continu, **sans une photo de plus**.

| Où | Avant | Maintenant |
| --- | --- | --- |
| Rotation | 15 positions | toutes les positions, dessinées entre deux photos |
| Vitesse | dépendait de l'écran (deux fois plus rapide à 120 images par seconde) | réglée en secondes, avec un départ et une arrivée en douceur |
| Glissé | l'objet revenait d'un coup vers la souris une fois lâché | il garde un petit élan et reste où on l'a mis |
| Points du globe | sautaient avec les photos | glissent avec le globe |
| Globe | 72 photos chargées d'un coup | seulement celles autour de l'angle, le reste quand on le tourne |
| Nouveaux cours | l'objet se rechargeait | seules les étiquettes changent |
| Ville de l'accueil | acceptait 24 images par seconde | s'allège sous 38 images par seconde |

## Comment dessiner une position qui n'a pas été photographiée

1. `tools/blender/photo.py --motion` lance un rayon par case de 4 pixels et note, pour chaque photo, **où va chaque point de l'objet**
   quand il tourne. C'est un calcul exact, à partir du vrai volume ; il traverse le verre de la loupe.
2. Le résultat tient dans une image par objet, `motion.webp` (environ 120 Ko) : rouge pour la droite, vert pour le bas.
3. `static/fv3d/morph.js` avance la photo d'avant, recule celle d'après et mélange les deux. C'est un seul rectangle à dessiner : la
   carte graphique la plus modeste y arrive.

Les photos arrivent une sur quatre d'abord : l'objet tourne avant que tout soit chargé. Sans carte graphique, avec « réduire les
animations » ou en économie de données, l'affiche reste, immobile.

## Refaire un objet

    python tools/blender/photo.py <dossier> --out <images> --kinds bell --only 0 1 2 3 4 5 6 8 9 10 11 12 13 14 --size 720x576
    python tools/blender/develop.py <affiches> <images>
    python tools/blender/photo.py <dossier> --out static/objects --kinds bell --motion

La dernière commande vient toujours après `develop.py`, qui réécrit `spots.json`.

## Pour vérifier

| Contrôle | Commande |
| --- | --- |
| Photos et chemins complets | `pytest tests/test_photos.py` |
| Adresses versionnées des modules | `pytest tests/test_version_assets.py` |
