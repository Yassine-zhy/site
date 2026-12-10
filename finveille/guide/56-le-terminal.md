# Étape 56 : le Terminal et le cosmos des marchés

## L'idée

Un poste de marché dense, comme ceux des salles de marché : fond noir, titres ambre, chiffres en chasse fixe,
panneaux côte à côte. Au centre, une vue 3D spatiale : le cosmos des marchés.

## La page (`views/terminal.py`, `terminal_panels.py`)

- Barre de commande `FINV›` : chercher une valeur, aller à sa fiche. Heures de Paris, New York, Johannesburg.
- Panneaux : `IDX` indices (avec le globe), `FX` devises, `AFR` hausses et baisses africaines, `CRY` crypto (avec les
  pièces), `NWS` dernières dépêches. Ils se rafraîchissent chaque minute (`st.fragment(run_every=60)`).
- Le cosmos est hors des fragments : son contexte WebGL n'est pas recréé chaque minute.
- La page est toujours noire, quel que soit le thème (conteneur `st.container(key="fvterm")`, CSS scopé).

## Le cosmos (`static/fv3d/cosmos.js`)

Quatre systèmes : Monde, CAC 40, Afrique, Crypto. L'étoile est le marché ; les planètes, ses entreprises : taille
selon leur poids, couleur selon la séance (vert, gris, rouge). Survol : nom et variation ; clic : la fiche (nouvelle
action `link` dans `vitrines.js`). Pas de halo global : un sprite doux par étoile.

## Sur téléphone

Le cosmos d'abord (340 px), moins d'étoiles et de planètes ; les petites maquettes (globe, pièces) sont masquées,
et le moteur ne crée pas de contexte WebGL pour une maquette cachée : un seul contexte au lieu de trois.

## Pourquoi Three.js et pas un autre moteur

Three.js est le moteur 3D web le plus répandu et marche partout. WebGPU (plus rapide) viendra par son mode
`WebGPURenderer`, qui retombe sur WebGL quand le navigateur ne le connaît pas : pas besoin de changer de moteur.
