# Scores de validation : EC-Earth3, GFDL-ESM4, MPI-ESM1-2-HR, NorESM2-MM, IPSL-CM6A-LR

Mesurés sur des années jamais vues par la correction, en moyenne sur quatre découpages. Produit par `scripts/valider.py`.

## `tasmax`

| Méthode | Biais | Distribution | Extrêmes (TXx, TX35) | **Global** | Signal déformé (°C) | Barrières |
|---|:-:|:-:|:-:|:-:|:-:|---|
| interpolation | 0,00 | 0,00 | 0,00 | **0,00** | 0,00 | référence |
| EQM | 0,68 | 0,71 | 0,69 | **0,69** | 0,45 | signal déformé de 0,45 °C, limite 0,30 |
| QDM | 0,67 | 0,71 | 0,71 | **0,70** | 0,00 | OK |
| BCSD | 0,68 | 0,70 | 0,45 | **0,62** | 0,03 | OK |

Règle par défaut : **QDM**. Meilleur score parmi les méthodes acceptées.

## `pr`

| Méthode | Biais | Distribution | Extrêmes (RX1, CDD) | **Global** | Signal déformé (points) | Barrières |
|---|:-:|:-:|:-:|:-:|:-:|---|
| interpolation | 0,00 | 0,00 | 0,00 | **0,00** | 0,00 | référence |
| EQM | 0,43 | 0,58 | 0,40 | **0,47** | 8,06 | OK |
| QDM | 0,49 | 0,60 | 0,50 | **0,53** | 4,77 | OK |
| BCSD | 0,52 | 0,52 | 0,43 | **0,49** | 11,30 | signal déformé de 11,30 points, limite 10,00 |

Règle par défaut : **QDM**. Meilleur score parmi les méthodes acceptées.

Compétence : 1 = parfait, 0 = pas mieux que l'interpolation, négatif = pire. Signal déformé : pire cas des quatre futurs.
