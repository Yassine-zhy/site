# Étape 58 — Le monde d'abord

Le site parlait trop du CAC 40. Le CAC 40 devient une place parmi d'autres ; les États-Unis viennent en tête, puis le
Canada, l'Europe, l'Asie et l'Afrique.

## Ce qui change

- **Ordre des marchés** (`core/market.py`) : `WATCHLIST` commence par S&P 500, Nasdaq, Dow Jones, S&P/TSX, puis
  Euro Stoxx 50, DAX, FTSE 100, CAC 40. `PLACES` : usa, canada, france. Les vues : Monde, États-Unis, Canada, France,
  Afrique, Devises (les adresses ne changent pas).
- **Phrase du résumé** (`core/brief.py`) : elle ouvre sur Wall Street, puis l'Europe (Euro Stoxx 50) et Tokyo. Sans
  S&P 500, elle commence par le premier marché d'actions connu.
- **Cartes en tête** : Marchés montre S&P 500, Euro Stoxx 50, Nikkei, S&P/TSX ; l'accueil S&P 500, Euro Stoxx 50,
  bitcoin, EUR/USD, or.
- **Exemples et textes** : recherche, comparaison, alertes, DCA et description pour Google citent d'abord des valeurs
  mondiales. Le CAC 40 reste complet dans la vue France, les fiches, les alertes et le DCA.

## La carte des marchés

- Onglets MONDE · ÉTATS-UNIS · EUROPE · CANADA · AFRIQUE · CRYPTO. Le CAC 40 est le groupe « France » de l'onglet Europe.
- Noms courts au lieu des codes (`short_label` dans `terminal_panels.py`) : « Samsung », pas « 005930 ».
- Texte toujours blanc ; l'échelle de couleurs garde un contraste d'au moins 4,5.
- Les poids du CAC 40 sont convertis en milliards de dollars (1 point ≈ 20 Md$) pour se comparer à ASML ou SAP.

## Vérifier

    python -m pytest -q        # 760 réussis
