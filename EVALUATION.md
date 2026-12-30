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
| 8.1 | oui, sous Windows | `python scripts/experiences.py` | 3 séries, 163 requêtes ; 1670 nombres conformes sur 1670 dans 27 rapports, 830 tests | trois demandes seulement ; un nom de zone abîmé, corrigé |
| 8.2 | oui, sous Windows | `python scripts/verifier_etape.py 8.2` | aucune clé dans 29 commits ; démonstration rejouée sans clé ni données dans une copie neuve, 843 tests | sans clé, une question nouvelle est écrite par les règles |
| 9.1 | oui, sous Windows | `python scripts/verifier_etape.py 9.1` | quatre périodes : 8 064 changements, les 4 032 anciens identiques ; 2 PDF conformes sur 2, 882 tests | les expériences de l'étape 8.1 datent de la version à deux périodes |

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

### Quatre périodes au lieu de deux (étape 9.1), 30 décembre

2021-2040 et 2061-2080 sont ajoutées : 8 064 changements. Les 4 032 changements des deux anciennes périodes sont **exactement** les mêmes : 0 différence. Le calcul refait sous Windows donne les mêmes 8 064 valeurs à 0,01 près, plus grand écart 0,00.

La barrière du signal garde le pire de tous les futurs. Avec huit futurs au lieu de quatre, elle bouge un peu pour la pluie, et les méthodes retenues restent les mêmes : QDM pour les deux variables.

| Variable | Méthode | Écart de signal, 4 futurs | Écart de signal, 8 futurs | Barrière |
|---|---|---|---|---|
| `tasmax` | EQM | 0,45 °C | 0,45 °C | **refusé** |
| `tasmax` | QDM | 0,00 °C | 0,00 °C | OK |
| `tasmax` | BCSD | 0,03 °C | 0,03 °C | OK |
| `pr` | EQM | 8,06 points | 8,13 points | OK |
| `pr` | QDM | 4,77 points | 4,77 points | OK |
| `pr` | BCSD | 11,30 points | 11,74 points | **refusé** |

Température maximale moyenne, médiane des cinq modèles, la plus petite et la plus grande des six zones :

| Scénario | 2021-2040 | 2041-2060 | 2061-2080 | 2081-2100 |
|---|---|---|---|---|
| SSP2-4.5 | +0,9 à +1,6 °C | +1,6 à +2,4 °C | +2,0 à +2,7 °C | +2,3 à +3,1 °C |
| SSP5-8.5 | +1,0 à +1,4 °C | +1,8 à +2,6 °C | +2,8 à +4,0 °C | +4,4 à +5,6 °C |

Avant 2040, les deux scénarios donnent presque la même chaleur. Ils se séparent surtout après 2060.

### D'où viennent les différences (étape 6.2)

Cinq modèles, deux scénarios, trois méthodes. Moyenne sur les six zones et les quatre indicateurs de chaque variable. Commande : `python scripts/tester_evaluateur.py --sans-llm`.

| Variable | Période | Modèle | Scénario | Méthode | Combinaisons | Source principale | Sans EQM |
|---|---|---|---|---|---|---|---|
| `tasmax` | 2041-2060 | 58 % | 22 % | 8 % | 12 % | modèle | modèle, 64 % |
| `tasmax` | 2081-2100 | 26 % | 65 % | 3 % | 6 % | scénario | scénario, 69 % |
| `pr` | 2041-2060 | 66 % | 8 % | 8 % | 18 % | modèle | modèle, 65 % |
| `pr` | 2081-2100 | 57 % | 11 % | 12 % | 20 % | modèle | modèle, 57 % |

Solidité des 192 faits : 151 solides, 21 moyens, 20 fragiles.

Ajout du 30 décembre, les deux nouvelles périodes :

| Variable | Période | Modèle | Scénario | Méthode | Combinaisons | Source principale | Sans EQM |
|---|---|---|---|---|---|---|---|
| `tasmax` | 2021-2040 | 74 % | 2 % | 8 % | 16 % | modèle | modèle, 84 % |
| `tasmax` | 2061-2080 | 44 % | 43 % | 7 % | 6 % | modèle et scénario, presque égaux | presque égaux, 48 % et 48 % |
| `pr` | 2021-2040 | 52 % | 6 % | 8 % | 34 % | modèle | modèle, 51 % |
| `pr` | 2061-2080 | 69 % | 7 % | 9 % | 15 % | modèle | modèle, 67 % |

