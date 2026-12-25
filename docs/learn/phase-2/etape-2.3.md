# Étape 2.3 : noter les huit modèles

> Phase 2 · 25 décembre 2026 · Fichiers : `src/donnees/notation.py`, `scripts/noter_modeles.py`, `tests/test_notation.py`

## 1. En une minute

Nous avons huit modèles mondiaux, mais nous en utiliserons cinq. Lesquels ? On compare chaque modèle à ERA5 sur le passé, de 1981 à 2014. Cinq critères donnent une note. Plus tard, l'agent **Collecteur** lira ce tableau pour choisir.

## 2. Où on est dans le projet

```text
climatologies et masques (2.2) ─► notation.py ─► notation.csv ─► agent Collecteur (4.2)
                                             └─► notation.md  ─► rapport écrit
```

## 3. Les notions à connaître

### Corrélation spatiale
- **C'est quoi ?** Un nombre entre −1 et 1. Il dit si deux cartes ont le même **dessin** : chaud aux mêmes endroits, humide aux mêmes endroits.
- **Exemple :** un modèle partout trop chaud de 10 °C, mais avec le bon dessin, a une corrélation de 1. La corrélation ne voit donc pas le biais.

### Tendance
- **C'est quoi ?** La pente de la droite qui suit le mieux les années.
- **Exemple :** ERA5 donne +0,35 °C par décennie dans nos zones. En 34 ans, cela fait environ +1,2 °C.

### Sensibilité climatique
- **C'est quoi ?** Le réchauffement de la planète si le CO₂ double, selon un modèle. INM : 1,9 °C. IPSL : 4,6 °C.
- **Pourquoi ici ?** Si on choisit seulement des modèles sensibles, le futur paraît trop sûr et trop chaud. Il faut de la **diversité**.

### Score relatif
- **C'est quoi ?** Le meilleur du groupe reçoit 1, le moins bon 0. Le score classe les modèles entre eux. **Il ne dit pas qu'un modèle est parfait.**

## 4. Le calcul

| Critère | Poids | Question |
|---|:-:|---|
| Cycle de `tasmax` | 25 % | Les 12 mois ont-ils la bonne température ? |
| Cycle de `pr` | 25 % | Pleut-il au bon moment de l'année ? |
| Carte de `tasmax` | 20 % | Le chaud est-il au bon endroit ? |
| Carte de `pr` | 20 % | La pluie est-elle au bon endroit ? |
| Tendance de `tasmax` | 10 % | Le modèle se réchauffe-t-il comme ERA5 ? |

La tendance pèse peu : sur 34 ans, le hasard naturel du climat la change beaucoup.

## 5. Ce qui a été fait, fichier par fichier

### `src/donnees/notation.py`

- `erreur_cycle` : écart absolu sur 12 mois, **zone par zone**. Sinon le Sud, qui a 184 points sur 436, déciderait presque seul.
- `correlation_carte` et `tendance` : les deux autres mesures.
- `noter` : transforme les mesures en notes de 0 à 1.

```python
t[f"note_{critere}"] = ((v - bas) / (haut - bas)).clip(0, 1)
```
`bas` est le moins bon, `haut` le meilleur. Un modèle au milieu reçoit 0,5.

### `scripts/noter_modeles.py`
Affiche le tableau et l'écrit deux fois : en CSV pour l'agent, en Markdown pour le rapport.

## 6. Les résultats

| Modèle | Statut | Score | Remarque |
|---|---|:-:|---|
| EC-Earth3 | `ok` | 0,88 | Meilleur cycle de température et meilleures cartes, mais se réchauffe trop vite |
| GFDL-ESM4 | `ok` | 0,84 | Très proche du premier, meilleur cycle de pluie |
| MRI-ESM2-0 | `suspect` | 0,68 | Un peu trop chaud |
| MPI-ESM1-2-HR | `ok` | 0,52 | Bonne température, pluie trop faible |
| NorESM2-MM | `ok` | 0,46 | Cycle de pluie le moins bon |
| IPSL-CM6A-LR | `ok` | 0,34 | Trop froid, mais très sensible : utile pour la diversité |
| MIROC6 | `casse` | 0,30 | Refusé à l'étape 2.1 |
| INM-CM5-0 | `ok` | 0,19 | Le moins bon des modèles utilisables, mais le moins sensible |

## 7. Les tests

| Test | Ce qu'il empêche |
|---|---|
| +3 en été et −3 en hiver donnent 3, pas 0 | Un mauvais modèle qui semble parfait |
| Un modèle égal à ERA5 est premier | Un classement à l'envers |
| Même mesure pour tous | Une division par zéro |
| Un modèle refusé ne fixe pas l'échelle | Le piège MIROC6, voir plus bas |
| Un modèle sans données reste dans le tableau | Un modèle qui disparaît sans explication |

## 8. Toutes les commandes de l'étape

| Commande | Ce qu'elle fait |
|---|---|
| `python scripts/verifier_etape.py 2.3` | Tous les contrôles de l'étape |
| `python scripts/noter_modeles.py` | Refait le tableau |

## 9. Le piège rencontré

MIROC6 a une erreur de 7,0 °C ; les autres ont entre 0,9 et 2,7 °C. Si MIROC6 reçoit 0 et fixe l'échelle, les sept autres reçoivent presque tous entre 0,7 et 1 : leurs différences disparaissent. Dans ce cas, GFDL-ESM4 passait même premier.

**Solution :** les modèles refusés ne fixent pas l'échelle.

**Leçon :** un classement dépend aussi de la façon de compter. C'est pourquoi les mesures brutes sont toujours affichées à côté du score.

## 10. Ce qui n'est pas parfait

- Les poids de 25, 20 et 10 % sont un choix, pas une vérité. EC-Earth3 et GFDL-ESM4 sont presque à égalité.
- Il reste 7 modèles utilisables, et il en faut 5 plus 2 remplaçants : il n'y a pas de marge.

## 11. Le jury peut demander

**Le meilleur modèle sur le passé est-il le meilleur pour le futur ?**
Non, pas forcément. EC-Earth3 est premier, mais il s'est réchauffé presque deux fois plus vite qu'ERA5. C'est pourquoi on garde plusieurs modèles.

**Pourquoi garder IPSL, qui est sixième ?**
Son biais sera corrigé, et il représente les modèles très sensibles. Pour le socle, un seul modèle suffit à construire et tester toute la chaîne.

**Pourquoi ne pas laisser l'agent calculer la note ?**
Le code calcule, l'agent décide. L'agent reçoit un tableau exact et doit justifier son choix avec ces nombres.

## 12. Vérifie que tu as compris

1. Un modèle est partout trop chaud de 5 °C avec le bon dessin. Quelle est sa corrélation ?
2. Que veut dire un score de 1 ?
3. Pourquoi calculer l'erreur du cycle zone par zone ?
4. Pourquoi MIROC6 ne fixe-t-il pas l'échelle ?
5. Pourquoi vouloir des modèles de sensibilités différentes ?

---
**Réponses :** 1. 1. 2. Le meilleur du groupe sur tous les critères. 3. Pour que la plus grande zone ne domine pas. 4. Son erreur énorme cacherait les différences entre les autres. 5. Pour ne pas sous-estimer l'incertitude du futur.
