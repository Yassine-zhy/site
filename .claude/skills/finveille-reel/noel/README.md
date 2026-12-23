# Reel « 100 € d'actions à chaque Noël » (course de cadeaux en 3D)

Page three.js `race.html` avec `render(t)` : tours en paquet cadeau, à l'échelle de la première, rangs lissés, pauses sur les
moments forts, question à la fin. 29,6 s, 1080×1920, 30 i/s, piste muette.

1. `python fetch.py` (cours ajustés de toutes les marques → `data.json`), puis `python final.py` (vraie clôture du jour → `six.json`).
2. `ln -s <dépôt>/finveille/static/fv3d fv3d` dans ce dossier (la page réutilise le studio photo du site).
3. `python r.py chk 1.6 7.5 24.5` pour regarder des images ; `python r.py all 0 4` … `all 3 4` en parallèle (environ une minute).
4. `ffmpeg -framerate 30 -i fr/%05d.jpg -f lavfi -i anullsrc=r=48000:cl=stereo -shortest -c:v libx264 -crf 17 -pix_fmt yuv420p -c:a aac noel.mp4`
5. `python tab.py && python cadeau.py` : l'image à envoyer à ceux qui commentent.

À changer pour un autre sujet : `B` (marques, couleurs), `SEG` (rythme), les textes dans `render`.
Photo de fond : Aude (CC BY 4.0), Wikimedia Commons.

## Version retenue : `duel.html` (deux cadeaux, 36 s, 60 i/s)

L'auteur a jugé la course à six illisible (« ils bougent trop vite, on comprend rien »). Règles pour la suite :
- deux éléments, trois au plus, qui **ne changent jamais de place** ;
- une seule action à la fois (le paquet tombe, la tour bouge une fois, puis une pause) ;
- 60 i/s et pas plus de 6 à 8 px par image (`python flu.py` le mesure et repère les textes qui débordent) ;
- une phrase courte par moment fort.

Rendu : `python r2.py all 0 4` … `all 3 4` → `fr2/`, puis ffmpeg avec `-framerate 60`.
