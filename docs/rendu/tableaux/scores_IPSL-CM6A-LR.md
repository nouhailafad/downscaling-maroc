# Scores de validation : IPSL-CM6A-LR

Mesurés sur des années jamais vues par la correction, en moyenne sur quatre découpages. Produit par `scripts/valider.py`.

## `tasmax`

| Méthode | Biais | Distribution | Extrêmes (TXx, TX35) | **Global** | Signal déformé (°C) | Barrières |
|---|:-:|:-:|:-:|:-:|:-:|---|
| interpolation | 0,00 | 0,00 | 0,00 | **0,00** | 0,00 | référence |
| EQM | 0,82 | 0,85 | 0,84 | **0,84** | 0,64 | signal déformé de 0,64 °C, limite 0,30 |
| QDM | 0,83 | 0,85 | 0,83 | **0,84** | 0,00 | OK |
| BCSD | 0,82 | 0,84 | 0,64 | **0,77** | 0,03 | OK |

Règle par défaut : **QDM**. Meilleur score parmi les méthodes acceptées.

## `pr`

| Méthode | Biais | Distribution | Extrêmes (RX1, CDD) | **Global** | Signal déformé (points) | Barrières |
|---|:-:|:-:|:-:|:-:|:-:|---|
| interpolation | 0,00 | 0,00 | 0,00 | **0,00** | 0,00 | référence |
| EQM | 0,52 | 0,59 | 0,49 | **0,54** | 3,03 | OK |
| QDM | 0,57 | 0,64 | 0,47 | **0,56** | 3,27 | OK |
| BCSD | 0,62 | 0,56 | 0,45 | **0,55** | 18,98 | signal déformé de 18,98 points, limite 10,00 |

Règle par défaut : **EQM**. Scores presque égaux : c'est la méthode qui déforme le moins le changement futur.

Compétence : 1 = parfait, 0 = pas mieux que l'interpolation, négatif = pire. Signal déformé : pire cas des quatre futurs.
