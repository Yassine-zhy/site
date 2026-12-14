# Reel « 100 € par mois depuis ta naissance » (sans son)

Format qui marche (transformation d'argent) : accroche dès la 1re image (le gros chiffre défile déjà), une coupe toutes les ~1,5 s,
4 années de naissance (2010, 2007, 2004, 2000) sur une échelle commune, comparaison en barres, puis « Écris ton année de naissance
en commentaire 👇 ». Aucune musique ni bruitage : piste audio muette, l'auteur choisit le son dans l'appli.

1. Taux BCE : télécharger `https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip` et le décompresser dans `dl/`.
2. `python fetch.py [années…]` → `data.json` (SPY ajusté = dividendes réinvestis, converti en € au taux BCE ; 100 € le 1er jour de bourse de chaque mois).
3. Photos dans `img/` : `bebe.jpg` (Evan-Amos, domaine public), `gateau.jpg` (Francesca Cesa Bianchi, CC BY-SA 3.0 it), `nyse.jpg` (Arild Vågen, CC BY-SA 4.0), toutes sur Wikimedia Commons.
4. `python patch.py` → `race.html`, puis `FPS=60 JPG=1 python render.py` (même `render.py` que les autres reels).
5. `ffmpeg -framerate 60 -i fr/%05d.jpg -f lavfi -i anullsrc=r=48000:cl=stereo -shortest -c:v libx264 -preset slow -crf 17 -pix_fmt yuv420p -c:a aac -movflags +faststart reel.mp4`

Récompense : `python mon_chiffre.py 2003 1998` → `chiffre-2003.png`… (1080×1350, à envoyer en message). Avant 1999 (pas d'euro), le calcul part de janvier 1999 et l'image le dit.
Attention : `fetch.py` relit les cours du jour ; ne pas le relancer après le rendu sinon `data.json` ne correspond plus à la vidéo.
