# Étape 56 : le Terminal et la carte des marchés

## L'idée

Un poste de marché dense, comme ceux des salles de marché : fond noir, titres ambre, chiffres en chasse fixe,
panneaux côte à côte. Au centre, la carte des marchés : une carte de chaleur rectangulaire (« treemap »), le
standard des terminaux professionnels (Bloomberg, Finviz, TradingView).

Une première version montrait un « cosmos » 3D (des planètes en orbite autour d'étoiles). Il était joli à regarder et
difficile à lire : on ne compare pas la taille de deux sphères comme celle de deux rectangles. Il a été remplacé.

## La page (`views/terminal.py`, `terminal_panels.py`)

- Barre de commande `FINV›` : chercher une valeur, aller à sa fiche. Heures de Paris, New York, Johannesburg.
- Panneaux : `IDX` indices (avec le globe), `FX` devises, `MAP` la carte des marchés, `AFR` hausses et baisses
  africaines, `CRY` crypto (avec les pièces), `NWS` dernières dépêches. Tous se rafraîchissent chaque minute
  (`st.fragment(run_every=60)`), la carte aussi : elle est du DOM, sans contexte WebGL coûteux à protéger.
- La page est toujours noire, quel que soit le thème (conteneur `st.container(key="fvterm")`, CSS scopé).

## La carte (`static/fv3d/marketmap.js`)

Quatre onglets : MONDE, CAC 40, AFRIQUE, CRYPTO. On passe de l'un à l'autre sans recharger la page : Python envoie
toutes les données une fois (quelques centaines de valeurs), dans un attribut `data-mm` du conteneur.

- **Taille = poids.** La capitalisation : les tables de `scene3d.py` (`WORLD_WEIGHTS`, `WEIGHTS` du CAC 40, les
  poids africains de `core/africa.py`) et, pour la crypto, la capitalisation de CoinGecko.
- **Couleur = variation du jour.** Une échelle divergente (rouge `#c62828`, gris `#2b2f36`, vert `#23a55a`)
  interpolée en OKLab ; la borne est de 3 % (6 % pour la crypto). Python n'envoie que la variation brute : c'est le
  navigateur qui colore. Le texte est blanc à 92 %, sauf sur les verts les plus vifs, où le blanc n'aurait pas 4,5:1
  de contraste : il devient presque noir.
- **Groupes.** Un en-tête (secteur du CAC 40, pays pour le Monde et l'Afrique ; la crypto est à plat), une gouttière
  de 2 px entre les tuiles, de 4 px entre les groupes. Les pays d'une seule valeur sont réunis en « Autres ».
- **Texte.** Il s'adapte à la tuile et ne déborde jamais : grande tuile, nom, variation et cours ; moyenne, code et
  variation ; petite, code seul ; minuscule, rien. La largeur est mesurée avant de poser le texte, puis vérifiée
  une fois posé ; ce qui déborde passe à une forme plus petite. Les tuiles trop petites pour porter un texte sont
  réunies en une tuile « +N autres ».
- **Interaction.** Survol : contour ambre et info-bulle (nom, groupe, cours et devise, variation, « temps réel » ou
  « différé » et l'heure du cours quand les données la donnent : champs `t` et `l`). Clic ou Entrée : la fiche
  (`location.assign`, relativement à l'adresse de l'appli). Les tuiles se tabulent ; sur écran tactile, un premier
  appui montre l'info-bulle, un second ouvre la fiche.
- **Rafraîchissement.** Quand le fragment remplace le conteneur, un `MutationObserver` redessine la carte dans le
  nouveau, sur le même onglet (mémorisé dans `sessionStorage`), et les tuiles changent de couleur en 400 ms
  (transition CSS) au lieu de clignoter.

### Le placement : « squarified treemap »

L'algorithme de Bruls, Huijing et van Wijk (2000), écrit en JavaScript pur : on trie les poids, puis on remplit le
rectangle par rangées le long de son côté le plus court ; une rangée s'allonge tant que le pire rapport
largeur/hauteur de ses tuiles s'améliore. Les tuiles sont donc proches du carré, et la somme de leurs aires est celle
du rectangle. `tests/test_terminal.py` l'exécute avec `node` : aires, débordements, chevauchements, rapports
d'aspect.

### Pourquoi du DOM

Des `div` positionnés plutôt qu'un canvas ou du SVG : le texte est celui du navigateur, net sur tous les écrans, avec
les chiffres tabulaires d'Inter, et chaque tuile est un vrai élément focusable avec son `aria-label`.

### Comment le fichier arrive dans la page

`st.html` retire les `<script>`. Un petit composant (`MAP_LOADER` dans `terminal_panels.py`, monté par
`views/terminal.py`) importe `marketmap.js` une fois, avec la version du fichier dans l'adresse (le navigateur
recharge quand il change), puis le fichier surveille la page. C'est le même chemin que le moteur 3D (`scene3d.py`).

## Sur téléphone

La carte d'abord, sur 420 px de haut ; elle reste dans la largeur (aucun défilement horizontal). Les tuiles de moins
de 15 px sont réunies. Les petites maquettes (globe, pièces) sont masquées, et le moteur ne crée pas de contexte
WebGL pour une maquette cachée.

## Pourquoi Three.js pour le globe et les pièces

Three.js est le moteur 3D web le plus répandu et marche partout. WebGPU (plus rapide) viendra par son mode
`WebGPURenderer`, qui retombe sur WebGL quand le navigateur ne le connaît pas : pas besoin de changer de moteur.
