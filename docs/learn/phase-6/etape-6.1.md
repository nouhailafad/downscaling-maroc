# Étape 6.1 : le choix final, le gel et le calcul complet

> Phase 6 · 26 décembre 2026 · Fichiers : `scripts/calcul_complet.py`, `src/science/gel.py`, `src/agents/collecteur.py`, `evaluation/selection_finale.json`, `evaluation/changements_reference.csv`

## 1. En une minute

On fixe les règles une fois pour toutes, on enregistre les cinq modèles choisis par l'agent, puis on calcule **tout** : 7 modèles, 2 variables, 3 méthodes. À la fin, l'ordinateur compare ses 4 032 changements avec ceux du même calcul fait sur une autre machine.

## 2. Où on est dans le projet

```text
seuils GELÉS ─► agent Collecteur ─► validations ─► agent Downscaler ─► tous les futurs ─► comparaison
                5 modèles + 2       56 tâches       1 méthode par       42 tâches          4 032 valeurs
                ENREGISTRÉS                         variable
```

La suite, l'étape 6.2, utilise ces calculs pour mesurer l'incertitude.

## 3. Les notions à connaître

### Protocole
La liste des règles du travail : périodes, zones, scénarios, seuils, poids, nombre de modèles.

### Gel
À partir d'une date, on ne change plus le protocole. Exemple : si on voit un résultat qui ne nous plaît pas et qu'on change un seuil pour le faire disparaître, on **choisit** son résultat. Ce n'est plus de la science.

### Empreinte du protocole
Un code court calculé à partir des règles. Elle est écrite dans `config.yaml`. Si un seul seuil change, le code ne correspond plus et le programme s'arrête.

### Validation par blocs
On cache des années à la méthode, puis on la teste dessus.

| Découpage | Elle apprend sur | On la teste sur |
|---|---|---|
| récent | 1981-2000 | 2001-2014 |
| bloc 1 | 1992-2014 | 1981-1991 |
| bloc 2 | 1981-1991 et 2003-2014 | 1992-2002 |
| bloc 3 | 1981-2002 | 2003-2014 |

Avec les trois blocs, chaque année est testée une fois.

### Fuite
C'est quand la méthode voit les réponses avant l'examen. Notre test remplace toutes les années cachées d'ERA5 par des valeurs absurdes : ce que la méthode a appris ne doit pas bouger.

### Reproductible
Une autre personne, avec le même code et les mêmes données, trouve les mêmes nombres.

## 4. Combien de calculs

| Quoi | Calcul | Total |
|---|---|---:|
| Validations | 7 modèles × 2 variables × 4 méthodes, interpolation comprise | 56 |
| Tests sur des années cachées | 56 × 4 découpages | 224 |
| Indicateurs | 7 modèles × 2 variables × 3 méthodes | 42 |
| Séries de climat corrigées | 42 × (le passé + 4 futurs) | 210 |
| Changements comparés | 7 × 3 × 8 indicateurs × 6 zones × 2 périodes × 2 scénarios | 4 032 |

## 5. Les scores des cinq modèles retenus

Ces nombres sont pour EC-Earth3, GFDL-ESM4, MPI-ESM1-2-HR, NorESM2-MM et IPSL-CM6A-LR.

| Variable | Méthode | Score | Signal déformé | Décision |
|---|---|:-:|:-:|---|
| Température | EQM | 0,69 | 0,45 °C | refusée, limite 0,30 |
| Température | **QDM** | **0,70** | 0,00 °C | **choisie** |
| Température | BCSD | 0,62 | 0,03 °C | acceptée |
| Pluie | EQM | 0,47 | 8,06 points | acceptée |
| Pluie | **QDM** | **0,53** | 4,77 points | **choisie** |
| Pluie | BCSD | 0,49 | 11,30 points | refusée, limite 10 |

**Signal déformé** : de combien la correction change le réchauffement, ou la baisse de pluie, prévu par le modèle. Une bonne correction ne l'abîme pas.

## 6. Ce qui a été fait

