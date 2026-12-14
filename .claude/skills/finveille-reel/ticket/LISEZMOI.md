# Reel « Le ticket de caisse de la Bourse »

Ticket imprimé (marchés du jour), mosaïque des 40 valeurs du CAC 40, sondage 🟢/🔴 pour demain. Bruitages synthétisés (numpy), pas de musique, pas de voix.

1. `python data.py HH:MM` → `data.json` (yfinance ; après 17 h 40 pour la clôture de Paris).
2. `python patch.py` → `race.html` (injecte `data.json` dans `tpl.html`).
3. Rendu : `FPS=60 JPG=1 python render.py` (Playwright, moteur `render(t)` des autres reels) → `fr/%05d.jpg` et `events.json`.
4. `python sfx.py` → `sfx.wav` (événements `EV` de la page, pic −1,5 dBFS).
5. `ffmpeg -framerate 60 -i fr/%05d.jpg -i sfx.wav -shortest -c:v libx264 -preset slow -crf 17 -pix_fmt yuv420p -c:a aac -movflags +faststart reel.mp4`

Attention : la veille de référence du CAC est la barre journalière (avec le fixing de clôture), pas `previousClose` de fast_info.
