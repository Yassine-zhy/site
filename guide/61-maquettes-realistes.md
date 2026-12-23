# Étape 61 — Des maquettes 3D réalistes : la ville, le globe, les pièces

Les trois premières maquettes de la nouvelle génération. Les quinze autres gardent leur rendu en attendant.

## Ce qui change

| Page | Avant | Après |
| --- | --- | --- |
| Accueil | six boîtes identiques | six architectures (gradins et flèche, verre arrondi, verrière en biseau, lames, piste d'hélicoptère, sommet facetté), trottoirs, voitures, arbres, lampadaires |
| Marchés | carte peinte à la main, méridien coupé | images satellite de la NASA avec relief, demi-méridien en laiton gradué, pied en noyer ; la nuit, les villes s'allument |
| Crypto | trois pièces grises | or, argent, bronze ; faces sculptées, posées sur un présentoir |

Les données se lisent comme avant : hauteur (taille), vert ou rouge (séance), étiquettes, survol et clic.

## Comment c'est fait

- `static/fv3d/studio.js` : l'éclairage (un studio photo ou un ciel, qui se reflète dans les objets), les matières et les
  ombres. Une maquette le demande avec `studio: "studio"` ou `studio: "sky"`.
- `globe.js`, `coins.js`, `skyline.js` : une maquette par fichier. `stale()` dit qu'une image vient d'arriver et qu'il
  faut redessiner : sans cela, une maquette au second plan sur téléphone restait incomplète.
- `static/fv3d/img/` : ce que le navigateur charge, environ 400 Ko par page. Son contenu compte dans la version du
  moteur (`scene3d.py`, `deploy/version_assets.py`).

## Refaire les pièces (Blender, seulement pour l'atelier)

Le site n'a pas besoin de Blender. Pour modifier un modèle, avec Python 3.13 :

```bash
pip install bpy pillow numpy
python tools/blender/coins.py BTC,ETH     # les faces des pièces
python tools/blender/city.py              # les tours, voitures, arbres, lampadaires
python tools/make_earth_maps.py <dossier des images>   # les cartes du globe
```

Voir le résultat : `python tools/vitrines_preview.py --kinds globe,coins,skyline --cols 1 --theme light` (`--phone` pour
le téléphone, `--pose n:Nvidia` pour une entreprise choisie).

## Crédits

Images de la Terre : NASA (Blue Marble, Black Marble), domaine public, par le paquet `three-globe` (MIT).
`GLTFLoader.js` : three.js r170 (MIT). Les modèles sont faits maison.
