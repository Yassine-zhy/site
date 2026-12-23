# Étape 63 — La 3D fait partie de la page

Avant, chaque objet flottait dans un vide à côté du texte, et la ville de l'accueil était une dalle posée sur une carte.
Maintenant, le bloc entier est la scène.

## Ce qui change

| Où | Avant | Maintenant |
| --- | --- | --- |
| Accueil | un plateau coupé net | une ville qui va jusqu'aux bords de la carte et se perd au loin |
| En-têtes | un objet dans un grand vide | une carte : le sol, l'ombre et la lumière passent sous le titre |
| Fiche d'une action | pas de 3D | sa tour dans sa ville, les valeurs de son secteur autour ; un clic ouvre leur fiche |
| Téléphone | aucun objet dans les en-têtes | la photo de l'objet, à côté du titre |
| Page vide (favoris, alertes, suivis, portefeuille) | une phrase grise | l'objet, ce qui manque, comment commencer |
| Bas de l'accueil, « À propos » | rien | des raccourcis illustrés vers les pages |

Les immeubles du décor sont gris : le vert et le rouge restent réservés aux entreprises dont on montre la séance.

## Comment ça marche

- **La toile déborde.** Un bloc marqué `data-fv-stage` reçoit la toile entière ; l'objet garde son emplacement et son
  cadrage (`vitrines.js`, `camera.setViewOffset`). Un clic, un survol et les étiquettes tiennent compte du décalage.
- **Le lointain se dissout.** `studio.js::dissolve` rend la matière transparente avec la distance : elle se fond dans le
  fond de la page, en clair comme en sombre, sans brume d'une couleur à régler.
- **La lumière suit l'objet.** Le moteur donne à la page l'endroit où l'objet touche le sol (`--fv-px`, `--fv-py`) ; le
  CSS y pose une flaque de lumière.
- **La fiche** : `scene3d.company_data` choisit les voisines (même place, même secteur).
- **Les photos** : `static/renders/*.webp`, 18 images (environ 25 Ko chacune). Après avoir changé une maquette :
  `python tools/render_objects.py --kinds bell`.

## Vérifier

`python -m pytest tests/test_scene_page.py`, puis ouvrir l'accueil, `fiche?s=MC.PA` et `alerts`, en clair et en sombre.
