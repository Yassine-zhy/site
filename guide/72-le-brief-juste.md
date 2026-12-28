# Étape 72 — Le brief dit de quel jour il parle, et chaque histoire une seule fois

Le lundi 28 décembre à 1 h, le brief en ligne annonçait une « séance de hausse à Wall Street ». C'était celle du jeudi 24 : la
Bourse était fermée depuis. Et la même histoire (la loi américaine sur les puces) occupait trois rubriques sur quatre, dont deux en
anglais.

## La phrase des marchés

> Dernière séance à Wall Street, jeudi 24 décembre : le S&P 500 a gagné 0,71 %. En Europe, l'Euro Stoxx 50 a gagné 0,25 % ; à Tokyo,
> le Nikkei a cédé 0,61 % (vendredi 25 décembre). En ce moment, le pétrole Brent chute de 3,72 %…

- Une séance d'un autre jour est **datée et au passé**. Un marché dont la séance n'est pas celle de Wall Street a sa date entre
  parenthèses.
- Ce qui cote maintenant (pétrole, or, bitcoin, euro) est dit **à part**. Le pétrole et l'or rouvrent le dimanche soir : cette séance
  compte pour le lundi.
- Un jour normal, tout est du jour et la phrase reste celle d'avant.

Le jour vient de l'historique des cours (`session_days` dans `core/brief.py`) : aucun appel de plus. Il est aussi écrit sous chaque
cours de la page.

## Les histoires

`front_page` se sert du regroupement et du classement de la une (étape 70) : une histoire par rubrique, jamais la même deux fois, en
français quand un média français la raconte. La rubrique qui a le moins de choix se sert d'abord. Deux titres qui partagent deux mots
rares sont jugés trop proches pour la même page.

Le classement de l'accueil en profite : un grand rendez-vous (Fed, BCE…) ou une entreprise suivie gagne deux points, les reportages
(« on a visité l'usine… ») passent derrière.

## Aussi corrigé

- **L'édito de l'IA** reçoit le jour de chaque séance, avec la consigne de ne jamais présenter une séance passée comme celle du jour,
  et les histoires les plus importantes au lieu des plus récentes.
- **Les sujets qui montent** sont en français, et montent vraiment : « 5 dépêches, 5 avant » n'y est plus.
- **L'e-mail du matin** et les **pages pour Google** utilisent les mêmes fonctions.
- Sur téléphone, la définition du mot du jour n'est plus cachée par les livres.
- **Le pétrole, l'or et le cuivre du lundi** : Yahoo comptait la séance du dimanche soir comme une journée entière. Le lundi à 2 h, un
  Brent passé de 90,80 à 87,27 était annoncé « stable » dans tout le site. La ligne du dimanche s'efface quand celle du lundi arrive
  (`without_sunday` dans `core/market.py`).
