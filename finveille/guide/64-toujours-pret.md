# Étape 64 — Un site toujours prêt, et un terminal aux couleurs du site

## Plus d'attente quand personne n'est venu depuis longtemps

Avant, chaque cours avait une durée de vie. Une fois passée, le visiteur suivant attendait le nouveau téléchargement :
jusqu'à 47 secondes sur le Terminal. Maintenant (`ui.py`, « Étape 64 ») :

- **La réponse connue s'affiche tout de suite.** Si elle est trop vieille, elle est redemandée en arrière-plan pour
  l'affichage suivant. Au-delà d'une heure (ou huit fois sa durée normale), on attend la vraie réponse.
- **Un fil recharge sans arrêt** les cours, les places, les cryptos, les dépêches et les statistiques. Personne depuis dix
  minutes : il ralentit cinq fois, pour ménager les quotas des sources.
- **Un seul téléchargement à la fois** par donnée, partagé par tous ceux qui l'attendent.
- **Au démarrage, le serveur se rend visite** (`deploy/warmup.py`). Cette visite n'est pas comptée.

Temps d'affichage complet, mesuré sur le serveur de développement :

| Page | Juste après un redémarrage | Ensuite |
| --- | --- | --- |
| Accueil | 4 s | 1 s |
| Terminal | 9 s | 1,5 s |
| Économie | 18 s | 2 s |

Limite : si l'hébergeur endort le serveur, plus rien ne se recharge. Il doit rester allumé.

## Le terminal

Même carte d'en-tête, mêmes panneaux arrondis, même police et même bleu que les autres pages, en clair comme en sombre.
L'orange, le noir imposé et les codes (« MON », « FINV› ») ont disparu. Vingt dépêches défilent dans leur panneau.

## L'accueil

La ville est au milieu de la carte, la plus haute tour au centre et les autres de part et d'autre
(`static/fv3d/skyline.js`). Au clic, la caméra bouge à peine : aucune tour ne passe derrière le titre.

## Le reste

- **Économie** : la BCE laisse parfois une demande sans réponse. Un second essai, puis les chiffres précédents, remplacent
  les cases vides ; un nouvel essai a lieu cinq minutes plus tard.
- **Sujets qui montent** : plus de « Grand », « marché » ou « février ».
- **Courbes** : les noms au bout des lignes ne se touchent plus.
- **Textes** : « 3 sources indisponibles » au lieu de « 3 source(s) indisponible(s) ».

Tests : `tests/test_toujours_pret.py`.
