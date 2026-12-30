Mesuré le 2026-12-30, win32. Trois demandes, 3 série(s) avec le modèle de langage gemini-3.5-flash-lite.

### E1 et E2 : quatre façons d'écrire le même rapport

| Mesure | Agents | Pipeline fixe | Un prompt, sans données | Un prompt, avec les résultats |
|---|---|---|---|---|
| Rapports | 9 | 3 | 9 | 9 |
| Demandes bien comprises | 9 sur 9 | 3 sur 3 | sans plan | sans plan |
| Nombres du texte conformes | 564 sur 567 | 196 sur 196 | 37 sur 230 | 1344 sur 1344 |
| dont ambigus | 3 | 0 | 4 | 0 |
| dont absents de nos calculs | 0 | 0 | 189 | 0 |
| Ordre de grandeur compatible avec nos intervalles | 209 sur 209 | 72 sur 72 | 106 sur 117 | 448 sur 448 |
| Noms de zone abîmés | 0 | 0 | 0 | 0 |
| Désaccords entre modèles signalés | 38 sur 38 | 15 sur 15 | 2 sur 3 | 83 sur 86 |
| Phrases trop sûres | 0 | 0 | 0 | 0 |
| Note de relecture, sur 7 | 6,9 | 7,0 | 6,2 | 6,7 |
| Mots par rapport | 511 | 553 | 292 | 833 |
| Réponses du modèle de langage | 9,4 | 0 | 1 | 1 |
| Durée d'un rapport, en secondes | 82 | 10 | non mesuré | non mesuré |

### E1 : les agents décident-ils autrement que la règle ?

| Décision | Comme la règle fixe |
|---|---|
| Cinq modèles climatiques | 3 sur 3 |
| Méthode de correction | 9 sur 9 |
| Nombres du rapport | 9 sur 9 |

### E3 : les six pannes

Le 2026-12-27, win32 : 6 gérées sur 6, dont 3 réparées et 3 signalées dans le PDF.

### E4 : l'exactitude des chiffres

29 rapports différents, relus dans leur PDF et comparés au calcul de référence.

| Où | Nombres conformes |
|---|---|
| Texte | 1811 sur 1814 |
| Tableaux et annexe | 3336 sur 3336 |

Non comparés : 0 rapport(s) sans référence, 7 PDF d'une version plus ancienne.

### E5 : retirer une pièce

| Pièce retirée | Ce qui change |
|---|---|
| Contrôles du texte (gardien et Vérificateur) | 11 sur 27 sections gardent au moins une erreur, 33 erreurs en tout. Avec les contrôles : 0. Remarques de la relecture : 8 |
| Étiquettes : l'agent écrit les nombres | 543 sur 543 nombres conformes, 34 sur 34 désaccords signalés |
| Boucle de méthode | Rien : dans les 16 cas essayés, une méthode passe du premier coup |
| Barrières | 1 sur 16 : la méthode au meilleur score serait une méthode refusée |
| Règle de diversité | Rien avec nos scores : le groupe est le même. Avec un groupe sans modèle très sensible, la température maximale en 2081-2100 sous SSP5-8.5 augmenterait de 4,5 °C au lieu de 4,9 °C, et l'intervalle serait large de 0,7 °C au lieu de 2,4 °C : une incertitude cachée |

Erreurs trouvées dans les premières versions : accord des modèles mal dit 17, zone, période, scénario ou indicateur mal dit 16.
