# Étape 66 — Le grand écran

Même identité, en plus spectaculaire, surtout sur ordinateur. L'outil de chaque page reste visible dès l'arrivée.

| Où | Maintenant |
| --- | --- |
| Toutes les pages (dès 1200 px) | le contenu s'élargit jusqu'à 1580 px marges comprises, la barre du haut s'aligne dessus ; l'en-tête devient une scène, avec un objet 3D et un titre bien plus grands |
| Crypto | les 20 premières cryptos en bulles : la surface suit la capitalisation, la couleur la variation ; une bulle ouvre sa fiche |
| Économie | l'inflation en très grand, face au trait des 2 % |
| Brief | une première page : les cours, une grande photo avec le titre dessus, trois histoires |
| Quiz | une question attend déjà ; quatre cartes se retournent avec la définition de chaque terme ; « Question suivante » est au-dessus des cartes |
| Simulateurs | le résultat en très grand, le détail à côté |
| Comparer | la course : les logos au bout des courbes, le classement à côté |
| Le fil en chiffres | une carte de chaleur, rubrique par rubrique et heure par heure (elle remplace quatre graphiques ; les chiffres restent dans le tableau) |
| Portefeuille, suivis | déconnecté, un exemple avec de vrais cours, marqué « Exemple » |

## Comment ça marche

- **`core/shapes.py`** : les calculs, sans affichage. `pack` range les bulles : chacune se pose contre deux autres, à la place
  libre la plus proche du centre. Le résultat est toujours le même pour les mêmes données. Les plus petites pièces sont un peu agrandies pour rester
  cliquables, et la page le dit.
- **`showpieces.py`** : le HTML et le CSS des pièces. Une donnée absente donne une chaîne vide, et la page s'affiche sans la pièce.
- **`theme.py`**, bloc « Étape 66 » : le moteur 3D cadre l'objet dans `.fv-obj` ; agrandir ce cadre suffit à agrandir l'objet.
  Les pages-outils (quiz, simulateurs, comparer, glossaire, terminal…) gardent un en-tête plus bas.
- **Bitcoin a deux variations** : sur 24 h glissantes (page Crypto) et depuis la clôture de la veille (bandeau). Elles
  peuvent être de signe contraire.

Tests : `tests/test_showpieces.py`.

## La clôture manquante

Le 23 décembre 2026, Yahoo n'avait pas publié la clôture du 22 pour New York, Toronto et une partie des indices. La variation
du jour partait donc du 21 : CAC 40 à +1,63 % au lieu de +1,07 %. `core/market.py` complète maintenant une séance vide, ou
supprimée, au milieu des cinq dernières, avec son dernier cours horaire (`fill_last_closes`, `fill_history`). Les heures sont
rangées en temps universel, sinon l'ouverture de Tokyo passe pour la clôture de la veille. Tests : `tests/test_official_price.py`.
