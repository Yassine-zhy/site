# Étape 43 — Un rendu réaliste

Deux vidéos de studio ont servi de référence : des fonds blanc pur ou noir pur, une typographie Inter précise, des
objets réels annotés par des repères fins (un moteur en coupe), des interfaces qui ressemblent à de vrais produits.
FinVeille quitte le décor « hologramme » (verre bleu, arêtes de néon, halos) pour des matières et des objets réels.

## L'interface

- **Police** : Inter (sous licence OFL, servie par le site : `static/fonts/inter-latin-variable.woff2`). Sa coupe
  Display s'applique d'elle-même aux grandes tailles (`font-optical-sizing`). Les titres sont demi-gras, plus des
  titres d'affiche ; les chiffres sont à chasse fixe.
- **Couleurs** : blanc pur et noir pur, des gris neutres (plus de bleu nuit), le vert et le rouge des cours plus
  justes (`.streamlit/config.toml` et le bloc « Étape 43 » de `theme.py`).
- **Cartes** : un filet d'un pixel, une ombre à peine visible, plus de liseré coloré.
- La courbe décorative des en-têtes est retirée.

## La 3D

| Maquette | Avant | Maintenant |
| --- | --- | --- |
| Film du jour (`models.js::skyline`) | tours de verre bleu, arêtes de néon | maquette d'architecte : murs-rideaux et immeubles de pierre, rues d'asphalte, passages piétons, arbres, voitures ; la nuit, fenêtres et phares allumés |
| Globe de Marchés | verre bleuté, terres en points | globe de bureau : océans et continents peints (côtes lissées, déserts à leur place), pied en laiton, épingles en métal |
| Toutes les autres (`kit.js`, `atelier.js`) | verre translucide, contre-jour bleu et violet | céramique blanche ou graphite, encre imprimée, acier neutre, lumière blanche ; les livres du glossaire ont des reliures toilées |

Les étiquettes du film sont des repères de plan : un trait fin relie le nom au toit, le cadre est vert ou rouge pour
l'entreprise montrée. Le liseré au sol marque son socle.

Les arêtes de lumière (`kit.js::outline`) et les halos (`atmosphere`) sont coupés ; `window.__fvEdges = true` rend
les arêtes pour comparer.

## Tester

```bash
python -m pytest
```
