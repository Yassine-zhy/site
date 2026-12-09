# Étape 53 : la Bourse de Casablanca

## La source

Le site officiel de la Bourse de Casablanca met ses cours dans la page elle-même : un bloc
`<script type="application/json" data-drupal-selector="drupal-settings-json">`, clé `live_market` :

- `/live-market/actions` : 83 actions (dernier cours, cours de référence, variation, capitalisation, secteur) ;
- `/live-market/indices` : les indices (MASI, MASI 20, MASI ESG, MASI Mid and Small Cap…). Leur clôture précédente
  est publiée à 0 : on la recalcule depuis la variation.

`core/africa.py` les lit (`parse_cse`) et les range sous le préfixe `CSE:` (`CSE:ATW`, `CSE:MASI`), comme Lagos,
la BRVM et Nairobi. Le nom d'usage des grandes valeurs (« Maroc Telecom », « Marsa Maroc ») remplace la raison sociale.

## Le certificat incomplet

Le serveur n'envoie pas son certificat intermédiaire : `requests` refuse la connexion (« unable to get local issuer
certificate »). Plutôt que de couper la vérification, on fournit l'intermédiaire officiel de Sectigo
(`core/certs/sectigo-dv-r36.pem`, valable jusqu'en 2036, téléchargé depuis l'adresse indiquée dans le certificat du
site) : `_cse_ca_bundle()` l'ajoute aux autorités de `certifi`, pour ce site seulement.

## Partout dans le site

Vue Afrique des marchés, fiches (`fiche?s=CSE:ATW`), pages pour Google (`/bourse/casablanca.html` et une page par
valeur, en dirhams), maquette 3D (poids selon la capitalisation). Si le site de la bourse ne répond pas, les autres
places restent affichées.
