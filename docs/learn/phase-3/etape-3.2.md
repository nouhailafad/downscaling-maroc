# Étape 3.2 : validation, barrières et scores

> Phase 3 · 25 décembre 2026 · Fichiers : `src/science/validation.py`, `src/science/choix.py`, `src/science/metriques.py`, `scripts/valider.py`, `tests/test_validation.py`, `tests/test_choix.py`

## 1. En une minute

Nous avons deux méthodes de correction. Laquelle est la meilleure ? On les teste sur des années qu'elles **n'ont jamais vues**, et on leur donne un score. Mais un bon score ne suffit pas : une méthode qui change le réchauffement futur est **refusée**, même si elle est très bonne sur le passé.

## 2. Où on est dans le projet

```text
moteur (3.1) ─► validation.py ─► tableau des scores ─► agent Downscaler (4.3)
                    │                              └─► choix.py : règle par défaut
                    └─► barrières : accepté ou refusé
```

## 3. Les notions à connaître

### Apprentissage et test
- **C'est quoi ?** On apprend sur certaines années, on vérifie sur d'autres.
- **Image :** un examen avec les mêmes questions que l'exercice corrigé ne prouve rien. Il faut de **nouvelles** questions.

### Fuite de données
- **C'est quoi ?** Des informations du test se glissent dans l'apprentissage. Le score devient trop beau, et faux.
- **Notre preuve :** un test remplace toutes les années de test par 999. Ce que la méthode a appris ne change pas du tout.

### Découpage en blocs
On ne se contente pas d'un seul essai. Quatre découpages :

| Découpage | Apprendre | Tester |
|---|---|---|
| récent | 1981-2000 | 2001-2014 |
| bloc 1 | 1992-2014 | 1981-1991 |
| bloc 2 | 1981-1991 et 2003-2014 | 1992-2002 |
| bloc 3 | 1981-2002 | 2003-2014 |

### Compétence
- **Formule :** `1 − erreur de la méthode / erreur de l'interpolation`.
- **Exemple :** l'interpolation se trompe de 2,87 °C, QDM de 0,50 °C. Compétence : 1 − 0,50 / 2,87 = **0,83**. QDM supprime donc 83 % de l'erreur.
- 1 = parfait, 0 = inutile, négatif = pire que rien.

### Barrière
- **C'est quoi ?** Une condition obligatoire. Une seule barrière ratée, et la méthode est refusée.
- **Score ou barrière ?** Le score compare, la barrière élimine. Une voiture très rapide mais sans freins est refusée, malgré sa vitesse.

## 4. Ce que l'on mesure

| Mesure | Poids | Question |
|---|:-:|---|
| Biais saisonnier | 35 % | La moyenne de chaque saison est-elle juste ? |
| Distribution | 35 % | Les jours froids, moyens et chauds sont-ils justes ? |
| Extrêmes | 30 % | `tasmax` : jour le plus chaud, jours au-dessus de 35 °C. `pr` : plus forte pluie, plus longue série sèche |

| Barrière | `tasmax` | `pr` |
|---|:-:|:-:|
| Compétence minimale | 0,30 | 0,15 |
| Changement futur déformé, au plus | 0,3 °C | 10 points |
| Fréquence des jours humides, écart au plus | | 5 points |
| Valeur maximale | 60 °C | 500 mm |

La limite est plus souple pour la pluie, car elle est beaucoup plus difficile à corriger.

## 5. Ce qui a été fait, fichier par fichier

### `src/science/validation.py`
- `decoupages()` : les quatre découpages. Des années communes déclenchent une erreur.
- `mesurer_decoupage` : apprendre, corriger les années de test, mesurer les erreurs.
- `valider` : fait les quatre, calcule la déformation du futur, garde le résultat dans le cache.
- `barrieres` : renvoie la liste des échecs, en français. L'agent la lira telle quelle.
- `tableau_scores` : une ligne par méthode, en moyenne sur les modèles.

### `src/science/choix.py`
La **règle par défaut** : parmi les méthodes acceptées, le meilleur score. Si deux scores sont à moins de 0,03, celle qui déforme le moins le futur. Si aucune n'est acceptée, l'interpolation, avec un avertissement.

