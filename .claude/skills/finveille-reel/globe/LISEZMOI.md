# Reel « Où vendent vraiment les géants ? » — globe 3D (style Kurzgesagt)

~37 s, 1080×1920, 60 i/s, sans voix ni musique. Globe en projection orthographique (d3-geo, Natural Earth 110 m)
qui tourne ; pour chaque entreprise : volet bleu/menthe avec son logo, carte logo + chiffre d'affaires, puis 3 zones
(de la plus petite à la plus grande) : la caméra pivote et zoome (travelling avec léger dézoom), une flèche en arc part
du siège vers la zone, la zone passe en menthe et une étiquette « Ça se vend à X % » apparaît ; ensuite dézoom, le
globe tourne et un encadré liste tout le chiffre d'affaires par zone. Fin : « Le marché n°1 de chacun ».

- Données dans `CO` de `globe.html` (zones `Z` zoomées, liste `all`), uniquement depuis les documents officiels :
  premier sujet (14 déc. 2026) LVMH (rapport annuel 2025), TotalEnergies (Form 20-F 2025, ventes externes),
  ASML (rapport annuel 2025 : Chine 29,1 %, Taïwan 25,5 %, Corée 25,0 %, reste 20,4 % calculé),
  Coca-Cola (10-K 2025, part des segments).
- Rendu : remplacer `__WORLD__` par `world.json` → `race.html` (avec `d3-*.min.js`, `logo-dark.svg`, `logos/`),
  puis `FPS=60 JPG=1` avec le `rendre.py` de `course/`.
