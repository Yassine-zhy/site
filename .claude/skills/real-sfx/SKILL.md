---
name: real-sfx
description: Vrais bruitages enregistrés (CC0, Freesound via l'API Openverse) pour les Reels et TikTok FinVeille — whoosh, pop, clic, ding, caisse, riser, impact, glitch, disque rayé, clavier. À utiliser dès qu'une vidéo a besoin de bruitages ; jamais de musique.
---

# Real SFX — vrais bruitages pour les vidéos FinVeille

Sons **réellement enregistrés**, trouvés par l'API publique Openverse (index de Freesound, Wikimedia, Jamendo), en
**CC0 uniquement** : libres, pas de crédit obligatoire (on garde quand même `credits.json`). Pas de clé d'API.

## Styles (bibliothèque `scripts/bibliotheque.py`, 3 sons chacun)

| Style | Moment dans la vidéo |
| --- | --- |
| whoosh | texte, graphique ou plan qui entre |
| pop | chiffre, étiquette, emoji qui apparaît |
| clic | compteur, bouton, petite étape |
| ding | bonne réponse, record, résultat positif |
| caisse | gain d'argent (« ka-ching ») |
| riser | suspense juste avant une révélation |
| impact | révélation, chute de courbe, chiffre choc |
| glitch | krach, bug, coupure brutale |
| disque-raye | retournement (« attends… ») |
| clavier | texte qui s'écrit |

## Méthode

1. Bibliothèque : `python scripts/bibliotheque.py <dossier>` (reprend où il s'était arrêté). Un son précis :
   `python scripts/chercher.py "coin drop" 1.5 <dossier>/piece 3`.
   Sans clé, Openverse limite fortement les recherches (erreur 429) : le script attend et réessaie, compter quelques
   minutes pour la bibliothèque complète. Les fichiers sont normalisés : silence de début coupé, mono 48 kHz, crête −1 dBFS.
2. Repérer les instants dans la vidéo (débuts de plans, apparitions de chiffres) à partir du minutage du modèle.
3. Mixer : `python scripts/mixer.py video.mp4 sortie.mp4 "0.0:whoosh/whoosh-1.wav:-6" "2.6:impact/impact-1.wav:-3"`.
   Limiteur à −1 dBFS sur le mélange.

## Règles

- **Jamais de musique** dans la vidéo (l'auteur choisit le son tendance dans l'appli) ; pas de voix off IA.
- **Peu de sons** : un par événement important, pas un par image. Whoosh à −6 dB, pops à −4 dB, impact à −3 dB.
- Jamais les sons « mèmes » protégés (vine boom, etc.) ni des extraits de films ou de chansons.
- Les WAV de la bibliothèque restent hors de Git (dossier de travail ou Drive de l'auteur) ; seuls les scripts et
  `credits.json` sont versionnés.
