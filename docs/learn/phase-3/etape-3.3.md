# Étape 3.3 : BCSD, la méthode du catalogue

> Phase 3 · 25 décembre 2026 · Fichiers : `bcsd_env/bcsd.py`, `src/science/bcsd.py`, `scripts/installer_bcsd.py`, `tests/test_bcsd.py`

## 1. En une minute

Le catalogue du projet cite **BCSD** et la bibliothèque `scikit-downscale`. Cette bibliothèque est ancienne : elle ne marche pas avec Python 3.12. On la fait donc tourner à part, dans Python 3.9, et les deux programmes s'échangent des fichiers. Ensuite, BCSD passe le même examen qu'EQM et QDM. Résultat : acceptée pour la température, **refusée pour la pluie**.

## 2. Où on est dans le projet

```text
validation (3.2) ◄── EQM, QDM      moteur, Python 3.12
                 ◄── BCSD          scikit-downscale, Python 3.9
        │
        ▼
tableau à 4 lignes ─► agent Downscaler (4.3)
```

## 3. Les notions à connaître

### BCSD, *Bias Correction and Spatial Disaggregation*
- **BC, corriger le biais :** sur la grille grossière du modèle.
- **SD, retrouver le détail :** on ajoute la carte fine d'ERA5.

### Exemple avec de petits nombres
Une case du modèle couvre Agadir et l'Atlas. En juillet, le modèle corrigé dit : « **+3 °C** par rapport à la normale ».

| Lieu | Normale fine d'ERA5 | Résultat |
|---|:-:|:-:|
| Côte d'Agadir | 28 °C | 31 °C |
| Atlas | 27 °C | 30 °C |
| Plaine de Marrakech | 35 °C | 38 °C |

La case ne donne qu'un nombre, +3. C'est ERA5 qui apporte le relief.

### Anomalie
- **C'est quoi ?** L'écart à la normale. Pour la pluie, on prend un rapport : 0,7 veut dire « 30 % de moins que la normale ».

### Désagrégation temporelle
- **C'est quoi ?** Passer d'une moyenne du mois à 31 jours. On garde les jours du modèle et on les décale tous, pour que leur moyenne soit la bonne.

### Deux environnements
- Python 3.12 pour le projet, Python 3.9 pour `scikit-downscale`. Ils ne partagent aucune bibliothèque. Ils communiquent par deux fichiers NetCDF : `entree.nc` et `sortie.nc`.

## 4. Ce qui a été fait, fichier par fichier

### `bcsd_env/bcsd.py`
Le seul fichier lancé dans Python 3.9. Court : lire, `fit`, `predict`, écrire.

### `src/science/bcsd.py`

| Fonction | Rôle |
|---|---|
| `en_mois` | Moyenne de chaque mois |
| `preparer_grossier` | Moyenne d'ERA5 dans chaque case du modèle |
| `lancer` | Appelle Python 3.9, avec une limite de 10 minutes |
| `desagreger` | Revient aux jours |
| `corriger_bcsd` | Enchaîne le tout |

```python
raise BcsdIndisponible("Environnement BCSD absent. Lance : python scripts/installer_bcsd.py")
```
Si Python 3.9 manque, le projet **continue** avec EQM et QDM, et une alerte est notée.

## 5. Les deux pièges de la bibliothèque

**Piège 1 : les données quotidiennes.** La bibliothèque calcule une moyenne mobile sur 9 lignes. Avec des mois, 9 lignes font 9 ans. Avec des jours, elles font 9 jours, et le résultat est faux.

| Données | Variation des jours de juillet | Vraie valeur |
|---|:-:|:-:|
| quotidiennes | 2,8 °C | 2,0 °C |

**Piège 2 : le changement qui disparaît.** Pour la pluie, elle classe chaque période par rapport à elle-même. On fabrique un futur avec deux fois moins de pluie :

| Façon de faire | Rapport futur / passé | Vraie valeur |
|---|:-:|:-:|
| futur prédit seul | **1,0** | 0,5 |
| passé et futur ensemble | 0,57 | 0,5 |

