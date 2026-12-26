# Étape 6.2 : l'incertitude et l'agent Évaluateur

> Phase 6 · 26 décembre 2026 · Fichiers : `src/science/incertitude.py`, `src/agents/evaluateur.py`, `src/rapport/faits.py`, `scripts/tester_evaluateur.py`

## 1. En une minute

Les modèles ne donnent pas tous le même futur. Cette étape répond à deux questions : **d'où viennent ces différences**, et **quels résultats peut-on croire**. Le code fait les calculs. L'agent Évaluateur choisit les messages utiles et les explique avec des mots simples.

## 2. Où on est dans le projet

```text
Downscaler ─► FAITS (code) ─► agent ÉVALUATEUR ─► Rédacteur ─► Vérificateur
              15 valeurs       4 messages solides
              4 sources        3 messages fragiles
```

L'ordre a changé : les faits sont calculés **avant** l'Évaluateur, car il doit les lire.

## 3. Les notions à connaître

### Variance
Un nombre qui dit si des valeurs sont dispersées. Valeurs 4, 4, 4 : variance 0. Valeurs 1, 4, 7 : variance grande.

### Parts de variance
On partage la dispersion entre plusieurs causes. Exemple avec 8 nombres : 2 modèles, 2 scénarios, 2 méthodes.

| | Scénario moyen, méthodes 1 et 2 | Scénario fort, méthodes 1 et 2 | Moyenne |
|---|---|---|:-:|
| Modèle A | 1,5 et 1,5 | 2,5 et 2,5 | **2** |
| Modèle B | 3,5 et 3,5 | 4,5 et 4,5 | **4** |
| Moyenne | **2,5** | **3,5** | 3 |

- Les moyennes des modèles sont 2 et 4 : écart à la moyenne 1, donc 1² = 1.
- Les moyennes des scénarios sont 2,5 et 3,5 : écart 0,5, donc 0,25.
- Les méthodes donnent la même moyenne : 0.
- Total : 1,25. Modèle : 1 ÷ 1,25 = **80 %**. Scénario : 0,25 ÷ 1,25 = **20 %**.

Le choix du modèle explique donc 80 % des différences. Un test du projet refait cet exemple.

### Combinaisons
Ce qui reste. Exemple : un modèle réagit beaucoup au scénario fort, un autre presque pas.

### Intervalle
Avant : 5 valeurs, une par modèle. Maintenant : **15 valeurs**, 5 modèles × 3 méthodes. On garde du 10ᵉ au 90ᵉ centile.

### Accord, solide et fragile

| Condition | Étiquette |
|---|---|
| 4 modèles sur 5 dans le même sens, et l'intervalle a un seul signe | solide |
| 4 modèles sur 5 dans le même sens, mais l'intervalle contient zéro | moyen |
| 3 modèles sur 5 | fragile |

Avec 3 ou 4 modèles seulement, il faut qu'ils soient **tous** d'accord.

## 4. Les résultats

Moyenne des six zones et des huit indicateurs :

| Variable | Période | Modèle | Scénario | Méthode | Combinaisons |
|---|---|:-:|:-:|:-:|:-:|
| Température | 2041-2060 | **58 %** | 22 % | 8 % | 12 % |
| Température | 2081-2100 | 26 % | **65 %** | 3 % | 6 % |
| Pluie | 2041-2060 | **66 %** | 8 % | 8 % | 18 % |
| Pluie | 2081-2100 | **57 %** | 11 % | 12 % | 20 % |

- **Température en fin de siècle :** le scénario compte le plus. Le futur dépend surtout des émissions.
- **Pluie :** les modèles ne sont pas d'accord entre eux. Même avec un scénario connu, la pluie reste difficile.
- **Méthode :** une petite part. Sans EQM, l'ordre ne change pas.

Sur 192 faits : 151 solides, 21 moyens, 20 fragiles.

## 5. Ce qui a été fait

| Élément | Rôle |
|---|---|
| `parts_de_variance` | Le calcul des quatre parts |
| `bilan_des_parts` | Une ligne par variable et par période, avec et sans EQM |
| `changements_par_zone` | De petits fichiers de résultats : une question reste rapide |
| `controler_bilan` | Refuse un bilan faux et dit pourquoi |
| `bilan_par_regles` | Le bilan du code, si Gemini ne répond pas |
| `source_mal_attribuee` | Vérifie que le rapport nomme la bonne source |