Pour la chaleur, le poids du scénario passe de 2 % en 2021-2040 à 65 % en 2081-2100. Solidité des 384 faits : 290 solides, 52 moyens, 42 fragiles. La période la plus proche a le plus de faits non solides (33 sur 96) : le changement y est encore petit.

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

E2 a deux versions : un prompt sans données, puis un prompt avec les bons résultats déjà calculés. E5 retire : les contrôles du texte, la boucle de méthode, la règle de diversité, les étiquettes.

### Résultats, 27 décembre 2026, sous Windows

> Mesurés avec la version 1.0, qui avait deux périodes : 2041-2060 et 2081-2100.

Trois demandes, trois séries, 163 requêtes, 14 minutes, `gemini-3.5-flash-lite`.

| Mesure | Agents | Pipeline fixe | Un prompt, sans données | Un prompt, avec les résultats |
|---|---|---|---|---|
| Rapports | 9 | 3 | 9 | 9 |
| Demandes bien comprises | 9 sur 9 | 3 sur 3 | sans plan | sans plan |
| Nombres conformes | 555 sur 555 | 196 sur 196 | 24 sur 208 | 1155 sur 1158 |
| dont ambigus | 0 | 0 | 3 | 3 |
| dont absents de nos calculs | 0 | 0 | 181 | 0 |
| Ordre de grandeur compatible | 205 sur 205 | 72 sur 72 | 96 sur 104 | 386 sur 386 |
| Noms de zone abîmés | 1 | 0 | 0 | 0 |
| Désaccords entre modèles signalés | 28 sur 28 | 13 sur 13 | 2 sur 2 | 48 sur 54 |
| Note de relecture, sur 7 | 6,9 | 7,0 | 6,6 | 6,2 |
| Mots par rapport | 453 | 524 | 265 | 696 |
| Réponses du modèle de langage | 8,9 | 0 | 1 | 1 |
| Durée, en secondes | 45 | 9 | non mesuré | non mesuré |

| Décision | Comme la règle fixe |
|---|---|
| Cinq modèles climatiques | 3 sur 3 |
| Méthode de correction | 9 sur 9 |
| Nombres du rapport | 9 sur 9 |

E4 : 27 rapports différents relus dans leur PDF. Texte : 1670 nombres conformes sur 1670. Tableaux et annexe : 2928 sur 2928. Sept PDF d'une version plus ancienne n'ont pas été comparés.

E5 : dans la première version de l'agent, 12 sections sur 27 avaient au moins une erreur, 30 en tout. Après les contrôles : 0. Sans étiquettes, l'agent a recopié 525 nombres justes sur 525.

### Ce que ces résultats disent

1. **Les agents ne décident pas mieux que la règle.** Mêmes modèles, même méthode, mêmes nombres. Une règle simple suffit pour ces choix.
2. **Un seul prompt sans données ne suffit pas.** Ses ordres de grandeur sont souvent bons (96 sur 104), mais presque aucun nombre ne se retrouve dans un calcul, et rien ne le dit au lecteur.
3. **Un seul prompt avec les bons résultats recopie bien les nombres.** Aucun nombre faux, 3 dans une phrase ambiguë. C'est le résultat le plus gênant pour le projet. Il oublie 6 désaccords entre modèles sur 54, et dépasse la longueur demandée. Ces résultats, il a d'abord fallu les calculer.
4. **Les étiquettes n'ont évité aucune erreur ici.** Elles donnent une garantie, pas un gain mesuré.
5. **Les contrôles du texte servent.** Après l'ajout du contrôle des noms, 31 erreurs trouvées dans 13 premières versions sur 27 : zone, période, scénario ou indicateur mal dit (19), accord des modèles mal dit (10), étiquette mal employée (1), nom de zone abîmé (1). Il en reste 0 à la fin.
6. **L'apport des agents est ailleurs** : comprendre une demande libre (12 sur 12 contre 9 sur 12 pour les règles, voir plus bas), dire les désaccords, corriger leur texte.

### Un défaut trouvé par l'expérience