Dans les deux cas, **aucun message d'erreur**. Seul un test avec un résultat connu le montre.

## 6. Les résultats, IPSL-CM6A-LR

| Variable | Méthode | Score | Signal déformé | Décision |
|---|---|:-:|:-:|---|
| `tasmax` | QDM | 0,84 | 0,00 °C | choisi |
| `tasmax` | BCSD | 0,77 | 0,03 °C | accepté |
| `tasmax` | EQM | 0,84 | 0,64 °C | refusé |
| `pr` | EQM | 0,54 | 3,0 points | choisi |
| `pr` | QDM | 0,56 | 3,3 points | accepté |
| `pr` | BCSD | 0,55 | **19,0 points** | refusé |

**Pourquoi BCSD est moins bonne sur les extrêmes ?** Elle corrige la moyenne du mois, pas chaque jour. Son erreur sur le jour le plus chaud est de 2,4 °C, contre 0,8 pour QDM.

**Pourquoi est-elle refusée pour la pluie ?** Le modèle prévoit −65 %, BCSD donne −46 %. Deux causes : le classement commun du passé et du futur resserre le changement, et des mois presque secs, comme septembre, donnent des rapports trop grands.

## 7. Les tests

| Test | Ce qu'il empêche |
|---|---|
| Futur seul → 1,0 ; ensemble → environ 0,57 | Le retour du piège 2 |
| +5 °C conservé | Un réchauffement perdu |
| Moyenne du mois respectée après retour aux jours | Une désagrégation fausse |
| ERA5 bien moyenné dans chaque case | Une carte décalée |
| Environnement absent → le reste continue | Un projet bloqué par une vieille bibliothèque |

Deux tests ont besoin de Python 3.9. Sans lui, ils sont **sautés** (`skipped`), pas en échec.

## 8. Toutes les commandes de l'étape

| Commande | Ce qu'elle fait |
|---|---|
| `python scripts/verifier_etape.py 3.3` | Tous les contrôles de l'étape |
| `python scripts/installer_bcsd.py` | Installe ou vérifie Python 3.9 |
| `python scripts/valider.py` | Compare les quatre lignes, avec BCSD |

## 9. Les choix, et les autres possibilités

- **Garder BCSD même si elle perd.** Le catalogue la demande, et une comparaison où tout gagne n'apprend rien.
- **Ne pas la « réparer » pour la pluie.** Plafonner ses rapports la ferait peut-être accepter, mais ce ne serait plus la méthode connue.

## 10. Ce qui n'est pas parfait

- Les jours pluvieux restent ceux du modèle : BCSD change leur quantité, presque pas leur nombre.
- `scikit-downscale` n'est plus mise à jour.

## 11. Le jury peut demander

**Avez-vous utilisé l'outil du catalogue ?**
Oui, `scikit-downscale` pour BCSD, dans un environnement séparé. Et nous l'avons comparé à deux autres méthodes avec le même examen.

**Pourquoi ne pas l'avoir choisi ?**
Pour la température, QDM est meilleure, surtout sur les extrêmes. Pour la pluie, BCSD affaiblit la baisse de 19 points.

**Comment avez-vous trouvé les pièges ?**
En lisant le code de la bibliothèque, puis avec des données fabriquées dont on connaît la réponse.

**Que se passe-t-il si Python 3.9 n'est pas installé ?**
BCSD est absente du tableau, une alerte le dit, et le reste fonctionne.

## 12. Vérifie que tu as compris

1. Que veulent dire BC et SD ?
2. Normale fine 25 °C, anomalie +2 °C. Résultat ?
3. Pourquoi deux versions de Python ?
4. Que se passe-t-il si on prédit la pluie du futur toute seule ?
5. Pourquoi BCSD est-elle moins bonne sur le jour le plus chaud ?

---
**Réponses :** 1. Correction du biais, puis désagrégation spatiale. 2. 27 °C. 3. `scikit-downscale` ne marche pas avec Python 3.12. 4. Le changement disparaît, sans message. 5. Elle corrige la moyenne du mois, pas chaque jour.
