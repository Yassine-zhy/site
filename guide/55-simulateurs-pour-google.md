# Étape 55 : les simulateurs en pages pour Google

## Pourquoi

« Simulateur crédit immobilier », « calcul intérêts composés », « capacité d'emprunt » : ce sont des recherches
très fréquentes. Les simulateurs de l'appli Streamlit sont invisibles pour Google ; on les publie aussi en pages
statiques qui marchent seules.

## Les pages (`/simulateur/…`)

| Page | Ce qu'elle calcule |
| --- | --- |
| `credit-immobilier.html` | mensualité avec et sans assurance, coût des intérêts et de l'assurance |
| `capacite-emprunt.html` | montant empruntable avec la règle des 35 % (HCSF) |
| `interets-composes.html` | capital final d'une épargne avec versements mensuels |
| `inflation.html` | pouvoir d'achat d'une somme après N années d'inflation |
| `regle-de-72.html` | temps de doublement d'un placement, approché et exact |
| `tous-les-simulateurs.html` | la liste |

Chaque page a un petit calculateur en JavaScript (aucune bibliothèque, aucun script externe), et, pour Google et les
navigateurs sans JavaScript, un exemple chiffré calculé en Python, un tableau, la formule et trois questions
fréquentes (données schema.org `WebApplication` et `FAQPage`).

## Les mêmes calculs partout

Le JavaScript reprend exactement les formules de `core/simulators.py`. Les tests exécutent ses fonctions avec
`node` et comparent au Python, au centime près.

## Vérifier

`/simulateur/credit-immobilier.html` : changer le montant met à jour la mensualité ; avec 200 000 € à 3,5 % sur
20 ans, 1 159,92 € par mois.
