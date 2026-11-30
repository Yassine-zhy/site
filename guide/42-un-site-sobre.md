# Étape 42 — Un site sobre, sans les tics des sites générés

Une liste circule des « signes qu'un site a été fait par l'IA ». FinVeille les retire un par un : l'objectif est un
rendu de site d'information financière, pas de page de démonstration.

| Signe | Ce qui a changé |
| --- | --- |
| Flèches | « Voir la fiche », « Toutes les dépêches », « Lire » sans flèche ; les chemins de menu s'écrivent « Réglages, rubrique… ». Les triangles ▲ ▼ des variations restent : c'est la convention des cours. |
| Petits points | plus de « · » entre les informations : des virgules (63 textes) ; plus de grille de points sous les maquettes |
| Surtitres | plus de libellé en capitales au-dessus des titres ; les en-têtes de page n'ont plus de rubrique au-dessus |
| Un mot en couleur | les titres de page sont d'une seule couleur, sans fin de phrase en bleu (« Les marchés mondiaux », « Le brief du jour ») |
| Étincelles | l'assistant et l'analyse IA ont des icônes de conversation et de graphique |
| Tout en cartes | les titres du moment et les marchés de l'accueil sont une colonne simple, séparée par un filet |
| Sections numérotées | les titres du moment ne sont plus numérotés (ce n'est pas un classement) |
| Rond vert | plus de point qui clignote devant « Marchés », ni devant les rubriques |
| Halo flou | plus de flou d'arrière-plan, de lueur autour des maquettes 3D (bloom), de lumière qui suit la souris, ni de reflet |
| Police serif à la mode | Newsreader remplacée par IBM Plex Sans dans le fil, le brief et le quiz |
| Bordures à gauche | les encadrés gardent un filet fin régulier |
| Pastilles | les variations sont du texte vert ou rouge, les rubriques du texte simple |
| Chiffres inventés | la capitalisation approximative du bandeau du film est retirée (les tailles approchées ne servent qu'aux hauteurs) |
| Phrases de deux mots | les titres nomment la page : « Glossaire », « Réglages », « À propos » |
| Apparition au défilement | rien n'apparaît au défilement ni à l'ouverture, les nombres ne roulent plus, les cartes ne s'inclinent plus |
| Effet pixel | plus de nuage de points animé derrière les pages ni de poussière autour des maquettes |

Ce qui reste du mouvement répond au visiteur : le film du jour (qu'on peut mettre en pause), le survol d'un immeuble,
le bandeau des cours qui défile.

## Tester

```bash
python -m pytest
```