| Élément | Rôle |
|---|---|
| `verifier_gel` | Compare l'empreinte des règles avec celle du gel |
| `geler_selection` | Enregistre les modèles choisis par l'agent |
| `executer_taches` | Lance les calculs un par un et affiche le temps restant |
| `comparer` | Compare avec la référence, modèle par modèle |

### Les seuils ont-ils été ajustés ?
Non. Ils ont été écrits le 24 décembre, avant les validations de l'étape 3.2 ; il existait seulement un essai rapide sur un modèle. L'historique Git le montre. On avait le droit de les ajuster une fois ; ce n'était pas nécessaire.

### Pourquoi enregistrer la sélection
Gemini peut répondre un peu différemment un autre jour. Une fois, il a pris INM-CM5-0 au lieu d'IPSL-CM6A-LR. Les deux choix respectaient les règles, mais les nombres du rapport auraient changé. Maintenant, toutes les questions utilisent les mêmes modèles.

## 7. Les bibliothèques

Aucune nouvelle. `hashlib` calcule l'empreinte, `psutil` mesure la mémoire.

## 8. Les tests

| Test | Ce qu'il empêche |
|---|---|
| Un seuil changé après le gel | Choisir ses résultats |
| Arrêt au milieu, puis reprise | Refaire deux fois le même calcul |
| Fuite, 4 découpages, EQM, QDM et BCSD | Un score trop beau |
| Sélection enregistrée, puis fichier disparu | Un modèle absent sans remplaçant |
| Un écart entre les deux ordinateurs | Une comparaison qui dit toujours oui |

## 9. Toutes les commandes de l'étape

| Commande | Ce qu'elle fait |
|---|---|
| `python scripts/verifier_etape.py 6.1` | Tous les contrôles, calcul complet compris |
| `python scripts/calcul_complet.py` | Le calcul seul ; se relance sans rien refaire |
| `python scripts/lancer.py "ta question"` | Utilise la sélection enregistrée |
| `python scripts/lancer.py --rechoisir "ta question"` | Montre l'agent en train de choisir les modèles |

Si l'ordinateur s'éteint, relance la même commande : ce qui est fini n'est pas refait.

## 10. Ce qui n'est pas parfait

- Pendant le développement, on a déjà vu des résultats du futur. Ce qui protège le travail : les seuils n'ont pas changé depuis le 24 décembre, et Git le montre.
- L'empreinte signale un changement, elle ne l'interdit pas. Quelqu'un peut modifier les deux.
- Les deux calculs utilisent le **même code**. La comparaison trouve un problème de données ou d'ordinateur, pas une erreur de formule. Les formules sont vérifiées par les tests.

## 11. Questions qu'on peut te poser

**Pourquoi geler les seuils ?**
Pour ne pas choisir les règles après avoir vu les résultats.

**Pourquoi calculer aussi deux remplaçants ?**
Si un modèle casse, le système continue tout de suite avec un autre, sans attendre.

**Pourquoi calculer EQM et BCSD si QDM est choisie ?**
Pour savoir si le résultat dépend de la méthode. C'est une source d'incertitude, mesurée à l'étape 6.2.

**L'agent sert-il encore, si la liste est enregistrée ?**
Oui. C'est lui qui a choisi, sous le contrôle du code. Et si un modèle casse, il est remplacé. `--rechoisir` montre ce choix.

## 12. Vérifie que tu as compris

1. Que se passe-t-il si on change un seuil maintenant ?
2. Combien de modèles sont calculés, et combien sont retenus ?
3. Pourquoi EQM est-elle refusée pour la température ?
4. Qu'est-ce qu'une fuite ?
5. Que faut-il faire si le calcul est coupé ?

---
**Réponses :** 1. L'empreinte ne correspond plus et le calcul s'arrête. 2. Sept calculés, cinq retenus. 3. Elle déforme le réchauffement de 0,45 °C, la limite est 0,30. 4. La méthode a vu les années de test pendant l'apprentissage. 5. Relancer la même commande.
