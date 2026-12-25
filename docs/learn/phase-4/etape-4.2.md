# Étape 4.2 : le Collecteur

> Phase 4 · 25 décembre 2026 · Fichiers : `src/agents/collecteur.py`, `scripts/tester_collecteur.py`, `tests/test_collecteur.py`

## 1. En une minute

Il existe huit modèles climatiques candidats. Lesquels utiliser ? Prendre les cinq mieux notés semble logique, mais c'est un piège : ils pourraient tous prévoir la même chose, et l'incertitude aurait l'air petite. Le **Collecteur** choisit donc cinq modèles **réalistes et différents**, explique son choix avec de vrais nombres, et remplace un modèle qui casse.

## 2. Où on est dans le projet

```text
tableau des 8 modèles (2.3) ─► COLLECTEUR ─► 5 modèles + 2 remplaçants ─► Downscaler (4.3)
                                  ▲                                           │
                                  └────────── un modèle est cassé ◄───────────┘
```

## 3. Les notions à connaître

### Ensemble de modèles
Un modèle climatique est une simulation du monde, faite par un institut. Aucun n'est parfait. On en utilise plusieurs : là où ils sont d'accord, on a plus confiance.

### Sensibilité climatique
Le réchauffement mondial si le CO₂ double. INM-CM5-0 : 1,9 °C. IPSL-CM6A-LR : 4,6 °C. Personne ne connaît la vraie valeur, donc on veut des modèles **peu** sensibles et **très** sensibles.

### Règle en code ou consigne dans un prompt
| | Consigne dans le prompt | Règle en code |
|---|---|---|
| Exemple | « Choisis au moins un modèle très sensible » | `sensibilite > 4` |
| Respectée | Souvent | **Toujours** |

On écrit les deux : la consigne aide l'agent à bien répondre, la règle garantit le résultat.

## 4. Les huit candidats

| Modèle | Statut | Score | Sensibilité | Place |
|---|---|:-:|:-:|---|
| EC-Earth3 | ok | 0,88 | 4,3 | retenu |
| GFDL-ESM4 | ok | 0,84 | 2,7 | retenu |
| MRI-ESM2-0 | suspect | 0,68 | 3,1 | remplaçant |
| MPI-ESM1-2-HR | ok | 0,52 | 3,0 | retenu |
| NorESM2-MM | ok | 0,46 | 2,5 | retenu |
| IPSL-CM6A-LR | ok | 0,34 | 4,6 | retenu |
| MIROC6 | **casse** | 0,30 | 2,6 | écarté : 66,1 °C près de Marrakech |
| INM-CM5-0 | ok | 0,19 | 1,9 | remplaçant |

La colonne « Place » est le choix de la **règle par défaut**. Celui de Gemini est affiché par `tester_collecteur.py` ; il peut être différent.

## 5. Ce qui a été fait

| Fonction de `collecteur.py` | Rôle |
|---|---|
| `lire_candidats` | Le tableau, avec l'état réel du disque : un fichier supprimé est vu |
| `regles_non_respectees` | Institut, sensibilités, dernier du classement |
| `nombres_inventes` | Cherche dans les raisons un nombre absent du tableau |
| `controler_selection` | Tous les contrôles, avec des messages clairs |
| `choisir_par_regle` | Essaie toutes les combinaisons et garde la meilleure permise |
| `demander_selection` | Demande à Gemini, puis une seule correction |
| `remplacer` | Met un remplaçant à la place d'un modèle cassé |
| `collecter` | Le nœud du graphe |

### Le chemin d'une proposition
1. Gemini propose et explique.
2. Le code vérifie. Une erreur : la liste des erreurs est renvoyée à Gemini, **une fois**.
3. Encore une erreur : la règle par défaut choisit, et une alerte le dit.

### Le remplacement
Si NorESM2-MM casse, le premier remplaçant est MRI-ESM2-0. Mais alors, plus aucun modèle ne serait peu sensible. Le code prend donc INM-CM5-0.

## 6. Les bibliothèques

`itertools.combinations` donne toutes les façons de choisir 5 éléments parmi 8 : il y en a **56**. Six seulement respectent toutes nos règles.

## 7. Les tests

| Test | Ce qu'il empêche |
|---|---|
| Deux modèles du même institut | Compter deux fois presque la même simulation |
| Score 0,74 au lieu de 0,34 | Un nombre inventé |
| « Fiable à 95 % » dans une raison | Une fausse certitude |
| EC-Earth3 et IPSL cassés ensemble | Cacher une diversité perdue |
| Un fichier supprimé | Choisir un modèle sans données |
| Six modèles absents | Un plantage : on continue avec IPSL, et une alerte |

## 8. Toutes les commandes de l'étape

| Commande | Ce qu'elle fait |
|---|---|
| `python scripts/verifier_etape.py 4.2` | Tous les contrôles |
| `python scripts/tester_collecteur.py` | Le choix de Gemini, puis des pannes simulées |
| `python scripts/tester_collecteur.py --sans-llm` | Le choix de la règle par défaut |
| `python scripts/lancer.py "ta question" --modeles IPSL-CM6A-LR` | Un seul modèle, rapide |

**Attention :** sans `--modeles`, `lancer.py` utilise maintenant cinq modèles. La première fois, leur validation dure plusieurs minutes par modèle. Ensuite, tout est gardé sur le disque.

## 9. Les choix importants

- **MRI-ESM2-0 est « suspect »** à cause d'un seul point à 60,6 °C en Algérie, hors de nos zones. Il ne peut pas être retenu au départ, mais il peut remplacer un autre modèle, avec une alerte.
- **Le remplacement ne demande rien à Gemini.** L'agent a déjà donné ses remplaçants dans l'ordre.

## 10. Ce qui n'est pas parfait

- Les sensibilités sont des valeurs approchées, lues dans la littérature.
- Le score vient du passé. Un modèle bon sur le passé peut se tromper sur le futur.
- Si EC-Earth3 et IPSL cassent ensemble, aucun autre candidat n'est très sensible.

## 11. Le jury peut demander

**Pourquoi garder IPSL, qui a un mauvais score ?**
Pour sa forte sensibilité, et parce que ses données sont bonnes. Son erreur principale est un biais froid, que la correction enlève.

**Pourquoi pas seulement les cinq meilleurs ?**
La diversité évite de sous-estimer l'incertitude. MRI-ESM2-0, troisième, a un fichier suspect.

**À quoi sert le LLM si une règle fait le même choix ?**
Le choix final peut être le même. Le LLM apporte l'explication, et la règle sert de secours. Nous mesurons cette différence à l'étape 8.1.

**Et si le LLM ment sur un score ?**
Le code compare chaque nombre au vrai tableau et refuse la proposition.

## 12. Vérifie que tu as compris

1. Que mesure la sensibilité climatique ?
2. Pourquoi MIROC6 est-il écarté ?
3. Gemini propose quatre modèles. Que se passe-t-il ?
4. NorESM2-MM casse. Pourquoi INM-CM5-0 et pas MRI-ESM2-0 ?
5. Combien de fois le code demande-t-il une correction à Gemini ?

---
**Réponses :** 1. Le réchauffement mondial si le CO₂ double. 2. Il atteint 66,1 °C près de Marrakech, c'est impossible. 3. Le code refuse et demande une correction ; après un second refus, la règle par défaut choisit. 4. Pour garder un modèle peu sensible. 5. Une seule fois.
