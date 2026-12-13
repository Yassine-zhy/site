# Reel « course de courbes » (format validé par l'auteur, 13 déc. 2026)

« Tu investis 100 € par mois pendant N ans dans… » : courbes qui avancent mois par mois, compteur « Total versé »,
pauses de 2,8 s sur de vrais événements (zoom sur un actif, les autres s'effacent), puis classement final avec les
multiplicateurs. Fond bleu nuit, Inter, surlignage bleu `#3b6cff`, logo `logo-dark.svg` entre deux lignes.
**Aucune voix, aucune musique** : l'auteur ajoute le son dans Instagram.

1. Cours mensuels ajustés (dividendes réinvestis) avec yfinance ; actions US divisées par `EURUSD=X` ; indices via
   des ETF capitalisants (SXR8.DE, C40.PA). Livret A : taux officiels par semestre, vérifiés en ligne.
2. Valeur de 100 € investis le dernier jour de chaque mois → `{"dates":[…],"series":{nom:[valeurs]}}`
   (voir `exemple-10ans.json`). Événements : variations calculées sur ces mêmes données, jamais de cause inventée.
3. Dans `course.html`, adapter `SER` (couleurs, pastilles) et `EV` (mois, début du zoom, texte, chiffre) ; remplacer
   `__DATA__` par le JSON → `race.html` à côté de `logo-dark.svg` et du dossier `logos/` (logos Wikimedia Commons recadrés en pastille).
4. `REEL_DIR=<dossier> python rendre.py 5 20 46` pour vérifier, puis sans argument (30 i/s), puis
   `ffmpeg -framerate 30 -i fr/%05d.png -f lavfi -i anullsrc=r=48000:cl=stereo -shortest -c:v libx264 -crf 18 -pix_fmt yuv420p -c:a aac reel.mp4`.

Rendu : `FPS=60 JPG=1 REEL_DIR=<dossier> python rendre.py` (~2 min 30), images rendues **dans l'ordre** : les
étiquettes sont des ressorts amortis avec hystérésis (permutation seulement à 4 % d'écart), l'étiquette doublée
s'efface. Pour vérifier un passage, rendre une fenêtre continue, pas des images isolées.
Contrôle avant rendu : aucun point actif hors du cadre (`x ≤ CX1`, `CY0 ≤ y ≤ CY1`) sur toute la timeline, et pas de
saut de caméra (variation d'échelle < 15 % par image à 60 i/s). Le bord droit du graphique est calé sur le point actuel.

## Variante « 1 000 € depuis janvier : X ou Y ? » (`depuis-janvier.html`)

Format court (~35 s) repris des Reels les plus vus de pea.fr : 1 000 € placés le 1er jour de bourse de l'année, cours
quotidiens, le mois en cours sous le titre, 4 pauses sur des mois réels, classement final en %. Ligne pointillée
« Mise » à 1 000 €. Premier sujet : or / Bitcoin / MSCI World (13 déc. 2026).
