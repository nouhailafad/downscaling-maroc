# Étape 3.1 : le moteur de correction rapide

> Phase 3 · 25 décembre 2026 · Fichiers : `src/science/moteur.py`, `src/science/execution.py`, `scripts/corriger.py`, `tests/test_moteur.py`, `tests/test_execution.py`

## 1. En une minute

C'est le cœur scientifique du projet. Un modèle mondial se trompe : IPSL est trop froid de 2,6 °C. On apprend cette erreur sur le passé, en comparant avec ERA5, puis on la corrige dans le futur. Deux méthodes : **EQM** et **QDM**. Cette étape les écrit de façon rapide et règle un vrai problème : la correction créait des pluies impossibles, jusqu'à 1 625 mm en un jour.

## 2. Où on est dans le projet

```text
données préparées (2.1) + points utiles (2.2)
        │
        ▼
apprendre sur 1981-2014 ──► appliquer au passé et aux 4 futurs ──► cache
                                                                    │
                                             3.2 mesurer la qualité ◄┘
```

## 3. Les notions à connaître

### Quantile
- **C'est quoi ?** On range les jours du plus froid au plus chaud. Le quantile 90 % est la valeur dépassée par 10 jours sur 100.
- **Rang :** la place d'un jour dans ce classement, entre 0 et 1.

### EQM, *Empirical Quantile Mapping*
- **Idée :** une valeur au rang 90 % dans le modèle devient la valeur au rang 90 % dans ERA5.

### QDM, *Quantile Delta Mapping*
- **Idée :** pareil, mais on ajoute l'évolution que le modèle prévoit à ce rang.

### Exemple complet, avec de petits nombres
Juillet, un point, rang 90 % :

| Donnée | Valeur |
|---|:-:|
| ERA5, passé | 38 °C |
| Modèle, passé | 41 °C |
| Modèle, futur, même rang | 44 °C |

Le modèle est trop chaud de 3 °C, et il prévoit +3 °C de réchauffement.

- **QDM :** 38 + (44 − 41) = **41 °C**. Le biais disparaît, le réchauffement reste.
- **EQM :** cherche le rang de 44 °C dans le **passé** du modèle. Si 44 °C y est au rang 98 %, le résultat est la valeur d'ERA5 au rang 98 %, par exemple 42 °C. Le réchauffement devient +4 °C au lieu de +3.

### Extrapolation
- **C'est quoi ?** Que faire d'une valeur plus chaude que tout le passé ? On garde la correction du dernier quantile.

### Cache et empreinte
- Le résultat est gardé sur le disque. L'empreinte change si la méthode, un réglage, une donnée ou le code change : on ne relit jamais un vieux résultat faux.

## 4. Ce qui a été fait, fichier par fichier

### `src/science/moteur.py`

```python
correction = apprendre("QDM", era5, modele_passe, "tasmax")
futur_corrige = correction.appliquer(modele_futur)
```
On apprend une fois et on applique cinq fois : au passé et aux quatre futurs.

Le cœur de QDM tient en trois lignes :
```python
rang = ...                                   # 1. place du jour dans SA période
era5, passe = _lire(q_ref, rang), _lire(q_mod, rang)   # 2. ERA5 et modèle passé, à ce rang
y = era5 + (a_corriger - passe)              # 3. ERA5 + évolution du modèle
```
Pour la pluie, on multiplie au lieu d'additionner : `y = era5 * (a_corriger / passe)`. Ainsi, elle n'est jamais négative.

Pourquoi c'est rapide : `numpy` traite tous les points d'un mois ensemble, au lieu d'un point après l'autre.

### `src/donnees/masques.py`, deux fonctions de plus
`vers_points` garde les 436 points utiles au lieu de 3 965. `vers_carte` fait l'inverse, pour dessiner.

### `src/science/execution.py`
`executer(modele, variable, methode)` fait tout : lire, apprendre, corriger cinq périodes, garder dans le cache.

## 5. Le problème de la pluie impossible

**D'où vient-il ?** La correction divise par la pluie du modèle passé. Au Sahara, elle est presque nulle. Exemple : ERA5 donne 3 mm, le modèle passé 0,05 mm, le modèle futur 10 mm. Résultat : 3 × (10 / 0,05) = **600 mm**. Absurde.

**La solution.** Le rapport est limité à 2. Le même exemple donne 3 × 2 = 6 mm. Ensuite, une sécurité : jamais plus de 2 fois le maximum observé à cet endroit.

**Pourquoi 2 ?** On a essayé six valeurs avec 7 modèles, en apprenant sur 1981-1990 et en contrôlant sur 1991-2000 :

