# Étape 52 : de vraies pages pour Google

## Pourquoi

Streamlit dessine tout en JavaScript : Google ne lisait qu'une page (l'accueil). Les recherches où FinVeille peut se
placer sont précises et peu disputées en français : « cours Sonatel », « BRVM aujourd'hui », « taux directeur
définition ». Il faut une page lisible sans JavaScript pour chacune.

## Ce qui est généré

| Adresse | Contenu |
| --- | --- |
| `/bourse/afrique.html` | les bourses africaines du jour, plus fortes hausses et baisses |
| `/bourse/{place}.html` | Johannesburg, Le Caire, Lagos, BRVM, Nairobi |
| `/bourse/{place}-{valeur}.html` | une page par valeur : cours, variation, courbe, autres valeurs du pays |
| `/glossaire/{terme}.html` | une définition par terme, et `index-des-termes.html` |
| `/resume/AAAA-MM-JJ.html` | le résumé du jour (marchés, à la une, Afrique, mot du jour), `aujourdhui.html`, `archives.html` |

Chaque page a son titre, sa description, son adresse canonique, ses données schema.org (terme défini, article,
fil d'Ariane, auteur) et un bouton « Ouvrir dans FinVeille » vers la page interactive.

## Comment

- `core/pages.py` fabrique le HTML (fonctions pures, testées dans `tests/test_pages.py`).
- `public_pages.py` écrit les fichiers dans le dossier `static/` de Streamlit, servi à la racine du site, et refait
  `sitemap.xml`. Un fil d'arrière-plan (`start()`, lancé depuis `app.py`) recommence toutes les 30 minutes avec les
  données déjà en mémoire.
- Le disque du conteneur est effacé à chaque déploiement : les résumés du jour sont aussi gardés en base (table
  `public_pages`) et réécrits au démarrage, pour garder les archives.
- À la construction, `deploy/brand_index.py` publie déjà le glossaire et donne ces dossiers à l'utilisateur
  `finveille`, qui fait tourner le site.

## Vérifier

`curl https://finveille.com/bourse/afrique.html`, `/glossaire/inflation.html`, `/resume/aujourdhui.html`, puis
`/sitemap.xml` (plus de 150 adresses). Dans Google Search Console, soumettre le sitemap.
