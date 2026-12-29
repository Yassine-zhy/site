# Étape 73 — Une facture d'hébergement plus légère

Railway a prévenu le 29 décembre 2026 : les 5 $ d'usage inclus étaient dépassés. Railway facture surtout la **mémoire occupée**, minute
par minute (10 $US par Go et par mois), même sans visiteur.

## Ce qui occupait la mémoire

Les données du site ne pèsent que 2 Mo. Les bibliothèques en prennent environ 200, et c'est normal. Le vrai problème : **la mémoire
grossissait à chaque fiche d'entreprise ouverte** et ne redescendait pas. Python la libérait, Linux la gardait en réserve pour le
programme, et Railway la facturait.

| Mesure (même ordinateur, mêmes visites) | Avant | Après |
| --- | --- | --- |
| Après une visite de chaque page | 313 Mo | **287 Mo** |
| Puis 28 fiches d'entreprises ouvertes | 405 à 440 Mo | **308 Mo** |
| Puis 40 fiches | 466 Mo | **321 Mo** (réglage seul) |

## Ce qui change

- **`Dockerfile`** : deux réserves de mémoire au lieu d'une par fil (`MALLOC_ARENA_MAX=2`), rendues au système dès 128 Ko libres
  (`MALLOC_TRIM_THRESHOLD_`), et un seul fil de calcul (`OPENBLAS_NUM_THREADS=1`).
- **`core/capacity.py`** : une réponse périmée est effacée même si plus personne ne la demande. Quand la réserve est pleine, on oublie
  ce qui n'a pas servi depuis le plus longtemps, plus ce qui est arrivé en premier.
- **`ui.py`** : 600 réponses gardées au lieu de 1 000. La liste des heures (`_STAMPS`), deux fois plus longue, retenait des réponses
  déjà oubliées ; elle a maintenant la même taille.

Rien ne change à l'écran, et les données sont rafraîchies aussi souvent qu'avant.

## Essayé, puis écarté

- Un ménage forcé toutes les 10 à 60 secondes (`malloc_trim`) et un autre gestionnaire de mémoire (jemalloc) : aucun gain de plus.
- Python sans ses textes d'aide (`-OO`) : 35 Mo de moins, mais des pages cassées (graphiques Altair).
- La mise en veille du site : le premier visiteur attendrait, et la collecte des dépêches s'arrêterait la nuit.

## Le plafond de dépense

Sur railway.com, **Usage**, puis **Set Usage Limits**, partie **Compute Usage** : alerte à 8 $, limite stricte à 10 $ (le minimum
accepté). À 10 $, Railway éteint le site au lieu de facturer plus ; on le rallume en relevant la limite.
