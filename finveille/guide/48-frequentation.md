# Étape 48 — La fréquentation, sans cookie

Combien de personnes viennent sur FinVeille ? Le site compte lui-même, de façon anonyme : aucun cookie, aucune
adresse IP, aucun service extérieur (rien à ajouter au bandeau de cookies ni aux mentions légales).

- `ui.count_visit` (appelé par `app.py` à chaque affichage) compte **une visite par session** (une ouverture du site
  dans un navigateur), la sorte d'appareil (téléphone ou ordinateur) et chaque page affichée. Les robots (moteurs de
  recherche, navigateurs automatisés) ne comptent pas. Une panne de la base n'empêche jamais la page de s'afficher.
- La table `traffic` ne garde que des compteurs : (jour, sorte, libellé, nombre).
- Chaque visite écrit aussi une ligne `visite : page=… appareil=…` dans les journaux du serveur (Railway : chercher
  « visite »).
- Les chiffres : **menu Outils, page Configuration**, section « Fréquentation » (administrateur seulement) —
  aujourd'hui, 7 et 30 jours, part du téléphone, courbe des visites, pages les plus vues.

Limites : sans cookie, une personne qui revient compte deux fois (ce sont des visites, pas des personnes uniques).
Sans base PostgreSQL en ligne (`DATABASE_URL`), les compteurs repartent de zéro à chaque mise à jour du site.

## Étape 49 — Les maquettes 3D lisibles en thème clair

Sur la page blanche, les maquettes se fondaient dans le fond (surtout l'économie). En thème clair seulement :
- matières gris bleuté au lieu de blanc (`kit.js::palette`), acier plus soutenu et moins réfléchissant (`atelier.js::alloy`,
  `kit.js::metal`) ;
- moins de reflets de la pièce (`vitrines.js`, `environmentIntensity` 0,42) et une lumière moins forte : le gris ne
  sature plus en blanc ;
- les courbes des taux de l'économie sont des rubans bleus, du plus récent (bleu franc) au plus ancien (pâle).
Le thème sombre ne change pas.

## Étape 50 — Une fiche pour les valeurs de Lagos, de la BRVM et de Nairobi

Avant, leurs tuiles et leurs lignes renvoyaient vers la vue Afrique elle-même : la page se rechargeait et remontait en
haut. Elles ont maintenant leur fiche, `fiche?s=BRVM:SNTS` (`africa_sheet.py`) : dernier cours, variation, date de la
séance, les valeurs de la bourse (pour un indice) ou les autres valeurs du pays, le lien vers la bourse. Ces bourses ne
publient que la dernière séance : à chaque téléchargement, le site enregistre la clôture du jour (table `closes`), et la
courbe apparaît sur la fiche dès trois séances.
