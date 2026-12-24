# Étape 2.1 : contrôler et préparer les données

> Phase 2 · 25 décembre 2026 · Fichiers : `src/donnees/qualite.py`, `src/donnees/preparation.py`, `src/donnees/manifeste.py`, `scripts/preparer_donnees.py`, `tests/test_qualite.py`, `tests/test_preparation.py`

## 1. En une minute

Nous avons 148 fichiers. Un seul fichier faux peut fausser tout le rapport, **sans aucun message d'erreur**. Cette étape contrôle chaque fichier et lui donne un statut : `ok`, `suspect` ou `casse`. Ensuite, elle range les bonnes données dans un format unique, très rapide à ouvrir.

Résultat : 142 fichiers `ok`, 1 `suspect`, 5 `casse`. Les 5 viennent du même modèle, MIROC6, qui donne 66 °C près de Marrakech.

## 2. Où on est dans le projet

```text
donnees/brut/  ──►  qualite.py  ──►  manifeste.csv      l'inventaire, lu par les agents
 148 fichiers       (statut)
                         └────────►  donnees/prepare/   format unique, lu par les calculs
```

## 3. Les notions à connaître

### Contrôle qualité
- **C'est quoi ?** Vérifier que les données sont complètes et physiquement possibles, **avant** de calculer.
- **Exemple :** le record de chaleur mesuré sur Terre est d'environ 57 °C. Une valeur de 66 °C est donc impossible.

### NetCDF (`.nc`)
- **C'est quoi ?** Le format standard du climat : un tableau temps × latitude × longitude, avec ses unités et ses dates.

### Calendrier `noleap`
- **C'est quoi ?** Un calendrier sans 29 février. Chaque année a 365 jours.
- **Pourquoi ici ?** Trois de nos modèles, INM-CM5-0, GFDL-ESM4 et NorESM2-MM, n'ont pas de 29 février. On met tout le monde d'accord.

### Zone utile
- **C'est quoi ?** Nos 6 zones, élargies d'une case du modèle.
- **Pourquoi l'élargir ?** Pour estimer une valeur à Marrakech, l'interpolation utilise aussi les cases voisines.

### Manifeste
- **C'est quoi ?** L'inventaire : une ligne par fichier, avec son statut et la raison.

### Écriture sûre
- **C'est quoi ?** On écrit dans un fichier provisoire, puis on le renomme. Si l'ordinateur s'éteint au milieu, l'ancien fichier reste intact.

### Empreinte
- **C'est quoi ?** Un code calculé à partir du contenu. Si un seul octet change, le code change. On compare le code de Colab à celui de la copie sur l'ordinateur.

## 4. Ce qui a été fait, fichier par fichier

### `src/donnees/qualite.py`

| Contrôle | Si échec |
|---|---|
| Nombre de jours, dates uniques et dans l'ordre | `casse` |
| Aucune valeur vide | `casse` |
| Kelvins étiquetés °C, pluie dans la mauvaise unité | `casse` |
| La grille couvre tout le Maroc | `casse` |
| Valeur impossible **dans** la zone utile | `casse` |
| Valeur impossible **hors** de la zone utile | `suspect` |
| Juillet plus chaud que janvier ; sud plus chaud que nord en janvier | `casse` |
| Moyenne inhabituelle | `suspect` |
| SSP5-8.5 plus froid que le passé | `suspect` |

```python
def casser(self, raison, structure=False):
```
Il y a deux sortes de fichiers cassés. Si la **structure** est fausse (jours manquants), on ne prépare rien. Si seules des **valeurs** sont impossibles, on prépare le fichier pour pouvoir montrer le problème sur une carte, mais il est bloqué pour les calculs.

### `src/donnees/preparation.py`

```python
ref = ouvrir_prepare("ERA5", "tasmax")
futur = ouvrir_prepare("MRI-ESM2-0", "pr", "ssp585", 2081, 2100)
```
Le reste du projet utilise seulement cette fonction. Un fichier `casse` est refusé, avec la raison. Les 34 fichiers annuels d'ERA5 deviennent un seul fichier.

### `src/donnees/manifeste.py`
Parcourt tous les fichiers attendus. Pour ne pas tout refaire à chaque lancement, il garde une **signature** : la taille du fichier, sa date et l'empreinte des règles. Si on change un seuil dans `config.yaml`, tout est recontrôlé.

