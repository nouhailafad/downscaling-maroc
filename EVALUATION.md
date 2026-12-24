# EVALUATION : ce qu'on a mesuré

> **DeepAI** ajoute les résultats. Règles : seulement des valeurs **mesurées**, avec la commande et la date. Pas de résultat ? Écrire « non mesuré ». Un mauvais résultat se garde.

## 1. Fiche de chaque étape

DeepAI ajoute une ligne par étape. La colonne « Je sais l'expliquer » est pour **toi**.

| Étape | Critères d'acceptation remplis | Commande | Résultat obtenu | Point faible connu | Je sais l'expliquer |
|---|---|---|---|---|---|
| 0 | oui | `python -m pytest` | 35 réussis | rien n'a tourné sur de vraies données | ☐ |

## 2. Qualité du downscaling (étapes 3.2 et 6.3)

Compétence : 1 = parfait, 0 = pas mieux que l'interpolation.

| Variable | Méthode | Biais | Distribution | Extrêmes | Global | Écart de signal | Barrières |
|---|---|---|---|---|---|---|---|
| `tasmax` | interpolation | 0 | 0 | 0 | 0 | 0 | référence |
| `tasmax` | EQM | | | | | | |
| `tasmax` | QDM | | | | | | |
| `tasmax` | BCSD | | | | | | |
| `pr` | interpolation | 0 | 0 | 0 | 0 | 0 | référence |
| `pr` | EQM | | | | | | |
| `pr` | QDM | | | | | | |
| `pr` | BCSD | | | | | | |

Seuils gelés le : …  Raison : …

## 3. Les agents servent-ils à quelque chose ? (étape 8.1)

| N° | Expérience | Question | Exécutions |
|---|---|---|---|
| E1 | Agents contre pipeline fixe (règles par défaut) | Que gagne-t-on avec un LLM ? | 3 demandes × 2 |
| E2 | Agents contre un seul prompt | Un LLM direct suffisait-il ? | 3 demandes |
| E3 | Six pannes | Le système se répare-t-il ? | 6 |
| E4 | Exactitude des chiffres | Les nombres sont-ils vrais ? | Tous les rapports |
| E5 | Retirer une pièce | À quoi sert chaque pièce ? | 4 versions |

| Mesure | Agents | Pipeline fixe | Prompt unique |
|---|---|---|---|
| Demande bien comprise (sur 3) | | | |
| Exactitude des chiffres | | | |
| Grille du rapport (sur 7) | | | |
| Pannes gérées (sur 6) | | | sans objet |
| Appels LLM moyens | | | 1 |
| Durée, données en cache | | | |

E5, les quatre versions : sans Vérificateur ; sans boucle de méthode ; sans règle de diversité ; sans étiquettes (le LLM écrit les chiffres).

**Honnêteté :** si les agents choisissent la même méthode que la règle fixe, écris-le. L'intérêt est alors dans la compréhension de la demande, l'explication et les pannes.

## 4. Les six pannes (étape 7.3)

| Panne | Attendu | Observé | Trace |
|---|---|---|---|
| Fichier d'un modèle supprimé | Remplaçant, alerte | | |
| Kelvins étiquetés °C | Fichier refusé | | |
| LLM indisponible | Attentes, puis règles par défaut | | |
| Méthode sous les barrières | Autre méthode ou réglage | | |
| Chiffre inventé dans le brouillon | Détecté, réécrit | | |
| Programme tué | Reprise au dernier point | | |

## 5. Coûts techniques

| Mesure | Objectif | Obtenu |
|---|---|---|
| Appels LLM par exécution | ≤ 25, visé 12 | |
| Mémoire maximale | ≤ 3 Go | |
| Durée d'une exécution, cache plein | | |
| Durée d'une exécution, cache vide | | |