### Dans le rapport
- La section « Ce qui est sûr, ce qui l'est moins » dit d'où viennent les différences, puis ce qui est solide, puis ce qui est fragile.
- Un tableau des sources, écrit par le code.
- La définition complète d'une vague de chaleur.
- Une phrase vide comme « Les simulations indiquent ces évolutions. » est retirée.

### Qui fait quoi

| Le code | L'agent |
|---|---|
| Calcule les parts et les étiquettes | Choisit les messages utiles à la question |
| Trouve la source principale | L'explique simplement |
| Vérifie chaque mot important | Corrige si le code refuse |

### Une erreur trouvée avec les vraies réponses
La consigne disait : « commence par ce que l'utilisateur cherche à savoir ». Gemini recopiait donc toute la question au début de chaque message. La question nommait deux zones, le message une seule, et le code refusait. Trois corrections :
- la consigne dit maintenant de commencer par l'indicateur ;
- le code enlève la question recopiée et corrige « scenarios » en « scenario », sans nouvelle requête ;
- après deux refus, le code **garde les parties justes** de l'agent et remplace seulement le reste.

**Leçon :** quand un agent se trompe toujours de la même façon, regarde d'abord la consigne.

## 6. Les bibliothèques

Aucune nouvelle : `numpy` suffit.

## 7. Les tests

| Test | Ce qu'il empêche |
|---|---|
| Une seule source varie : sa part est 100 % | Une formule fausse |
| Somme toujours égale à 100 % | Un tableau incohérent |
| Valeurs toutes égales | Une division par zéro |
| Parts recalculées par un autre chemin | Une erreur dans le code |
| Dix-sept bilans faux refusés | Un message faux dans le rapport |
| Une méthode en panne | Accuser un modèle à tort |

## 8. Toutes les commandes de l'étape

| Commande | Ce qu'elle fait |
|---|---|
| `python scripts/verifier_etape.py 6.2` | Tous les contrôles |
| `python scripts/tester_evaluateur.py` | Sources sur tout le Maroc étudié, bilan de l'agent, quatre bilans faux |
| `python scripts/tester_evaluateur.py --sans-llm` | La même chose sans Gemini |
| `python scripts/lancer.py "ta question"` | Un rapport avec les sources d'incertitude |

## 9. Ce qui n'est pas parfait

- 5 modèles et 3 méthodes ne font pas 15 observations indépendantes. L'intervalle décrit cet ensemble. **Ce n'est pas une probabilité.**
- Les cinq modèles ont été choisis pour être variés. Avec d'autres modèles, les parts changeraient.
- La variabilité naturelle du climat n'est pas séparée : elle est cachée surtout dans la part « modèle ».
- L'intervalle compte aussi les méthodes refusées à l'étape 3.2. Il est donc un peu plus large : c'est un choix prudent.

## 10. Questions qu'on peut te poser

**Pourquoi la source change-t-elle avec le temps ?**
En 2050, les deux scénarios se ressemblent encore. En 2090, ils sont très différents, donc le scénario compte plus pour la température.

**L'agent peut-il se tromper de source ?**
Il peut l'écrire, mais le code compare avec le calcul et refuse. Après deux refus, le code garde ce qui est juste et remplace le reste.

**Un résultat solide est-il certain ?**
Non. Les modèles peuvent se tromper tous ensemble. « Solide » veut dire que cet ensemble va dans le même sens.

**Pourquoi l'agent ne voit-il pas les valeurs ?**
Pour qu'il ne puisse pas les recopier avec une erreur. Les nombres viennent toujours du code.

## 11. Vérifie que tu as compris

1. D'où vient la principale incertitude de la température en 2081-2100 ?
2. Et pour la pluie ?
3. Combien de valeurs dans l'intervalle ?
4. 4 modèles sur 5 sont d'accord, l'intervalle va de −10 à +2 : quelle étiquette ?
5. Que se passe-t-il si Gemini donne un bilan faux deux fois ?

---
**Réponses :** 1. Du scénario. 2. Du choix du modèle. 3. Quinze. 4. Moyen, car l'intervalle contient zéro. 5. Le code garde les parties justes. Si rien n'est juste, il écrit le bilan lui-même, avec une alerte.
