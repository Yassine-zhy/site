# Étape 57 : des cours plus frais et plus fiables

## Les sources, de la plus fraîche à la plus lente

| Marché | Source | Fraîcheur |
| --- | --- | --- |
| Crypto | Coinbase Exchange (secours : Binance, son miroir `data-api.binance.vision`) | temps réel, toutes les 20 s |
| Actions américaines | Finnhub, si la clé `FINNHUB_API_KEY` existe | temps réel (60 requêtes/min gratuites) |
| Autres places (Paris, Francfort, Tokyo…) | Yahoo Finance | différé d'environ 15 min, toutes les 1 à 2 min |
| Afrique (Lagos, BRVM, Nairobi, Casablanca) | les bourses elles-mêmes | dernière séance publiée, toutes les 5 min |

Le vrai temps réel des bourses européennes est payant (plusieurs centaines d'euros par mois) : le site dit
clairement « différé » au lieu de le cacher.

## La fraîcheur affichée

`Quote` porte `asof` (l'heure du cours) et `live` (temps réel ou non). `theme.freshness(q)` en fait « temps réel »,
« à 15:42 », « différé 15 min » ou « clôture du 9 déc. », affiché sur les fiches et dans les légendes.

## Les garde-fous

- `market.sanity` : un cours nul, négatif, ou qui saute de plus de 25 % (40 % en crypto) sans que la variation
  annoncée l'explique est rejeté ; on garde le dernier cours connu (`cours rejeté : …` dans le journal).
- Yahoo répond 429 quand on l'interroge trop : il est mis en pause 2 minutes, et le site sert les derniers cours
  connus.
