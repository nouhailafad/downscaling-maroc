# Étape 7.3 : les six pannes

> Phase 7 · 27 décembre 2026 · Fichiers : `evaluation/pannes.py`, `scripts/pannes.py`, `tests/test_pannes.py`, `src/llm/fournisseur.py`, `src/agents/collecteur.py`, `src/agents/downscaler.py`, `src/config.py`, `config.yaml`

## 1. En une minute

On casse le système exprès, de six façons, et on regarde. Un fichier disparaît, une unité est fausse, le modèle de langage ne répond plus, un calcul déforme le résultat, l'agent invente un nombre, le programme est tué. À chaque fois, le système doit **se réparer** ou **dire ce qui a changé**. Les six pannes sont provoquées sur une **copie** des données.

## 2. Où on est dans le projet

L'étape 4.4 simulait des pannes en mémoire. Ici, elles sont réelles : de vrais fichiers abîmés, un vrai serveur qui refuse, un vrai programme tué. La phase 7 est finie. La phase 8 mesure ce que les agents apportent.

## 3. Les notions à connaître

### Robustesse
- **C'est quoi ?** La capacité à continuer correctement quand quelque chose va mal.
- **Pourquoi ici ?** Un résultat faux et silencieux est plus dangereux qu'un arrêt : personne ne le voit.

### Dégradation contrôlée
- **C'est quoi ?** Le système continue avec moins, et il le dit.
- **Exemple.** Un modèle mondial est inutilisable. Un remplaçant est pris, et le PDF écrit lequel et pourquoi.

### Témoin
- **C'est quoi ?** La même étude, sans panne. On compare tout à elle.
- **Pourquoi ici ?** Sans témoin, on saurait que l'étude se termine, mais pas si ses nombres sont encore les bons.

### Disjoncteur
- **C'est quoi ?** Après plusieurs échecs, on arrête d'insister. Comme à la maison : le courant est coupé, puis remis quand tout va bien.
- **Pourquoi ici ?** Attendre une minute à chaque étape, pour un service en panne, ne sert à rien.

## 4. Les six pannes

| N° | Panne provoquée | Ce que fait le système | Verdict |
|:-:|---|---|---|
| 1 | Un fichier de GFDL-ESM4 est supprimé | MRI-ESM2-0 le remplace, le PDF le dit | signalée |
| 2 | Un fichier d'EC-Earth3 contient des kelvins, mais annonce des °C | Le contrôle qualité le refuse, le modèle est remplacé | signalée |
| 3 | Le service répond toujours « 503, occupé » | Attentes de 5, 15 et 45 s, puis les règles font le travail | réparée |
| 4 | La méthode QDM déforme le futur de 2 °C (limite : 0,30) | QDM est refusée, BCSD la remplace, le PDF le dit | signalée |
| 5 | L'agent écrit « 873 jours », un nombre inventé | Refusé à chaque fois ; l'agent se corrige, ou le code écrit à sa place | réparée |
| 6 | Le programme est tué pendant le Downscaler | Un autre programme reprend, sans refaire le Collecteur | réparée |

### La règle du verdict

| Les nombres | Le PDF | Verdict |
|---|---|---|
| les mêmes que le témoin | | **réparée** |
| différents | dit pourquoi | **signalée** |
| différents | ne dit rien | **échec** |

Cette règle est écrite dans la fonction `conclure`. Elle relit le vrai PDF publié.

## 5. Ce que les pannes ont fait découvrir

C'est la partie la plus utile de l'étape : trois défauts réels, corrigés.

**1. Une attente beaucoup trop longue.** Quand le service était occupé, chaque étape recommençait toutes les attentes : 24 demandes inutiles et 6 min 30 s par étude. Avec le disjoncteur : 9 demandes et 65 s.

```python
attentes, attentes_reseau = (iter(()), iter(())) if self._muet else (iter(ATTENTES_S), iter(ATTENTES_RESEAU_S))
```
Si le service est déjà resté muet, il n'y a plus d'attente : un seul essai par étape. Une réponse suffit pour revenir au fonctionnement normal.