| Limite du rapport | Erreur sur la pluie maximale annuelle (QDM) |
|---|:-:|
| aucune | 15,5 mm |
| 5 | 8,9 mm |
| 3 | 7,2 mm |
| **2** | **5,8 mm** |
| 1,5 | 4,9 mm |

1,5 semble un peu mieux. **Attention au piège :** dans le passé, le climat change peu, donc une limite serrée a toujours l'air meilleure. Mais la physique prévoit environ +7 % de pluie extrême par degré, soit +50 % à +6 °C. Avec 1,5, on bloquerait des hausses réelles. On garde 2, qui laisse une marge.

**Le futur n'a jamais servi à ce choix.** Sinon, on choisirait la réponse qui nous plaît.

**Le plafond agit-il trop souvent ?** Non : 1,8 % des jours de pluie avec QDM pour IPSL. Ce nombre est affiché à chaque calcul.

**Un défaut trouvé à l'étape 3.4.** Avec 50 quantiles, le dernier est 99 %. Au Sahara, presque toute la pluie tombe dans le dernier 1 % des jours : un tiers de cette pluie disparaissait. On a ajouté quatre niveaux très hauts (99 ; 99,5 ; 99,8 ; 99,95 %).

## 6. Les résultats, IPSL-CM6A-LR, SSP5-8.5, 2081-2100

| Méthode | Changement de `tasmax` | Changement de `pr` | Pluie maximale |
|---|:-:|:-:|:-:|
| Modèle brut | +5,74 °C | −65 % | 108 mm |
| EQM | +6,49 °C | −57 % | 147 mm |
| QDM | **+5,74 °C** | −60 % | 144 mm |

QDM garde exactement le réchauffement. EQM ajoute 0,75 °C : cela vient de la méthode, pas du climat.

## 7. Les tests

| Test | Ce qu'il empêche |
|---|---|
| Biais de 2 °C supprimé | Une correction qui ne corrige pas |
| +3 °C conservé par QDM | Un futur déformé |
| Accord avec `xsdba` | Une erreur dans notre code |
| Accord avec la version manuelle | Une erreur commune aux deux bibliothèques |
| Modèle presque sec, puis orage | Le retour des pluies de 1 000 mm |
| Cache refait si une donnée change | Un vieux résultat utilisé en silence |

## 8. Toutes les commandes de l'étape

| Commande | Ce qu'elle fait |
|---|---|
| `python scripts/verifier_etape.py 3.1` | Tous les contrôles de l'étape |
| `python scripts/corriger.py` | Corrige IPSL, ou relit le cache |
| `python scripts/corriger.py --modele EC-Earth3` | Corrige un autre modèle |

## 9. Une question résolue

Notre moteur et `xsdba` avaient un écart moyen de 0,2 °C avec EQM. Erreur ? Non. `xsdba` mélange en plus les corrections de deux mois voisins. L'écart est au changement de mois (0,37 °C), presque nul au milieu (0,01 °C). Sans ce mélange, les deux donnent le même résultat.

## 10. Ce qui n'est pas parfait

- Un petit saut est possible entre le dernier jour d'un mois et le premier du suivant.
- Chaque point est corrigé seul : deux points voisins peuvent devenir moins cohérents.
- Avec le plafond, un quantile de pluie ne peut pas plus que doubler dans le futur.

## 11. Le jury peut demander

**Pourquoi avoir réécrit une bibliothèque ?**
Pour la vitesse : `xsdba` est environ six fois plus lente. Elle reste notre témoin, et les tests prouvent l'accord.

**Votre plafond de pluie n'est-il pas arbitraire ?**
Il vient de données (1981-2000 seulement) et de la physique (+7 % par degré). Son effet est compté à chaque calcul.

**Que supposent EQM et QDM ?**
Que l'erreur du modèle reste la même dans le futur. C'est une vraie limite, à dire dans le rapport.

## 12. Vérifie que tu as compris

1. ERA5 passé 30 °C, modèle passé 28 °C, modèle futur 33 °C, même rang. Que donne QDM ?
2. Pourquoi multiplier au lieu d'additionner pour la pluie ?
3. D'où venaient les 1 625 mm ?
4. Pourquoi ne pas choisir le plafond en regardant le futur ?
5. Laquelle des deux méthodes garde le réchauffement du modèle ?

---
**Réponses :** 1. 30 + (33 − 28) = 35 °C. 2. Pour ne jamais obtenir de pluie négative. 3. D'une division par une pluie presque nulle. 4. On choisirait la réponse qui nous plaît, sans preuve. 5. QDM.
