# Étape 3.4 : les huit indicateurs et les changements futurs

> Phase 3 · 25 décembre 2026 · Fichiers : `src/science/indices.py`, `scripts/calculer_changements.py`, `tests/test_indices.py`

## 1. En une minute

« La température corrigée en 2090 » n'intéresse personne. « **64 jours de plus au-dessus de 35 °C** dans la région d'Agadir », tout le monde comprend. Cette étape transforme des millions de valeurs quotidiennes en huit indicateurs simples, calcule leur changement dans six zones, et dessine les premières cartes du futur.

## 2. Où on est dans le projet

```text
séries corrigées (3.1) + méthode choisie (3.2)
        │
        ▼
indicateur par an ─► moyenne de la période ─► moyenne de la zone ─► futur − passé
                                                                       │
                            cartes, tableau, puis les agents (phase 4) ◄┘
```

## 3. Les huit indicateurs

| Code | Question | Petit exemple |
|---|---|---|
| `TXmoy` | Fait-il plus chaud en moyenne ? | Moyenne des 365 jours |
| `TXx` | Quel est le jour le plus chaud ? | Le maximum de l'année |
| `TX35` | Combien de jours très chauds ? | 36, 34, 37 °C → 2 jours |
| `VCJ` | Combien de jours de vague de chaleur ? | 5 jours chauds de suite comptent 5 ; 2 jours comptent 0 |
| `PRtot` | Combien de pluie dans l'année ? | Somme des 365 jours |
| `R1` | Combien de jours de pluie ? | Jours avec au moins 1 mm |
| `CDD` | Combien de temps sans pluie ? | La plus longue série de jours secs |
| `RX1` | Quelle est la plus forte pluie ? | Le maximum en un jour |

### Le seuil de `VCJ`
Un jour chaud à Tanger n'est pas un jour chaud à Laâyoune. Le seuil est donc **local** : la valeur dépassée par 10 % des jours de mai à septembre, dans le passé, au même endroit. Il faut au moins 3 jours de suite.

## 4. Les notions à connaître

### Changement
Futur corrigé − passé corrigé, **même modèle, même méthode**. On ne compare jamais le futur d'un modèle avec ERA5 : les petites erreurs qui restent ne s'annuleraient pas.

### Le piège du pourcentage
Deux points : l'un passe de 2 à 6 mm (+200 %), l'autre de 498 à 249 mm (−50 %).

| Calcul | Résultat |
|---|:-:|
| Moyenne des pourcentages | +75 %, **absurde** |
| Rapport des moyennes : 255 / 500 | **−49 %**, juste |

Nous utilisons le second.

### Zone sèche
Dans le Sud saharien, il tombe 34 mm par an. Perdre 9 mm fait « −27 % » : cela semble énorme, mais 9 mm, c'est très peu. Sous 50 mm par an, on donne donc le changement en **mm**, avec une étiquette.

## 5. Ce qui a été fait, fichier par fichier

### `src/science/indices.py`

| Fonction | Rôle |
|---|---|
| `jours_en_serie` | Garde les jours qui font partie d'une série d'au moins 3 |
| `indices_annuels` | Les quatre indicateurs d'une variable, par an et par point |
| `calculer_indices` | Passé et quatre futurs, avec un cache |
| `changement` | Le nombre final, avec son unité |
| `carte_changement` | La même chose en chaque point |

On garde seulement les indicateurs annuels : quelques Mo, au lieu de plusieurs Go de données quotidiennes.

### `scripts/calculer_changements.py`
Fait tout pour un modèle : choix de la méthode, indicateurs, tableau, trois cartes.

## 6. Les résultats, IPSL-CM6A-LR

**Le passé corrigé ressemble à ERA5**, moyenne des six zones :

| Indicateur | ERA5 | Corrigé |
|---|:-:|:-:|
| `TXmoy` | 25,6 °C | 25,6 °C |
| `TX35` | 41,0 jours | 41,0 jours |
| `PRtot` | 222 mm | 220 mm |
| `RX1` | 22,7 mm | 22,3 mm |

**Le futur, SSP5-8.5, 2081-2100 :**