## 6. Les résultats, IPSL-CM6A-LR

| Variable | Méthode | Score | Signal déformé | Décision |
|---|---|:-:|:-:|---|
| `tasmax` | EQM | 0,84 | **0,64 °C** | refusé |
| `tasmax` | QDM | 0,84 | 0,00 °C | **choisi** |
| `pr` | EQM | 0,54 | 3,0 points | **choisi**, de très peu |
| `pr` | QDM | 0,56 | 3,3 points | accepté |

Avec les mêmes scores, EQM et QDM semblent équivalents. **La barrière voit la différence** : EQM ajoute 0,64 °C de réchauffement qui n'existe pas dans le modèle.

En nombres simples : les jours au-dessus de 35 °C étaient faux de 26 jours par an avant correction, et de 5 jours après.

## 7. Les tests

| Test | Ce qu'il empêche |
|---|---|
| Années de test remplacées par 999 | Une fuite de données |
| Chaque année testée une seule fois par les blocs | Un découpage mal fait |
| Extrêmes calculés à la main | Une formule fausse |
| Neuf cas de barrières | Une méthode acceptée ou refusée à tort |
| Meilleur score mais signal faux → refusé | Un choix guidé seulement par le score |
| Aucune méthode acceptée → interpolation et alerte | Un résultat douteux présenté comme bon |

## 8. Toutes les commandes de l'étape

| Commande | Ce qu'elle fait |
|---|---|
| `python scripts/verifier_etape.py 3.2` | Tous les contrôles de l'étape |
| `python scripts/valider.py` | Tableaux d'IPSL |
| `python scripts/valider.py --modeles EC-Earth3 GFDL-ESM4` | Tableaux pour d'autres modèles |

Le tableau pour le rapport est dans `docs/rendu/tableaux/`.

## 9. Les choix, et les autres possibilités

- **Le pire des quatre futurs**, pas la moyenne : une méthode ne doit tromper dans aucun scénario.
- **Les seuils ont été écrits avant les calculs.** Les changer après avoir vu les résultats serait de la triche.

## 10. Ce qui n'est pas parfait

- On teste sur le passé. Personne ne peut tester sur 2081-2100.
- Pour la pluie, environ la moitié de l'erreur reste.
- La limite du rapport de pluie (étape 3.1) a été choisie sur 1981-2000. Le découpage « récent » reste entièrement neuf, mais deux blocs testent sur ces années : leur score de pluie est peut-être un peu optimiste.
- Pour la pluie d'IPSL, EQM et QDM sont presque à égalité : le choix pourrait changer avec d'autres modèles.

## 11. Le jury peut demander

**Pourquoi refuser EQM alors qu'il a le même score ?**
Le score regarde le passé. Notre but est le futur, et EQM y ajoute 0,64 °C qui vient de la méthode, pas du climat.

**Comment prouvez-vous qu'il n'y a pas de fuite de données ?**
Un test remplace toutes les années de test par des valeurs absurdes. Les paramètres appris restent identiques, au bit près.

**Pourquoi la pluie est-elle moins bonne ?**
Elle est rare, très locale, et les modèles mondiaux la simulent mal. Nous le disons clairement, et la limite est différente.

**Avez-vous choisi les seuils pour obtenir ce résultat ?**
Non. Ils sont dans `config.yaml` depuis le premier commit, et l'historique Git le montre.

## 12. Vérifie que tu as compris

1. L'erreur passe de 4 °C à 1 °C. Quelle est la compétence ?
2. Une méthode a un score de 0,95 et déforme le futur de 0,9 °C. Que fait-on ?
3. Qu'est-ce qu'une fuite de données ?
4. Pourquoi quatre découpages au lieu d'un ?
5. Que fait la règle si aucune méthode n'est acceptée ?

---
**Réponses :** 1. 1 − 1/4 = 0,75. 2. On la refuse. 3. Le test influence l'apprentissage, et le score devient faux. 4. Un seul essai peut être de la chance. 5. Elle garde l'interpolation et ajoute un avertissement.
