# Reel « 100 € investis le jour de la sortie de… »

Compteur qui suit la vraie courbe de l'action (cours ajustés, dividendes réinvestis, convertis en euros) depuis le
jour de sortie d'un produit culte, avec photo libre créditée, tampon de date, multiplicateur et classement final.

1. `python fetch.py` (yfinance) : écrit `data.json` et affiche le tableau de contrôle (départ, arrivée, change).
   Vérifier qu'aucune valeur n'est aberrante (les divisions d'actions sont déjà dans les cours ajustés).
2. Photos libres dans `img/` (Wikimedia Commons), crédits dans `patch.py` (`CR`).
   `cut:1` dans `META` = photo détourée (PNG transparent) posée sur un dégradé bleu.
3. `python patch.py` : injecte les données dans `race.html` (nom attendu par `render.py`, à reprendre de `../globe/`).
4. `FPS=60 JPG=1 python render.py` puis ffmpeg (voir `../globe/LISEZMOI.md`).

Pour changer de produits : modifier `items` dans `fetch.py` et `META` dans `sortie.html` (titre avec son article,
`n2` pour le classement, `pre` = « Sortie le / Lancé le / Présentée le »). L'ordre suit la valeur finale.
Rien dans les 220 px du bas : la zone de l'interface Instagram.
