# Reel « bilan de l'année du CAC 40 » (15 déc. 2026)

Vidéo sérieuse, muette, 28 s, 60 i/s : 1 000 € le 2 janvier → meilleure et pire action, le CAC 40 presque à plat,
« 27 actions sur 40 ont monté », les 3 pires, les 3 meilleures, duel en barres, question « Écris 2027 » et
récompense (classement des 40, 1080×1350).

1. `python fetch.py 2026-12-11` (dernière clôture COMPLÈTE : Yahoo publie les actions avec retard, vérifier
   qu'aucune n'est vide). Actions dividendes réinvestis, indice ^FCHI hors dividendes (le dire à l'écran).
2. Les noms des 3 meilleures / 3 pires sont écrits dans `tpl.html` (fonctions `flop` et `best`) : les mettre à jour.
3. Photo : `img/brongniart.jpg` = « Palais Brongniart Paris 5.jpg », Chabe01, CC BY-SA 4.0 (Wikimedia Commons,
   miniature 1280 px via l'API ; l'URL directe est refusée aux robots). Non versionnée : la retélécharger.
4. `tpl.html` → `race.html` (remplacer `__DATA__`), `FPS=60 JPG=1 python render.py`, puis
   `ffmpeg -framerate 60 -i fr/%05d.jpg -f lavfi -i anullsrc=r=48000:cl=stereo -shortest -c:v libx264 -crf 17 -pix_fmt yuv420p -c:a aac reel.mp4`.
5. Récompense : `recompense.html` (même `__DATA__`), appeler `draw()` puis exporter le canvas.

Ne pas utiliser `top` comme nom de fonction (réservé par le navigateur).
