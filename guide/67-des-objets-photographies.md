# Étape 67 — Des objets photographiés, et un site qui répond plus vite

Les objets 3D des en-têtes étaient dessinés en direct par la carte graphique du visiteur. Ils sont maintenant **photographiés
d'avance dans Blender**, dans les couleurs du site : bleu nuit, bleu FinVeille, menthe, une touche de métal, une lumière de studio.

| Où | Maintenant |
| --- | --- |
| En-têtes de toutes les pages | un objet Blender, visible dès l'ouverture, qui pivote avec la souris ; le globe fait un tour complet |
| Marchés | les étiquettes du globe ne se chevauchent plus |
| Crypto | trois vraies pièces, avec leur cours ; les jetons qui recopient une autre crypto (WBTC, STETH…) ont quitté le classement |
| Accueil | plus de dépêche datée du futur, plus trois fois la même histoire à la une, plus de rafales d'avis de dividendes |
| Accueil | « 4 nouvelles dépêches depuis ta dernière visite » et un trait bleu dans le fil |
| Tendances | de vrais sujets : un nom propre ou un mot d'économie, repris par au moins deux médias |
| Simulateurs | « Et si j'avais investi ? » : une somme placée il y a 1 à 20 ans, avec les vrais cours, à partager par un lien |
| Quiz | la réponse n'apparaît plus dans la définition ; touches A à D et Entrée ; « Refaire mes erreurs » |
| Recherche | les dépêches aussi, et les flèches ↓ ↑ pour parcourir les résultats |
| Fiches | les indicateurs clés ne sont plus une rangée de tirets quand Yahoo refuse sa fiche : ils sont calculés ici |
| Fiches, Comparer, Économie | la définition d'un indicateur s'ouvre dans une bulle, au survol, au doigt et au clavier (`data-tip`) |
| Connexion, assistant | deux panneaux refaits, sans courbe qui passe sur le texte |
| La une et le brief | à reprises égales, une banque centrale ou une grande entreprise passe avant un communiqué ; Investing.com et sa version française comptent pour une seule source ; un même rendez-vous n'occupe pas deux rubriques |
| Sujets qui montent | un clic ouvre le fil déjà filtré (`/?q=inflation`), directement sur les résultats |
| Fiches étrangères | les comptes en dollars, en livres ou en rands sont convertis au taux du jour : TotalEnergies et Shell ont leur PER ; « SHELL PLC ORD EUR0.07 » s'écrit « Shell plc » |
| Variation des cryptos | le même chiffre partout : elle part du vrai prix d'il y a 24 h (à cinq minutes près), et non de l'heure ronde de Coinbase |
| Cryptomonnaies | les 14 plus connues ont une présentation en français (`core/coin_notes.py`), et `BTC-USD`, `SOL-USD`… ouvrent leur vraie page |
| Fiches | « En clair » : le cours, le prix, les bénéfices, le dividende et les secousses, en phrases simples (`company.plain_words`, des calculs, sans IA) ; secteurs et pays en français |
| Fiches | « Comparer ces valeurs » ouvre la page Comparer déjà remplie (`compare?s=MC.PA,RMS.PA`) |
| Résultats annuels | dans la monnaie des comptes : TotalEnergies en Md$, et non plus en « Md EUR » |
| Graphiques vides | « Inflation » (Simulateurs) et la course avec L'Oréal (Comparer) : Vega ne lit pas une colonne dont le nom a une apostrophe |
| Première ouverture d'une fiche d'entreprise | 7 à 8 s avant, environ 2,7 s après : tout ce que la page va demander part ensemble |
| Téléphone | chiffres clés deux par deux, liste des cryptos sur deux lignes par pièce, introductions plus courtes |
| Redémarrage du serveur | la page s'affiche en 2 s au lieu de 14 : elle n'attend plus le bandeau des cours |
| Fiches | « Partager » ; changer de période ne recalcule que le graphique |
| Bitcoin | la même variation (24 h) dans le bandeau et sur la page Crypto |
| Glossaire | 93 mots au lieu de 55 ; ils nourrissent aussi le quiz et la recherche |
| Photos des dépêches | demandées à la bonne taille : 185 Ko sur l'accueil au lieu de 1 700 |
| Adresse fausse | un message en français au lieu de « Page not found » |
| Devises | onze monnaies de plus : dirham, francs CFA, dinars, naira, rand… |