Dans un rapport des agents sur neuf, la zone s'appelait « Casablanca-Trader ». Les nombres étaient justes, donc aucun contrôle ne l'a vu. Le gardien refuse maintenant un nom de zone abîmé. Le tableau garde ce défaut : il a bien eu lieu. Au second passage, avec les réponses gardées : 0 nom abîmé, et les mêmes comptes de nombres et de désaccords. Le code remplace aussi « en 2081-2100, puis en 2041-2060 », qui racontait le temps à l'envers.

### Limites de cette mesure

- Trois demandes et un seul modèle de langage. On compte, on ne généralise pas.
- Les textes ont été relus à la main. Le premier contrôle était injuste avec les prompts uniques : il ne comprenait pas « respectivement », et cherchait les désaccords une seule phrase plus loin. Il a été corrigé, puis appliqué de nouveau à tous les textes. Avant : 1153 sur 1158 et 25 sur 54.
- La note de relecture ne permet pas de classer les systèmes. Elle vient du même modèle de langage, et elle varie : au second passage, trois textes au plus avaient changé, de quelques mots, et la note des agents est passée de 6,9 à 6,6, comme le prompt sans données.

### L'instrument de mesure

`evaluation/exactitude.py` lit un texte fini et compare chaque nombre à `evaluation/changements_reference.csv`. Il ne regarde pas les étiquettes des agents. Essai de l'instrument : 12 textes justes entièrement conformes ; chaque valeur décalée de la plus petite erreur visible (0,2 °C, ou 1 jour, 1 %, 1 mm) : 283 repérées sur 284.

Limites : un nombre arrondi à l'entier, comme « 2 à 3 °C », peut être conforme par hasard. « Compatible » veut dire que la valeur écrite touche notre intervalle, ce qui est peu exigeant quand il est large. Les deux sont à l'avantage du prompt sans données.

### Ce qui se mesure sans modèle de langage, 27 décembre

| Pièce retirée | Résultat |
|---|---|
| Boucle de méthode | Rien ne change : dans les 16 cas essayés (7 modèles seuls et le groupe, deux variables), une méthode passe du premier coup |
| Barrières | 1 cas sur 16 : EQM aurait le meilleur score pour NorESM2-MM, mais déforme le réchauffement de 1,28 °C |
| Règle de diversité | Le groupe choisi est le même : les cinq meilleurs scores, parmi les modèles acceptés, sont déjà variés |

La diversité compte quand même. Avec le seul groupe sans modèle très sensible, la température maximale en 2081-2100 sous SSP5-8.5 augmenterait de 4,5 °C au lieu de 4,9 °C, et l'intervalle serait de 0,7 °C au lieu de 2,4 °C : l'incertitude serait cachée.

### Comprendre la demande, 12 demandes (étape 4.1)

> Le jeu a 15 demandes depuis l'étape 9.1. Mesuré le 30 décembre 2026 sous Windows, une seule série : Gemini puis contrôle par le code, **15 sur 15**, aucun hors-sujet accepté, aucun plan corrigé par le code. Règles par mots-clés : 12 sur 15, et 1 hors-sujet accepté. Le tableau ci-dessous est celui des 12 premières demandes.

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

| Panne | Attendu | Observé | Verdict |
|---|---|---|---|
| Fichier d'un modèle supprimé | Remplaçant, alerte | GFDL-ESM4 remplacé par MRI-ESM2-0, dit dans le PDF | signalée |
| Kelvins étiquetés °C | Fichier refusé | Moyenne de 300 repérée, EC-Earth3 remplacé, dit dans le PDF | signalée |
| LLM indisponible | Attentes, puis règles par défaut | 9 demandes, 69 s, puis les règles ; mêmes nombres | réparée |
| Méthode sous les barrières | Autre méthode ou réglage | QDM refusée, BCSD à la place, dit dans le PDF | signalée |
| Chiffre inventé dans le brouillon | Détecté, réécrit | « 873 jours » refusé à chaque fois, absent du PDF | réparée |
| Programme tué | Reprise au dernier point | Un autre programme reprend, le Collecteur n'est pas refait | réparée |

Détails et trace : `python scripts/pannes.py`.

## 5. Coûts techniques

| Mesure | Objectif | Obtenu |
|---|---|---|
| Appels LLM par exécution | ≤ 25, visé 12 | 8, 10 et 9 sur les trois rapports de référence |
| Mémoire maximale | ≤ 3 Go | |
| Durée d'une exécution, cache plein | | 27 à 47 s jusqu'au brouillon, sous Windows |
| Durée d'une exécution, cache vide | | |
