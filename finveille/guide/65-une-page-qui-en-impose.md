# Étape 65 — Une page qui en impose

Sous la ville de l'accueil, tout redevenait petit : une photo réduite, des lignes à moitié vides, des mini-courbes.

| Où | Avant | Maintenant |
| --- | --- | --- |
| Accueil, la une | une photo dans un coin, trois vignettes | une mosaïque de six photos sur toute la largeur, les titres posés dessus |
| Accueil, le fil | 160 px par dépêche | l'heure à gauche, moitié moins de hauteur ; « Lire » et « Résumé » viennent au survol (toujours visibles au doigt) |
| Marchés | des cases inégales | « 24 h de Bourse » : chaque place posée à l'heure où elle ouvre, à l'heure du visiteur |
| Tuiles de cours | une courbe de 96 px | la courbe remplit la carte d'un bord à l'autre |
| Fiche | le nom écrit deux fois, un graphique étroit | le cours en très grand dans l'en-tête, le graphique sur toute la largeur |

## Comment ça marche

- **`world_day.py`** : une barre pleine est une séance en cours, remplie jusqu'à maintenant ; une barre claire est finie ou à
  venir. Le trait de l'heure avance grâce à une animation CSS qui dure une journée. Les jours
  fériés et les fermetures anticipées viennent de `core/calendars.py` (jusqu'à fin 2027, à compléter chaque décembre) ; le
  terminal s'en sert aussi.
- **La mosaïque** (`views/feed.py`, `.st-key-fvmosaic`) : une grande carte et cinq petites, ou deux s'il manque des photos.
- **Les photos refusées** par leur site d'origine : `motion.js` retire le cadre au lieu d'une image cassée.
- **`core.market.up_to_quote`** : l'historique de Yahoo a parfois une séance de retard. Le graphique finit maintenant au
  cours affiché dans l'en-tête.

Tests : `tests/test_world_day.py`.
