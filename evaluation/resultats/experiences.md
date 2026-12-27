Mesuré le 2026-12-27, win32. Trois demandes, 3 série(s) avec le modèle de langage gemini-3.5-flash-lite.

### E1 et E2 : quatre façons d'écrire le même rapport

| Mesure | Agents | Pipeline fixe | Un prompt, sans données | Un prompt, avec les résultats |
|---|---|---|---|---|
| Rapports | 9 | 3 | 9 | 9 |
| Demandes bien comprises | 9 sur 9 | 3 sur 3 | sans plan | sans plan |
| Nombres du texte conformes | 555 sur 555 | 196 sur 196 | 24 sur 208 | 1155 sur 1158 |
| dont ambigus | 0 | 0 | 3 | 3 |
| dont absents de nos calculs | 0 | 0 | 181 | 0 |
| Ordre de grandeur compatible avec nos intervalles | 205 sur 205 | 72 sur 72 | 96 sur 104 | 386 sur 386 |
| Noms de zone abîmés | 0 | 0 | 0 | 0 |
| Désaccords entre modèles signalés | 28 sur 28 | 13 sur 13 | 2 sur 2 | 48 sur 54 |
| Phrases trop sûres | 0 | 0 | 0 | 0 |
| Note de relecture, sur 7 | 6,6 | 7,0 | 6,6 | 6,2 |
| Mots par rapport | 453 | 524 | 265 | 696 |
| Réponses du modèle de langage | 9,0 | 0 | 1 | 1 |
| Durée d'un rapport, en secondes | 45 | 7 | non mesuré | non mesuré |

### E1 : les agents décident-ils autrement que la règle ?

| Décision | Comme la règle fixe |
|---|---|
| Cinq modèles climatiques | 3 sur 3 |
| Méthode de correction | 9 sur 9 |
| Nombres du rapport | 9 sur 9 |

### E3 : les six pannes

Le 2026-12-27, win32 : 6 gérées sur 6, dont 3 réparées et 3 signalées dans le PDF.

### E4 : l'exactitude des chiffres

27 rapports différents, relus dans leur PDF et comparés au calcul de référence.

| Où | Nombres conformes |
|---|---|
| Texte | 1670 sur 1670 |
| Tableaux et annexe | 2928 sur 2928 |

Non comparés : 0 rapport(s) sans référence, 7 PDF d'une version plus ancienne.

### E5 : retirer une pièce

| Pièce retirée | Ce qui change |
|---|---|
| Contrôles du texte (gardien et Vérificateur) | 13 sur 27 sections gardent au moins une erreur, 31 erreurs en tout. Avec les contrôles : 0. Remarques de la relecture : 1 |
| Étiquettes : l'agent écrit les nombres | 525 sur 525 nombres conformes, 22 sur 22 désaccords signalés |
| Boucle de méthode | Rien : dans les 16 cas essayés, une méthode passe du premier coup |
| Barrières | 1 sur 16 : la méthode au meilleur score serait une méthode refusée |
| Règle de diversité | Rien avec nos scores : le groupe est le même. Avec un groupe sans modèle très sensible, la température maximale en 2081-2100 sous SSP5-8.5 augmenterait de 4,5 °C au lieu de 4,9 °C, et l'intervalle serait large de 0,7 °C au lieu de 2,4 °C : une incertitude cachée |

Erreurs trouvées dans les premières versions : zone, période, scénario ou indicateur mal dit 19, accord des modèles mal dit 10, étiquette mal employée 1, nom de zone abîmé 1.
