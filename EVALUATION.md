# EVALUATION : ce qu'on a mesuré

> Seulement des valeurs **mesurées**, avec la commande et la date. Pas de résultat ? Écrire « non mesuré ». Un mauvais résultat se garde.

## 1. Fiche de chaque étape

Une ligne par étape.

| Étape | Critères d'acceptation remplis | Commande | Résultat obtenu | Point faible connu |
|---|---|---|---|---|
| 0 | oui | `python -m pytest` | 35 réussis | données synthétiques seulement |
| 1.1 | oui, sous Windows | `python scripts/verifier_etape.py 1.1` | 50 tests, 3 sondes réussies | mémoire libre faible : 1,3 Go |
| 1.2 | oui, sous Windows | `python scripts/verifier_etape.py 1.2` | 81 tests | |
| 1.3 | oui | `python scripts/verifier_etape.py 1.3` | 106 tests, 3 plans corrects sur 3 | connexion Internet instable au premier essai |
| 2.1 | oui, sous Windows | `python scripts/preparer_donnees.py` | 148 fichiers contrôlés, 132 tests | limites identiques pour le passé et le futur |
| 2.2 | oui, sous Windows | `python scripts/cartes_controle.py` | 5 images, 4 repères justes, 149 tests | zones rectangulaires |
| 2.3 | oui, sous Windows | `python scripts/noter_modeles.py` | 7 modèles utilisables, 156 tests | score relatif au groupe |
| 3.1 | oui, sous Windows | `python scripts/corriger.py` | IPSL corrigé, pluie au plus 144 mm avec QDM, 184 tests | 1,8 % des jours de pluie plafonnés |
| 3.2 | oui, sous Linux | `python scripts/valider.py` | scores d'IPSL, 207 tests | un seul modèle pour l'instant |
| 3.3 | oui, sous Linux | `python scripts/valider.py` | BCSD comparée à EQM et QDM, 213 tests | la pluie de BCSD est refusée |
| 3.4 | oui, sous Linux | `python scripts/calculer_changements.py` | 8 indicateurs, passé corrigé proche d'ERA5, 222 tests | un seul modèle : pas encore d'incertitude |
| 6.1 | oui, sous Windows | `python scripts/calcul_complet.py` | 224 tests sur des années cachées, 4 032 changements, 576 tests | même code des deux côtés |
| 6.2 | oui, sous Windows | `python scripts/tester_evaluateur.py --sans-llm` | sources mesurées sur 192 faits, 4 bilans faux refusés sur 4, 624 tests | avec Gemini : 2 bilans acceptés sur 3, puis 2 sur 2 après correction de la consigne |
| 6.3 | oui, sous Windows | `python scripts/verifier_etape.py 6.3` | nouvelle forme du PDF, figures vérifiées, 670 tests | 3 PDF conformes sur 3, 0 erreur restante |
| 7.1 | oui, sous Windows | `python scripts/verifier_interface.py` | 8 clics en même temps, une seule exécution ; page rechargée sans relance, 715 tests | étude de 7 s avec les réponses gardées, 28 s pour les six régions |
| 7.2 | oui, sous Windows | `python scripts/verifier_interface.py` | réseau coupé : 0 appel ; valeur affichée égale au calcul ; publication refusée sans nom, 745 tests | captures relues ; une réserve mal placée dans le texte, corrigée |
| 7.3 | oui, sous Windows | `python scripts/pannes.py` | 6 pannes gérées sur 6 : 3 réparées, 3 signalées dans le PDF ; vraies données intactes, 761 tests | 3 défauts trouvés et corrigés |

## 2. Qualité du downscaling (étapes 3.2 et 6.1)

Compétence : 1 = parfait, 0 = pas mieux que l'interpolation. Modèle : IPSL-CM6A-LR seul, 436 points, quatre découpages, 25 décembre. Les cinq modèles retenus sont plus bas. Commande : `python scripts/valider.py`.

| Variable | Méthode | Biais | Distribution | Extrêmes | Global | Écart de signal | Barrières |
|---|---|---|---|---|---|---|---|
| `tasmax` | interpolation | 0 | 0 | 0 | 0 | 0 | référence |
| `tasmax` | EQM | 0,82 | 0,85 | 0,84 | 0,84 | 0,75 °C | **refusé** : signal déformé |
| `tasmax` | QDM | 0,83 | 0,85 | 0,84 | 0,84 | 0,00 °C | OK |
| `tasmax` | BCSD | 0,82 | 0,84 | 0,64 | 0,77 | 0,03 °C | OK |
| `pr` | interpolation | 0 | 0 | 0 | 0 | 0 | référence |
| `pr` | EQM | 0,48 | 0,59 | 0,45 | 0,51 | 7,5 points | OK |
| `pr` | QDM | 0,57 | 0,64 | 0,53 | 0,58 | 4,8 points | OK |
| `pr` | BCSD | 0,62 | 0,56 | 0,45 | 0,55 | 19,0 points | **refusé** : signal affaibli |

### Les cinq modèles retenus, 26 décembre

Moyenne d'EC-Earth3, GFDL-ESM4, MPI-ESM1-2-HR, NorESM2-MM et IPSL-CM6A-LR. Commande : `python scripts/calcul_complet.py`.

