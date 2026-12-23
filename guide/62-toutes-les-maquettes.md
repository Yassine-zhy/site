# Étape 62 — Toutes les maquettes 3D refaites

Les quinze maquettes restantes passent au style de l'étape 61 : de vrais objets de bureau (noyer, laiton, émail, papier).

| Page | L'objet |
| --- | --- |
| Le brief | le journal du matin, un café, des lunettes |
| Assistant IA | une sphère armillaire ; chaque bulle pose une question |
| En chiffres | des colonnes bleues par heure, une règle de laiton gravée |
| Comparer | deux quartiers de tours, bleu et violet, de part et d'autre d'une avenue |
| Portefeuille | un anneau d'acier et d'émail, le poids écrit sur chaque part |
| Simulateurs | des piles de pièces : l'argent versé, l'or des intérêts |
| Économie | les courbes des taux, celle du jour devant avec ses valeurs |
| Alertes | une cloche de bronze ; un clic la fait sonner |
| Mes suivis | une loupe devant la tour que l'on suit |
| Favoris | un livre ouvert et son signet de soie |
| Glossaire | quatre livres aux titres dorés ; un clic cherche leur sujet |
| Quiz | quatre cartes dans un porte-cartes, la bonne se lève |
| Réglages | trois engrenages ; un clic les fait tourner |
| Mon compte | **nouveau** : une carte de membre et une clé |
| Configuration | **nouveau** : un pupitre, un voyant et un bouton par service |
| À propos | le logo en émail sur son socle |

Les données, le survol et les clics fonctionnent comme avant. Sur téléphone, les en-têtes restent sans maquette (`theme.py`).

## Où c'est

- `static/fv3d/bench.js` : l'établi, les gestes communs (découper, tourner, graver, imprimer, socle, règle).
- `charts.js` (graphiques), `desk.js` (papier et livres), `objects.js` (cloche, assistant, engrenages, pupitre, logo).
- `districts.js` : Comparer et Suivi, bâtis avec les tours de l'accueil (`skyline.js::architect`).
- `atelier.js` est supprimé ; `scene3d.OBJECTS` dit quelle maquette va sur quelle page.

Voir le résultat : `python tools/vitrines_preview.py --kinds ring,bell,console --cols 1 --theme light`.