### `scripts/preparer_donnees.py`
Lance le tout et affiche un résumé.

## 5. Le cas MIROC6

```text
[casse] MIROC6 tasmax historical 1981-2014 : maximum impossible : 66,1 °C
        à 31,5° N, 7,0° O, zone Marrakech-Haut Atlas, limite 60
```
- On pensait que cette erreur était au Sahara, loin de nos zones. **C'était faux :** elle est près de Marrakech.
- Le modèle existe dans nos données, mais il ne sera pas utilisé.
- Plus tard, l'agent Collecteur lira cette raison et choisira un autre modèle.

MRI-ESM2-0 atteint 60,6 °C en Algérie, hors de nos zones : il est `suspect`, donc utilisable, avec un avertissement.

## 6. Les tests

On abîme exprès de petits fichiers, et on vérifie que chacun est détecté **pour la bonne raison**.

| Test | Ce qu'il empêche |
|---|---|
| Kelvins étiquetés °C | Un réchauffement de 273 degrés |
| Année manquante, dates doublées ou en désordre | Des moyennes fausses |
| Latitudes inversées | La carte du Maroc à l'envers |
| Même erreur dedans, puis dehors | Refuser un modèle pour une valeur sans effet sur nous |
| Fichier illisible, copie abîmée | Un plantage au milieu d'un calcul |
| Rien n'est refait au second lancement | Perdre du temps à chaque fois |
| Disque plein pendant l'écriture | Un fichier à moitié écrit |

## 7. Toutes les commandes de l'étape

| Commande | Ce qu'elle fait |
|---|---|
| `python scripts/verifier_etape.py 2.1` | Tous les contrôles de l'étape |
| `python scripts/preparer_donnees.py` | Contrôle et prépare. Relancer ne refait que ce qui a changé |

Le manifeste s'ouvre dans Excel : `donnees/prepare/manifeste.csv`.

## 8. Les choix, et les autres possibilités

- **La limite de 60 °C.** Elle est un peu au-dessus du record mondial, pour laisser une marge au climat futur.
- **Fichiers préparés non compressés.** Ils prennent 1,5 Go, mais ERA5 s'ouvre beaucoup plus vite.
- **On ne modifie jamais les fichiers bruts.** On peut toujours tout refaire à partir d'eux.

## 9. Erreurs rencontrées

EC-Earth3 contient des pluies négatives minuscules, comme −0,0000000000000006 mm. C'est un défaut de codage des nombres, pas une vraie erreur. Elles sont mises à zéro.

## 10. Ce qui n'est pas parfait

- Un modèle peut passer tous les contrôles et être quand même mauvais. C'est la notation de l'étape 2.3 qui le dira.
- Les limites sont les mêmes pour le passé et pour la fin du siècle.

## 11. Le jury peut demander

**Pourquoi avoir écarté MIROC6 ?**
Il simule 66 °C près de Marrakech sur la période passée, alors qu'ERA5 ne dépasse pas 50,1 °C. Une correction statistique pourrait cacher ce problème, mais pas le résoudre.

**Comment savez-vous que vos données sont bonnes ?**
Chaque fichier passe des contrôles automatiques, et le résultat est écrit dans le manifeste. Des tests prouvent que ces contrôles détectent bien les erreurs.

**Pourquoi garder les fichiers bruts ?**
Pour pouvoir tout recalculer si une règle change.

## 12. Vérifie que tu as compris

1. Quelle différence entre `suspect` et `casse` ?
2. Pourquoi une valeur de 66 °C en Algérie ne casse-t-elle pas un fichier ?
3. On change la limite de 60 à 58 °C dans `config.yaml`. Que se passe-t-il au prochain lancement ?
4. Pourquoi écrire dans un fichier provisoire ?
5. Que fait `ouvrir_prepare("MIROC6", "tasmax")` ?

---
**Réponses :** 1. `suspect` est utilisable avec un avertissement, `casse` ne l'est pas. 2. Elle n'entre pas dans le calcul de nos zones. 3. Tous les fichiers sont recontrôlés. 4. Pour ne jamais laisser un fichier à moitié écrit. 5. Elle refuse, avec la raison.