**2. Un changement de méthode silencieux.** Quand QDM était refusée, BCSD la remplaçait. Les nombres changeaient, et le rapport n'attirait pas l'attention dessus. Maintenant : « Température : méthode QDM refusée (…). BCSD est utilisée à la place ».

**3. Un remplacement sans raison.** Le rapport disait quel modèle était remplacé, mais pas pourquoi. Il donne maintenant la raison du contrôle qualité.

## 6. Comment les vraies données sont protégées

1. Le script calcule l'empreinte de `donnees/` : nom, taille et date de chaque fichier.
2. Il copie environ 2,5 Go dans `executions/pannes/donnees/`.
3. La variable d'environnement `COPIE_DONNEES` dit à tout le projet de lire cette copie.
4. Après chaque panne, la copie est remise en état.
5. À la fin, la copie est supprimée et l'empreinte est recalculée. Elle doit être identique.

## 7. Les tests

| Test | Ce qu'il empêche |
|---|---|
| Les vraies données ne changent pas | Une panne qui abîme le projet |
| Des nombres différents sans un mot sont un échec | Un contrôle qui dit toujours oui |
| Une alerte absente du PDF est un échec | Une alerte vue seulement dans la trace |
| Disjoncteur : une seule série d'attentes | Une étude de six minutes pour rien |
| Un nombre inventé n'arrive jamais dans le PDF | Le défaut le plus grave pour un rapport |
| Un programme tué de l'extérieur reprend | Tout recommencer après une coupure |

## 8. Toutes les commandes de l'étape

| Commande | Ce qu'elle fait |
|---|---|
| `python scripts/pannes.py` | Les six pannes, puis `evaluation/resultats/pannes.json` |
| `python scripts/pannes.py 2 6` | Seulement les numéros 2 et 6 |
| `python scripts/verifier_etape.py 7.3` | Tous les contrôles de l'étape |

Aucune de ces commandes n'appelle Gemini.

## 9. Ce qui n'est pas parfait

- Six pannes ne sont pas toutes les pannes possibles.
- Une erreur petite et plausible, par exemple 1 °C de trop dans un fichier, ne serait pas vue par le contrôle qualité.
- Dans la panne 5, le menteur est un programme qui joue le rôle du modèle de langage. L'étape 5.2 a fait l'essai avec le vrai.
- Le remplaçant MRI-ESM2-0 a une valeur impossible hors de nos régions. Le rapport le dit aussi.

## 10. Questions qu'on peut te poser

**Que se passe-t-il si une donnée est fausse ?**
Le contrôle qualité regarde l'unité, les dates, les vides et les valeurs possibles. Un fichier refusé ne peut plus être lu par les agents.

**Pourquoi « signalée » et pas « réparée » pour un modèle remplacé ?**
Parce que les nombres ne sont plus les mêmes. Le système marche, mais le lecteur doit savoir que l'ensemble de modèles a changé.

**Comment le programme sait-il où reprendre ?**
Après chaque étape, l'état est écrit sur le disque, dans un fichier SQLite. On reprend après la dernière étape finie.

**Et si le modèle de langage insiste avec un nombre faux ?**
Après deux corrections, le code écrit la section lui-même, avec les nombres calculés. Le rapport le signale.

## 11. Vérifie que tu as compris

1. À quoi sert le témoin ?
2. Quelle différence entre « réparée » et « signalée » ?
3. Que fait le disjoncteur ?
4. Pourquoi travailler sur une copie ?
5. Quel est le pire résultat possible : un arrêt, ou un nombre faux sans alerte ?

---
**Réponses :** 1. À savoir si les nombres sont encore les bons. 2. Réparée : mêmes nombres. Signalée : nombres différents, et le rapport le dit. 3. Il arrête les attentes inutiles après une série d'échecs. 4. Pour ne jamais abîmer les vraies données. 5. Un nombre faux sans alerte.
