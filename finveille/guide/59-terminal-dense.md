# Étape 59 — Un Terminal dense, comme un poste de marché

Le Terminal devient un vrai poste de marché : fond noir, panneaux numérotés par un code court, chiffres en monospace,
accents ambre. Le globe et les pièces 3D en sortent ; de la donnée les remplace.

## La page, de haut en bas

- **Barre de commande** `FINV›` : la recherche de valeurs, et la date.
- **Barre des places** : huit horloges (New York, Toronto, Londres, Paris, Francfort, Tokyo, Hong Kong, Johannesburg),
  OUVERT/FERMÉ selon les horaires de séance, et la variation de l'indice de chaque place.
- **MON — Moniteur** : dix-huit mini-graphiques (indices, devises, or, Brent, taux US 10 ans, VIX, bitcoin, ether).
  Sparkline SVG du dernier mois, rendue côté serveur ; pointillés = clôture de la veille.
- **MAP — Carte des marchés**, **SEC — Secteurs** (moyenne du jour par secteur américain), **MOV — Mouvements** (six
  plus fortes hausses et baisses parmi toutes les actions chargées).
- **GRP — Graphique** : un instrument du moniteur sur 1M, 6M, 1A ou 5A, avec la moyenne mobile à 50 jours (Altair). Les
  quatre périodes viennent d'un seul historique de cinq ans, gardé 15 minutes. **NWS — Dépêches** à côté.
- **IDX, FX, AFR, CRY** : les quatre tableaux.

## La carte corrigée

- **Plus de tuile sans nom** : `marketmap.js` mesure le texte réel et essaie nom + % + cours, puis libellé court + %,
  puis libellé court seul, de la grande police jusqu'à 9 px. Une tuile trop petite rejoint la tuile « +N » de son groupe
  (liste au survol). Recalcul au redimensionnement.
- **Plus de tuile géante** : surface = capitalisation^0,6. États-Unis groupés par secteur, Monde par région (États-Unis,
  Europe, Asie, Canada, Moyen-Orient, Afrique).

## Ce qui ne change pas

Aucun appel Yahoo de plus, sauf l'historique du grand graphique. Chaque panneau reste un fragment rafraîchi chaque
minute.

## Vérifier

    python -m pytest -q        # 785 réussis

Contrôle navigateur (lanceur factice) : sur les six onglets de la carte, à 1440, 900 et 390 px, aucune tuile vide et
aucun texte qui déborde ; aucun défilement horizontal de la page.
