# PROJECT_SPEC : ce que le projet doit faire

## 1. Objectif
L'utilisateur écrit une demande en français. Le système produit un **rapport PDF en français** sur l'évolution de la chaleur et de la pluie au Maroc, avec un niveau de confiance pour chaque résultat, puis attend l'approbation d'un humain.

Exemple : « Comment vont évoluer les canicules à Agadir vers 2050 ? »

## 2. Périmètre

| Élément | Valeur |
|---|---|
| Catalogue | Projet n° 17, « Agent de modélisation climatique régionale par downscaling » |
| Zone | Maroc entier et 6 sous-zones (`config.yaml`) |
| Variables | `tasmax` (température maximale du jour), `pr` (pluie du jour) |
| Passé | 1981–2014 |
| Futurs | 2041–2060 et 2081–2100 |
| Scénarios | SSP2-4.5 (émissions moyennes), SSP5-8.5 (émissions très fortes) |
| Modèles mondiaux | 8 candidats CMIP6, 5 retenus par l'agent Collecteur |
| Référence | ERA5, grille de 0,25° (environ 28 km) |
| Méthodes | Interpolation (base de comparaison), EQM, QDM, BCSD |
| Indicateurs | `TXmoy`, `TXx`, `TX35`, `VCJ`, `PRtot`, `R1`, `CDD`, `RX1` |

**Hors périmètre, à dire clairement :** prévision météo, autres pays, stations de mesure, variabilité interne, apprentissage profond, conseils politiques ou agricoles, dimensionnement d'ouvrages.

## 3. Règle centrale
> **Le code calcule, le LLM décide et explique.**

| Tâche | Code | LLM |
|---|:-:|:-:|
| Comprendre la demande | | ✔ |
| Calculer un biais, un quantile, une variance | ✔ | |
| Proposer 5 modèles, choisir une méthode, avec une raison | | ✔ |
| Refuser un choix qui casse une règle | ✔ | |
| Écrire les phrases | | ✔ |
| Mettre les valeurs dans les phrases et les vérifier | ✔ | |

Le Rédacteur écrit `{{F012}}` à la place d'un chiffre. Le code remplace cette étiquette par la valeur du fait n° 12.

## 4. Les six agents

| Agent | Décide | Rend | Règle par défaut, sans LLM |
|---|---|---|---|
| Superviseur | Le plan ; la réaction à un cas imprévu | `Plan` | Maroc entier, 2 variables, tout le reste |
| Collecteur-Modèles-Globaux | 5 modèles et 2 remplaçants | `SelectionModeles` | Meilleurs scores qui respectent les règles |
| Downscaler-Statistique | La méthode principale par variable | `ChoixMethode` | Meilleur score parmi les méthodes acceptées |
| Évaluateur-Incertitude | Messages solides et fragiles | `BilanIncertitude` | Source calculée, phrases types |
| Rédacteur-Rapport | Les phrases | Sections avec étiquettes | Rapport à trous |
| Vérificateur | La clarté du texte | `RapportVerification` | Contrôles par code seulement |

Détails, contrats et graphe : `docs/ARCHITECTURE.md`.

## 5. Trois niveaux

| Niveau | Contenu | Étapes |
|---|---|---|
| **Socle**, obligatoire | IPSL-CM6A-LR, `tasmax`, SSP5-8.5, 2081–2100, interpolation, EQM et QDM, 6 agents, PDF, approbation | 1.1 à 5.3 |
| **Cible** | 5 modèles, 2 variables, 2 scénarios, 2 périodes, 4 méthodes, incertitude, interface | 6.1 à 7.3 |
| **Bonus** | Expériences complètes, serveur MCP | 8.1, 8.2 |

Les étapes 9.1 et 9.2 (dépôt propre, rapport, diapositives) sont **obligatoires** dans tous les cas.

**Si le temps manque, dans cet ordre :** serveur MCP, expérience E5, passer à 3 modèles, BCSD (l'écart au catalogue est alors expliqué dans le rapport).

## 6. Critères de réussite

| Critère | Seuil |
|---|---|
| Une demande produit un PDF sans aide technique | 3 fois de suite |
| Chiffres du rapport conformes aux résultats | 100 % |
| La meilleure méthode fait mieux que l'interpolation | Pour les deux variables |
| La méthode retenue garde le changement futur | Écart ≤ 0,3 °C ou ≤ 10 points |
| Pannes injectées réparées ou signalées | 6 sur 6 |
| Appels au LLM par exécution | ≤ 25, objectif 12 |
| Mémoire maximale | ≤ 3 Go |

## 7. Limites à écrire dans chaque rapport
- ERA5 est une réanalyse, pas des mesures de stations.
- La correction suppose que les erreurs des modèles restent les mêmes dans le futur.
- Un seul membre par modèle : la variabilité naturelle n'est pas mesurée.
- La grille de 0,25° ne crée pas de détail réel : les modèles ont des cases d'environ 80 à 250 km.
- L'intervalle affiché décrit l'ensemble des simulations. Ce n'est pas une probabilité.
- Ce sont des tendances sur vingt ans, pas des prévisions.
