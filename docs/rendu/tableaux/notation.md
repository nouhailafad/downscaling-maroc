# Notation des modèles mondiaux sur 1981-2014

Comparaison avec ERA5 sur les points de terre des six zones, avant toute correction. Produit par `scripts/noter_modeles.py`.

| Modèle | Statut | Score | Rang `tasmax` | Rang `pr` | Cycle `tasmax` (°C) | Carte `tasmax` | Tendance (°C/décennie) | Cycle `pr` (mm/jour) | Carte `pr` | Biais `tasmax` (°C) | Biais `pr` (%) |
|---|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| EC-Earth3 | ok | 0,88 | 1 | 1 | 0,95 | 0,90 | 0,66 | 0,28 | 0,90 | +0,0 | −29 |
| GFDL-ESM4 | ok | 0,84 | 2 | 2 | 1,20 | 0,88 | 0,38 | 0,26 | 0,87 | −0,6 | −11 |
| MRI-ESM2-0 | suspect | 0,68 | 4 | 3 | 1,71 | 0,87 | 0,28 | 0,31 | 0,87 | +1,8 | −5 |
| MPI-ESM1-2-HR | ok | 0,52 | 5 | 5 | 1,14 | 0,84 | 0,19 | 0,38 | 0,85 | −0,3 | −37 |
| NorESM2-MM | ok | 0,46 | 3 | 6 | 1,31 | 0,87 | 0,11 | 0,47 | 0,85 | +0,8 | −31 |
| IPSL-CM6A-LR | ok | 0,34 | 6 | 7 | 2,45 | 0,87 | 0,32 | 0,39 | 0,77 | −2,6 | −14 |
| MIROC6 | casse | 0,30 | 8 | 4 | 7,01 | 0,49 | 0,41 | 0,33 | 0,81 | +6,5 | −1 |
| INM-CM5-0 | ok | 0,19 | 7 | 8 | 2,72 | 0,83 | 0,35 | 0,39 | 0,77 | +2,1 | −24 |

Tendance d'ERA5 : 0,35 °C par décennie. Cycle : écart absolu moyen sur 12 mois. Carte : corrélation spatiale de la moyenne annuelle.

Le score est relatif : 1 veut dire « le meilleur de ce groupe », pas « parfait ». Un bon score sur le passé ne garantit pas un bon futur.