| Zone | Température | Jours > 35 °C | Pluie |
|---|:-:|:-:|:-:|
| Rif et Nord | +5,9 °C | +56 jours | −67 % |
| Casablanca-Settat | +6,1 °C | +54 jours | −71 % |
| Marrakech-Haut Atlas | +7,1 °C | +75 jours | −57 % |
| Souss-Massa | +5,9 °C | +64 jours | −63 % |
| Oriental | +7,4 °C | +91 jours | −56 % |
| Sud saharien | +4,6 °C | +74 jours | −9 mm, zone sèche |

**Attention :** IPSL est l'un des modèles les plus sensibles. Un seul modèle ne donne pas l'incertitude. Avec cinq modèles, à l'étape 6.2, on aura un intervalle.

### Lire les cartes
- `6_changement_tasmax.png` : l'intérieur se réchauffe plus que la côte, car l'océan se réchauffe lentement.
- `7_changement_jours_chauds.png` : le plus fort changement est autour de Marrakech et Ouarzazate.
- `8_changement_pluie.png` : tout le nord devient plus sec. Le gris veut dire « trop sec pour un pourcentage ».

## 7. Les tests

| Test | Ce qu'il empêche |
|---|---|
| 5 jours chauds → 5 ; 2 jours → 0 | Une fausse vague de chaleur |
| Année sans pluie → `CDD` = 365 | Un comptage faux |
| +200 % et −50 % → −49 % | Le piège du pourcentage |
| Zone à 30 mm → changement en mm | Un pourcentage trompeur |
| Six indicateurs comparés à `xclim` | Une erreur dans nos formules |

`xclim` est une bibliothèque de référence pour les indicateurs climatiques. Nos résultats sont identiques.

## 8. Toutes les commandes de l'étape

| Commande | Ce qu'elle fait |
|---|---|
| `python scripts/verifier_etape.py 3.4` | Tous les contrôles de l'étape |
| `python scripts/calculer_changements.py` | Tableau et cartes d'IPSL |

## 9. Deux erreurs trouvées

**La pluie perdue du Sahara.** Le passé corrigé donnait 24 mm par an dans le Sud, contre 37 dans ERA5. Pourquoi ? Notre dernier quantile était 99 %, et dans le désert presque toute la pluie tombe dans le dernier 1 % des jours. Avec quatre niveaux plus hauts, on obtient 34 mm. Les scores des étapes 3.1 à 3.3 ont été refaits, et QDM est maintenant choisie aussi pour la pluie.

**Leçon :** toujours comparer le passé corrigé à ERA5, indicateur par indicateur. Le score global était bon et cachait ce défaut.

**La saison sèche coupée en deux.** Le plan comptait `CDD` de septembre à août. Mais la saison sèche va de mai à octobre : couper au 1er septembre raccourcit la série jusqu'à 29 jours. On utilise l'année civile.

## 10. Ce qui n'est pas parfait

- Un seul modèle pour l'instant.
- `VCJ` utilise seulement la température maximale, pas la chaleur de la nuit ni l'humidité.
- Une série sèche à cheval sur le 31 décembre est coupée.

## 11. Le jury peut demander

**Pourquoi 35 °C ?**
C'est un seuil simple et parlant. `VCJ` le complète avec un seuil local.

**Pourquoi la côte se réchauffe-t-elle moins ?**
L'océan se réchauffe plus lentement que la terre, et la brise rafraîchit la côte.

**Pourquoi pas de pourcentage dans le Sud ?**
Un pourcentage sur une quantité minuscule impressionne sans informer.

**Ces chiffres sont-ils une prévision ?**
Non. Ce sont des projections : ce qui se passerait **si** les émissions suivent ce scénario, **selon** ce modèle.

## 12. Vérifie que tu as compris

1. Trois jours à 36, 36 et 34 °C : combien pour `TX35` ?
2. Il pleut 100 mm dans le passé et 60 mm dans le futur. Changement ?
3. Pourquoi soustraire le passé **corrigé**, et pas ERA5 ?
4. Que veut dire le gris sur la carte de pluie ?
5. Pourquoi un seul modèle ne suffit-il pas ?

---
**Réponses :** 1. 2. 2. −40 %. 3. Pour que les erreurs restantes s'annulent. 4. Moins de 50 mm par an : un pourcentage n'aurait pas de sens. 5. On ne connaît pas l'incertitude.
