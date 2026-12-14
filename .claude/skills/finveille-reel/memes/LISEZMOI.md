# Bibliothèque de clips pour les mèmes FinVeille

Les vidéos ne sont **jamais** dans Git : elles sont sur le Google Drive de l'auteur, dossier « FinVeille – clips mèmes »
(`bruts/` = ce que l'auteur envoie, `clips/` = morceaux découpés). Ce dossier-ci ne garde que le catalogue.

- Les clips sont fournis par l'auteur (extraits de films compris) ; Claude ne télécharge jamais d'extrait de film lui-même.
- Découpe : 1 à 4 s, 9:16 1080×1920, sans le texte d'origine ni le son, h264 `-crf 18`.
- Une personne célèbre sert de **réaction** à un chiffre, jamais de pub pour FinVeille (pas de « va sur finveille.com » sur son visage).

Fiche d'un clip dans `catalogue.json` :

```json
{"id": "loup-poitrine-01", "fichier": "loup-poitrine-01.mp4", "drive_id": "…", "source": "Le Loup de Wall Street (fourni par l'auteur)",
 "scene": "tapotement sur la poitrine au déjeuner", "duree": 2.4, "cadrage": "visage centré",
 "emotion": ["mépris", "assurance"], "citation": "Fugazi", "chutes": ["action qui s'effondre", "conseil d'un « expert »"]}
```

Mème type (modèle : une phrase ironique fixe, coupes franches, 6 à 10 s, sans musique ni bruitage) : plan d'accroche sur
photo libre → clip de réaction → carte chiffrée (vraies données du jour) → une seule question en fin.

## Modèle réalisé : `stellantis/` (14/12/2026)
Clips 03 → 28 (légende ironique fixe) → carte chiffrée animée → 20 (ralenti ×2) → 19 → sondage 🟢/🔴. 12 s, muet.
`data.json` (yfinance STLAM.MI depuis le 2 janvier) → `python build.py` (calques + cartes) → `C=… bash monter.sh`.
