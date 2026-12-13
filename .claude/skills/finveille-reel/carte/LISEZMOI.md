# Reel « Où vendent vraiment les géants ? » (carte du monde)

Format court (~36 s, 1080×1920) : pour chaque entreprise, son logo, son chiffre d’affaires, puis la caméra zoome sur
chaque région (table `ZM` : point et niveau de zoom), qui s’allume avec son pourcentage ; vue d’ensemble ensuite. Les régions
qui s'allument une à une sur une carte du monde (de la plus petite part à la plus grande, couronne sur la n°1), avec la
liste des parts en dessous. Récap final « Le marché n°1 de chacun ». Sans voix ni musique.

- Carte : Natural Earth 110 m (domaine public), projetée par `geo.mjs` (d3-geo) → `geo.json`.
- Données : `CO` dans `carte.html`. Seulement des parts tirées des rapports annuels officiels (source affichée).
  Premier sujet (13 déc. 2026) : LVMH, Hermès, L'Oréal, Apple, exercice 2025.
- Rendu : remplacer `__GEO__` par `geo.json` → `race.html` à côté de `logo-dark.svg` et `logos/`, puis le
  `rendre.py` du dossier `course/` (`FPS=60 JPG=1`).
