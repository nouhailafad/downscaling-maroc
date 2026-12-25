# Étape 4.3 : le Downscaler

> Phase 4 · 25 décembre 2026 · Fichiers : `src/agents/downscaler.py`, `src/agents/controles.py`, `scripts/tester_downscaler.py`, `tests/test_downscaler_agent.py`

## 1. En une minute

Nous avons trois méthodes de correction : EQM, QDM et BCSD. Laquelle utiliser pour la température ? Et pour la pluie ? L'agent **Downscaler** lit les scores, choisit une méthode par variable et explique pourquoi. Si aucune n'est assez bonne, il demande **un nouvel essai avec un autre réglage**.

## 2. Où on est dans le projet

```text
5 modèles (4.2) ─► scores et barrières (3.2) ─► DOWNSCALER ─► une méthode par variable ─► faits (5.1)
                             ▲                      │
                             └── autre réglage ◄────┘ si tout est refusé, 2 fois au plus
```

## 3. Les notions à connaître

### Décision argumentée
Un choix, avec sa raison et des preuves vérifiables. « QDM » seul ne suffit pas : il faut dire pourquoi, avec les vrais scores.

### Retour d'information externe
L'agent n'évalue pas lui-même son travail : il reçoit un **score mesuré** par le code. C'est beaucoup plus fiable que de lui demander « es-tu sûr ? ».

### Méthode dominée
Une méthode est dominée quand une autre fait mieux **partout** : meilleur score, et futur pas plus déformé. La choisir n'a pas de sens, donc le code l'interdit.

### Compromis
Il reste une vraie décision quand une méthode a le meilleur score, et une autre respecte mieux le futur.

## 4. Les scores des cinq modèles

**Température (`tasmax`)**

| Méthode | Score global | Signal déformé | Pire modèle | Résultat |
|---|:-:|:-:|---|---|
| EQM | 0,69 | 0,45 °C | NorESM2-MM : 1,28 °C | refusée, limite 0,30 |
| **QDM** | **0,70** | **0,00 °C** | 0,00 °C | acceptée |
| BCSD | 0,62 | 0,03 °C | GFDL-ESM4 : 0,05 °C | acceptée, mais dominée |

**Pluie (`pr`)**

| Méthode | Score global | Signal déformé | Pire modèle | Résultat |
|---|:-:|:-:|---|---|
| EQM | 0,47 | 8,1 points | EC-Earth3 : 15,1 | acceptée, mais dominée |
| **QDM** | **0,53** | **4,8 points** | NorESM2-MM : 8,6 | acceptée |
| BCSD | 0,49 | 11,3 points | IPSL-CM6A-LR : 19,0 | refusée, limite 10 |

EQM et QDM ont presque le même score pour la température. La différence est dans le futur : EQM le déforme.

## 5. Ce qui a été fait

| Fonction de `downscaler.py` | Rôle |
|---|---|
| `tableau_pour_llm` | Le tableau montré à Gemini, avec le pire modèle de chaque méthode |
| `controler_choix` | Vérifie la méthode, les scores cités et chaque nombre des explications |
| `dominee` | Cherche une méthode clairement meilleure |
| `demander_choix` | Demande à Gemini, puis une seule correction |
| `decider` | Méthode choisie, ou réglage à essayer |
| `modeles_en_panne` | Après une erreur, trouve quel modèle est responsable |
| `corriger` | Le nœud du graphe |

`controles.py` contient le contrôle des nombres, partagé avec le Collecteur.

### La boucle
1. Aucune méthode ne passe : Gemini choisit un réglage dans une liste fermée.
2. Le Superviseur compte un essai, et renvoie au Downscaler.
3. Le code recalcule les scores avec ce réglage.
4. Après deux essais sans succès : interpolation, avec une alerte dans le rapport.

| Réglage autorisé | Ce qu'il change |
|---|---|
| `regroupement=time.dayofyear` | Une correction par période de l'année, au lieu d'une par mois |
| `n_quantiles=30` | Moins de quantiles, donc une correction plus lisse |
| `interpolation_facteurs=nearest` | Pas de transition entre deux quantiles |

## 6. Les bibliothèques

Rien de nouveau : `pandas` pour les tableaux, `yaml` pour lire « 30 » comme un nombre et non comme un texte.

## 7. Les tests

| Test | Ce qu'il empêche |
|---|---|
| EQM proposée malgré la barrière | Un réchauffement faux dans le rapport |
| Score 0,90 au lieu de 0,70 | Un nombre inventé |
| « Réduit l'erreur de 85 % » | Un calcul inventé par le LLM |
| BCSD choisie alors que QDM domine | Un choix absurde |
| Deux réglages sans succès dans le vrai graphe | Une boucle infinie |
| Un fichier illisible pendant le calcul | Accuser le mauvais modèle |
| Mémoire pleine | Accuser un modèle au lieu de l'ordinateur |

## 8. Toutes les commandes de l'étape

| Commande | Ce qu'elle fait |
|---|---|
| `python scripts/verifier_etape.py 4.3` | Tous les contrôles |
| `python scripts/tester_downscaler.py` | Les choix de Gemini sur cinq modèles |
| `python scripts/tester_downscaler.py --modeles IPSL-CM6A-LR` | Avec un seul modèle |
| `python scripts/lancer.py "ta question"` | L'exécution complète |

## 9. Les choix importants

- **Une seule méthode par variable**, la même pour les cinq modèles. Sinon, on ne saurait pas si une différence vient du modèle ou de la méthode.
- **La barrière porte sur la moyenne.** Si la méthode choisie échoue pour un modèle seul, une alerte le nomme.
- **Une liste fermée de réglages.** L'agent ne peut pas inventer un réglage dangereux.

## 10. Ce qui n'est pas parfait

- Avec nos cinq modèles, QDM domine les deux fois. L'agent n'a donc pas de vrai compromis à trancher ici : il explique.
- La boucle des réglages n'a pas servi sur les vraies données. Elle est testée avec un cas simulé.
- Pour la pluie, le score de QDM est de 0,53 : mieux que l'interpolation, mais loin de 1.

## 11. Le jury peut demander

**Gemini aurait-il pu se tromper de méthode ?**
Oui, mais le code aurait refusé : barrière, score faux ou méthode dominée.

**Alors, à quoi sert Gemini ici ?**
À lire le tableau et à expliquer le choix à un lecteur non spécialiste. Les réglages à essayer sont aussi son choix, quand tout est refusé.

**Pourquoi pas BCSD, la méthode du catalogue ?**
Elle est testée et comparée. Pour la pluie, elle affaiblit trop le changement futur. Pour la température, elle corrige moins bien les jours extrêmes : 0,45 contre 0,71.

**Pourquoi QDM est-elle meilleure ?**
Elle corrige chaque quantile en gardant le changement prévu par le modèle.

## 12. Vérifie que tu as compris

1. Pourquoi EQM est-elle refusée pour la température ?
2. Que veut dire « dominée » ?
3. Combien de réglages peut-on essayer au plus ?
4. Que se passe-t-il ensuite ?
5. Pourquoi la même méthode pour les cinq modèles ?

---
**Réponses :** 1. Elle déforme le réchauffement futur de 0,45 °C en moyenne, au-dessus de la limite de 0,30. 2. Une autre méthode a un meilleur score et ne déforme pas plus le futur. 3. Deux. 4. On garde l'interpolation, et une alerte le dit. 5. Pour comparer les modèles entre eux sans mélanger avec l'effet de la méthode.