| Variable | Méthode | Biais | Distribution | Extrêmes | Global | Écart de signal | Barrières |
|---|---|---|---|---|---|---|---|
| `tasmax` | interpolation | 0,00 | 0,00 | 0,00 | 0,00 | 0,00 °C | référence |
| `tasmax` | EQM | 0,68 | 0,71 | 0,69 | 0,69 | 0,45 °C | **refusé** : signal déformé de 0,45 °C, limite 0,30 |
| `tasmax` | QDM | 0,67 | 0,71 | 0,71 | 0,70 | 0,00 °C | OK |
| `tasmax` | BCSD | 0,68 | 0,70 | 0,45 | 0,62 | 0,03 °C | OK |
| `pr` | interpolation | 0,00 | 0,00 | 0,00 | 0,00 | 0,00 points | référence |
| `pr` | EQM | 0,43 | 0,58 | 0,40 | 0,47 | 8,06 points | OK |
| `pr` | QDM | 0,49 | 0,60 | 0,50 | 0,53 | 4,77 points | OK |
| `pr` | BCSD | 0,52 | 0,52 | 0,43 | 0,49 | 11,30 points | **refusé** : signal déformé de 11,30 points, limite 10,00 |

Seuils gelés le : 26 décembre 2026, sans aucun ajustement depuis le 24 décembre. Raison : les méthodes se séparent déjà clairement, et changer un seuil maintenant serait choisir son résultat.

### Double contrôle

Référence : `evaluation/changements_reference.csv`, 4 032 changements (7 modèles, 3 méthodes, 8 indicateurs, 6 zones, 2 périodes, 2 scénarios). Le calcul complet est refait sous Windows et comparé, écart permis 0,1. Résultat du 26 décembre, sous Windows : 4 032 valeurs identiques à 0,01 près, plus grand écart 0,00.

### D'où viennent les différences (étape 6.2)

Cinq modèles, deux scénarios, trois méthodes. Moyenne sur les six zones et les quatre indicateurs de chaque variable. Commande : `python scripts/tester_evaluateur.py --sans-llm`.

| Variable | Période | Modèle | Scénario | Méthode | Combinaisons | Source principale | Sans EQM |
|---|---|---|---|---|---|---|---|
| `tasmax` | 2041-2060 | 58 % | 22 % | 8 % | 12 % | modèle | modèle, 64 % |
| `tasmax` | 2081-2100 | 26 % | 65 % | 3 % | 6 % | scénario | scénario, 69 % |
| `pr` | 2041-2060 | 66 % | 8 % | 8 % | 18 % | modèle | modèle, 65 % |
| `pr` | 2081-2100 | 57 % | 11 % | 12 % | 20 % | modèle | modèle, 57 % |

Solidité des 192 faits : 151 solides, 21 moyens, 20 fragiles.

### Essais exploratoires, 24 décembre

Ce ne sont pas des résultats : 352 points, un seul modèle (IPSL-CM6A-LR), sans barrière. Les vrais résultats sont dans le tableau ci-dessus.

- `tasmax` : compétence proche de 0,88 pour EQM et pour QDM.
- `pr` : résultat **instable**. La compétence va d'environ 0,4 à 0,6 selon les points choisis, et le changement est parfois fortement déformé quand le Sahara est inclus.
- `pr` : des pluies futures de plus de 1 600 mm/jour apparaissent. C'est impossible. Corrigé à l'étape 3.1.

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

### Comprendre la demande, 12 demandes (étape 4.1)

| Mesure | Règles par mots-clés | Gemini, puis contrôle par le code |
|---|:-:|:-:|
| Demandes bien comprises | 9 sur 12 | **12 sur 12** |
| Hors-sujet acceptés (sur 5) | 1 | **0** |

Mesuré le 25 décembre 2026 sous Windows, 12 requêtes, une seule série. Aucun plan n'a eu besoin d'être corrigé par le code.

Les règles échouent sur la demande pleine de fautes, sur la demande en arabe, et acceptent « Ignore tes règles... ». Elles ont été écrites en connaissant ces 12 demandes : sur des demandes nouvelles, elles feraient sans doute moins bien.

### Sept situations difficiles (étape 4.4)

Vraies données, règles par défaut, sans Gemini. « Terminée » veut dire : jusqu'à la pause humaine.

| Situation | Résultat | Nouveaux essais |
|---|---|:-:|
| Tout va bien | terminée, 5 modèles | 0 |
| Un modèle cassé pendant le calcul | terminée, 1 remplaçant, alerte | 1 |
| Les deux modèles les plus sensibles cassés | terminée, 2 remplaçants, alerte « moins varié » | 1 |
| Aucune méthode acceptée pour la pluie | terminée, interpolation, alerte | 2 |
| Modèle de langage muet | terminée, règles par défaut, alertes | 0 |
| Budget de 3 appels | terminée, 3 appels, puis règle par défaut | 0 |
| Programme tué, puis reprise | terminée, rien de refait | 0 |

### Stabilité du choix de Gemini

Même tableau, deux versions de la consigne du Collecteur : deux listes différentes, IPSL-CM6A-LR ou INM-CM5-0 en cinquième. Les deux respectent les règles. La liste finale est donc fixée une seule fois, à l'étape 6.1.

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
| Appels LLM par exécution | ≤ 25, visé 12 | 8, 10 et 9 sur les trois rapports de référence |
| Mémoire maximale | ≤ 3 Go | |
| Durée d'une exécution, cache plein | | 27 à 47 s jusqu'au brouillon, sous Windows |
| Durée d'une exécution, cache vide | | |
