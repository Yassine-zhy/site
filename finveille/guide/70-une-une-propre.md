# Étape 70 — Une une propre : de l'économie, en français, chaque histoire une seule fois

Le 26 décembre, la une montrait « Comment Berlin est devenue chic », une sélection télé et une tribune politique, des titres anglais au
milieu des français, et l'affaire Alpine deux fois. Sur les 571 dépêches de ce jour-là, le tri en écarte 83.

| Où | Avant | Maintenant |
| --- | --- | --- |
| Sujets | tout ce que publiaient les flux « Économie » | recettes, films, tribunes, météo, rediffusions et publicités écartés |
| Langue | français et anglais mêlés | français ; le bouton « Monde (en anglais aussi) » ajoute les autres |
| Répétitions | une ligne par média | une ligne par histoire, avec « reprise par 3 autres médias » |
| La une | les plus récentes avec une photo | les plus reprises et les plus économiques ; les conseils pratiques passent après |
| Tendances | Alpine, A390, Renault, « Risque d'incendie » | Alpine, puis d'autres sujets |

## Comment ça marche

Tout est dans `core/relevance.py`, sans modèle ni appel réseau.

1. **Le sujet** (`off_topic`). La rubrique que le média écrit dans l'adresse (`/culture-lifestyle/`, `/opinions/`) compte contre
   l'article, les mots d'économie du titre comptent pour. Les sources qui ne publient que de la finance (`SPECIALISTS`) ne sont pas
   triées. Le tri se fait à la collecte : le brief, les statistiques et l'assistant en profitent aussi.
2. **Les répétitions** (`group_stories`). Deux titres racontent la même histoire s'ils partagent assez de mots rares. « Alpine » pèse
   lourd, « Noël » presque rien. Au sein d'un même média il en faut plus : « CAC 40 : alors que… » revient tous les jours.
3. **La une** (`front_rank`). Trois points par autre média, jusqu'à huit pour le fond, un point de moins toutes les quatre heures.

Une recherche sans résultat français montre les dépêches en anglais, et le dit. Choisir une source anglaise ou la région « Monde » les
montre aussi.

## Corrigé au passage

- Une dépêche sur une entreprise connue n'est plus rangée dans « Macro » par défaut.
- Un nom coupé dans les tendances (« nald Trump ») quand un titre contenait des points de suspension.
- « 1 100 » ne se coupe plus en deux lignes.
- Un test sur les Bourses africaines échouait le week-end.

## Régler le tri

Un bon article disparaît ? Ajouter son mot à `_STRONG` ou `_BROAD`. Un intrus passe ? Ajouter sa rubrique à `_OFF_SECTION`. Mettre le
titre dans `tests/test_une_propre.py`, puis lancer `pytest tests/test_une_propre.py`.
