---
name: finveille-reel
description: Fabrique un Reel Instagram FinVeille (9:16, ~25 s) avec voix off française, sous-titres mot par mot calés à la milliseconde, chiffres qui comptent, cartes et emojis, plans de vraies vidéos libres de droits, SANS musique, puis le dépose dans les brouillons Buffer. À utiliser dès que l'auteur demande « un Reel », « une vidéo », « refais la vidéo », « une vidéo avec voix off » pour FinVeille.
---

# Reel FinVeille avec voix off

Le modèle validé par l'auteur est `exemple-tokyo/` (Reel « Tokyo plonge, Wall Street tient bon », 13 déc. 2026).
Repartir de ce dossier à chaque fois : on change l'histoire, les chiffres et les plans, pas la méthode.

## Ce que l'auteur veut (non négociable)

- **Une histoire, pas une liste de chiffres** : accroche (0-3 s) → ça se propage → deuxième coup → retournement
  (« Mais… ») → les gagnants → ce qu'il faut retenir → « Tout est en direct sur finveille point com. Abonne-toi ! ».
  7 phrases courtes, 20 à 26 s au total, ~220 mots/min : du rythme, peu de silence entre les phrases (0,10 s).
- **Voix off** française **grave et sérieuse, sans en faire trop** (≈ 105-115 Hz), générée avec Chatterbox (gratuit,
  local) en imitant `voix-ref-grave.wav` : voix synthétique abaissée (rubberband `pitch=0.80`), pas une vraie
  personne — ne jamais cloner la voix de quelqu'un d'autre que l'auteur. **Aucune musique** dans le fichier :
  l'auteur ajoute son son dans Instagram (style French touch : Justice, Daft Punk, Kavinsky…).
- **Vif** : un plan toutes les ~1,2 à 1,6 s, zoom lent sur chaque plan, petit flash blanc à chaque coupe.
- **Sous-titres mot par mot** en haut (style de sa référence « 5 repos GitHub ») : chaque mot apparaît quand il est
  dit, le mot clé est surligné (bleu `#3b6cff`, menthe `#6ee7a8`, rouge `#ff5470`), chiffres écrits en chiffres.
- **Éléments à l'écran** : gros chiffre qui compte jusqu'à la vraie valeur au moment où la voix le dit, cartes de
  cours qui glissent, emojis qui sautent, barre de progression en haut, bandeau des cours qui défile en bas, logo
  `logo-dark.svg` en filigrane en haut à gauche, fin assombrie avec le logo et « ➕ Abonne-toi ».
- **Vérité** : chiffres du jour pris sur finveille.com (panneaux du Terminal), jamais inventés. Ne jamais donner une
  cause (« à cause de… ») qu'aucune dépêche du jour ne donne.
- Vidéos : Mixkit (gratuites, usage commercial). Pas de vrai morceau de musique, pas de célébrité.

## Étapes

1. **Outils** (une fois par conteneur) : `bash scripts/installer.sh`. Le modèle de voix se télécharge sur Hugging
   Face au premier lancement (~3 Go) ; si 429, attendre une minute et relancer.
2. **Données** : lire les chiffres du jour sur finveille.com/terminal (Playwright, `.st-key-tm_p_idx`, `tm_p_mov`,
   `tm_p_sec`, `tm_p_nws` pour les dépêches).
3. **Texte** : écrire les 7 phrases dans `script.json` (liste de chaînes). Écrire les nombres en lettres
   (« quatre pour cent ») et les noms difficiles phonétiquement (« fine veille point com », « Francfort » plutôt
   qu'« l'Allemagne »).
4. **Voix** : `HF_HUB_OFFLINE=1 /home/user/ext/cbvenv/bin/python scripts/voix_generer.py <dossier>` → deux prises
   par phrase `l<i>_1.wav`, `l<i>_2.wav` (référence `voix-ref-grave.wav`, `exaggeration=0.45`, `cfg_weight=0.55`,
   `temperature=0.7`). Puis rythmer chaque prise retenue : `bash scripts/voix_rythmer.sh l0_1.wav g0.wav`
   (tempo 1.22 sans changer la hauteur + EQ + compresseur ; 1.18 si un mot devient flou).
5. **Contrôle de la voix** : `/home/user/ext/wxvenv/bin/python scripts/voix_verifier.py <dossier>/g*.wav` (après
   rythme). On garde la prise la plus fidèle ; si aucune ne l'est, reformuler ou régénérer avec d'autres graines.
6. **Assemblage + calage** : lister `[fichier, texte]` dans `lines.json`, puis
   `/home/user/ext/wxvenv/bin/python scripts/voix_assembler.py <dossier>` → `voice.wav` et `timing.json`
   (début et fin de chaque mot, par WhisperX).
7. **Plans** : choisir 2 ou 3 vidéos Mixkit par phrase (`https://assets.mixkit.co/videos/<id>/<id>-1080.mp4`, sinon
   `-720.mp4`), répartir la durée de chaque phrase entre ses plans → `plans.json` `[id, début_dans_la_source, durée]`.
8. **Calques** : copier `exemple-tokyo/calques.html` en `<dossier>/calques.html` et n'y changer que le contenu :
   blocs de sous-titres `C` (`[mot, indice_du_mot, surlignage]`), chiffres, cartes et emojis. Les temps ne s'écrivent
   jamais à la main : `W(i)` = début du mot n° i de `timing.json`, `S(j)` = début de la phrase j, `D` = durée. Une
   nouvelle voix recale donc tout seule. Puis `python3 scripts/calques_preparer.py <dossier> <dossier>/calques.html`
   (injecte `timing.json` et les coupes de `plans.json`).
   Vérifier 8 images clés avec `REEL_DIR=<dossier> python scripts/calques_rendre.py 1.0 2.6 …`, puis tout rendre
   sans argument (30 i/s).
9. **Montage** : `REEL_DIR=<dossier> CLIPS=<dossier des vidéos> bash scripts/monter.sh` → `reel.mp4`
   (voix normalisée à −14 LUFS, pas de musique).
10. **Relecture** : planche d'images (`fps=1,tile=8x3`) : aucun texte coupé ou illisible, chiffres justes, fin lisible.
11. **Buffer** : `upload_asset` (fichier + PUT), puis `create_post` sur le canal Instagram, `type: reel`,
    `schedulingType: notification`, `saveToDraft: true`, avec la légende. Supprimer l'ancien brouillon du même sujet.
    Envoyer la vidéo à l'auteur et un titre de musique qui colle au rythme.