## Les objets : de Blender à la page

1. `tools/blender/fetch.py` télécharge la lumière de studio (Poly Haven, CC0) et la carte des terres (Natural Earth, domaine public).
2. `tools/blender/journal.py` dessine la une du journal et l'écran du terminal.
3. `tools/blender/photo.py` modélise chaque objet et le photographie sous 15 angles (72 pour le globe).
4. `tools/blender/develop.py` en fait `static/objects/<objet>/` : l'affiche, les angles, et `spots.json` (où se trouvent les points
   cliquables sur chaque photo), plus la vignette du téléphone dans `static/renders/`.

Dans la page, `scene3d.py` pose l'affiche (une simple image). `static/fv3d/photos.js` charge les autres angles quand le navigateur n'a
plus rien à faire, sur ordinateur seulement. Un téléphone ne charge que sa vignette.

**Three.js (700 Ko) ne se charge plus que sur l'accueil et les fiches d'entreprise**, où les immeubles suivent les cours du jour.
`static/fv3d/power.js` mesure le temps de dessin : un ordinateur trop lent passe à une image fixe au lieu de ramer.

## Des fichiers gardés en mémoire

Streamlit ne dit pas au navigateur combien de temps garder les fichiers de `static/`. `serve.py` le fait : un an quand l'adresse porte
une version (`?v=…`), un jour pour une image sans version, jamais pour du code sans version. En ligne, `deploy/entrypoint.sh` lance donc
`streamlit run serve.py` ; pour développer, `streamlit run app.py` marche toujours.

## Les indicateurs calculés

Yahoo refuse souvent la fiche complète d'une entreprise (trop de demandes) : LVMH n'affichait que des « — ». Les comptes publiés, eux,
passent par une autre route. `core/company.py` (`compute_ratios`, `beta`) en tire la capitalisation, le PER, le cours sur valeur comptable,
la marge, le ROE, la croissance et le bêta, avec les définitions de Yahoo. La page le dit sous le tableau. Deux garde-fous :

- les comptes et le cours doivent être dans **la même monnaie** (TotalEnergies compte en dollars et cote en euros) ;
- à New York, un titre étranger peut valoir deux ou six actions de l'entreprise : on ne calcule alors que ce qui vient des comptes seuls.

Le PER prévisionnel et le ratio VE / EBITDA ne se calculent pas ainsi : sans Yahoo, ils restent « — ».

## Pour un débutant francophone

- **« En français »**, à côté des filtres du fil : seulement les 19 sources qui écrivent en français (`FRENCH_SOURCES`, dans
  `core/config.py`). La région ne suffisait pas : la BCE publie en anglais, La Presse en français. Les tendances suivent. Le choix reste
  dans l'adresse (`?langue=fr`) ; connecté, il se garde aussi dans les réglages.
- **Moins de bruit** : « Le directeur financier de X vend des actions pour 261 218 $ » arrive par dizaines le soir. `is_noise`
  (`core/aggregator.py`) écarte ces avis automatiques, sauf pour une grande entreprise.
- **« Tu débutes ? »** : lire le brief, comprendre les mots, faire un essai. Le navigateur ne le montre qu'aux trois premières visites, ou
  jusqu'à « Ne plus afficher » (`installStart`, dans `engine.js`). Rien n'est envoyé au site.
- **Les mots anglais de Streamlit** (« Press Enter to submit form », « No results », le menu des graphiques) sont traduits dans la page
  (`installFrench`).
- **Un seul cadre** autour du champ où l'on écrit ; sur téléphone, tous les champs font 44 pixels de haut.
- La fiche d'une crypto montre **sa** pièce sur téléphone (avant : toujours celle du bitcoin), et sa période « Tout » dit depuis quand
  le cours est connu.
- Dans Comparer, les logos s'écartent au bout des courbes quand elles finissent au même niveau (`theme.spread`).

## Pour vérifier

| Contrôle | Commande |
| --- | --- |
| Objets, pièces, cours | `pytest tests/test_photos.py` |
| Fil de l'accueil, tendances | `pytest tests/test_fil_propre.py` |
| Indicateurs calculés | `pytest tests/test_indicateurs_calcules.py` |
| Cache | `pytest tests/test_serve.py` |
| Refaire un objet | `python tools/blender/photo.py kit --kinds bell --frames 15 --out rendus`, puis `python tools/blender/develop.py` |
