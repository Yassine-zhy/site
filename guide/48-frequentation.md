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
