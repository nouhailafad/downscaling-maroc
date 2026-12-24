# Étape 2.2 : terre, zones et premières cartes

> Phase 2 · 25 décembre 2026 · Fichiers : `src/donnees/masques.py`, `src/donnees/climatologie.py`, `src/rapport/cartes.py`, `scripts/cartes_controle.py`, `src/donnees/ressources/trait_de_cote.geojson`, `tests/test_masques.py`, `tests/test_cartes.py`

## 1. En une minute

Avant de corriger quoi que ce soit, il faut répondre à deux questions. **Où calcule-t-on ?** Sur la terre, dans nos six zones, pas dans l'océan. **Est-ce que les données ressemblent au vrai Maroc ?** On dessine cinq images et on regarde : la côte est-elle fraîche en été ? L'Atlas est-il plus frais que la plaine ? Pleut-il plus dans le Rif que dans le Sud ?

## 2. Où on est dans le projet

```text
données préparées (2.1) ─► masques.py ──────► où calculer
                        └► climatologie.py ─► climat moyen, mois par mois
                                  └─────────► cartes.py ─► 5 images
                                                             ensuite : 2.3 noter les modèles
```

## 3. Les notions à connaître

### Masque
- **C'est quoi ?** Un tableau de vrai ou faux, de la même forme que la carte. Vrai = on garde le point.
- **Exemple :** `[25, 21, 19]` avec le masque `[vrai, vrai, faux]` donne la moyenne de 25 et 21, donc 23.

### Climatologie
- **C'est quoi ?** Le climat moyen d'un lieu, calculé sur beaucoup d'années. Ici : 34 ans, mois par mois.
- **Météo ou climat ?** « 41 °C hier à Marrakech », c'est la météo. « 35 °C en moyenne en juillet », c'est le climat.

### Moyenne pondérée
- **C'est quoi ?** Une moyenne où certains points comptent plus.
- **Pourquoi ici ?** Vers le nord, une case de 0,25° est plus étroite. Elle compte donc un peu moins.

### Résolution
- **C'est quoi ?** La taille d'une case. ERA5 : environ 25 km. IPSL : environ 140 × 240 km.
- **À voir sur l'image 4 :** dans IPSL, l'Atlas n'existe presque pas. C'est la raison d'être du downscaling.

### Trait de côte
- **C'est quoi ?** La ligne entre la terre et la mer. Notre fichier vient de Natural Earth, une source libre. Il ne contient **aucune frontière**.

## 4. Ce qui a été fait, fichier par fichier

### `src/donnees/masques.py`

| Fonction | Résultat |
|---|---|
| `masque_terre()` | Vrai si le centre de la case est sur la terre |
| `masque_zone("souss_massa")` | Points de terre d'une zone |
| `points_utiles()` | Points de terre des six zones réunies : 436 |
| `moyenne_masque(da, masque)` | Moyenne pondérée sur ces points |

### `src/donnees/climatologie.py`
- `climatologie("ERA5", "tasmax")` : 12 cartes, une par mois.
- `moyenne_annuelle` : pour la pluie, le **total** de l'année ; pour la température, la **moyenne**. Janvier compte 31 jours, février 28.

### `src/rapport/cartes.py`

```python
carte({"Janvier": a, "Juillet": b}, "tasmax", "Titre", chemin)
```
- Les cartes d'une même image partagent **la même échelle**. Sinon, le même rouge voudrait dire 30 °C à gauche et 45 °C à droite.
- Chaque variable a ses couleurs : jaune à rouge pour la chaleur, bleu pour la pluie, brun à vert pour un changement de pluie.
- La mer reste grise.

### `scripts/cartes_controle.py`
Dessine les cinq images et vérifie quatre repères de géographie avec des nombres.

## 5. Les cinq images

| Image | Ce qu'il faut voir |
|---|---|
| `1_zones.png` | Six rectangles qui ne se touchent pas, et les points utilisés |
| `2_tasmax_era5.png` | Côte atlantique fraîche en juillet, Atlas plus frais que les plaines, Sahara très chaud |
| `3_pluie_era5.png` | Beaucoup de pluie dans le Rif et l'Atlas, presque rien au Sud |
| `4_modeles_bruts.png` | IPSL trop grossier ; MIROC6 beaucoup trop chaud |
| `5_cycles_annuels.png` | Chaque modèle comparé à ERA5. MIROC6 est loin au-dessus |

## 6. Les bibliothèques

| Nom | C'est quoi | Pourquoi celle-ci |
|---|---|---|
| `shapely` | Géométrie : ce point est-il dans ce polygone ? | Rapide, déjà installée avec `regionmask` |
| `matplotlib` | Dessine les cartes | Fonctionne sans Internet |

## 7. Les tests

| Test | Ce qu'il empêche |
|---|---|
| Marrakech sur la terre, large de Casablanca en mer | Une moyenne mélangée avec l'océan |
| Zones non vides et séparées | Un point compté deux fois |
| Zones loin des pays voisins | Des chiffres « du Maroc » calculés ailleurs |
| Moyenne pondérée calculée à la main | Une formule fausse |
| 20 °C clair et 40 °C foncé dans la même image | Deux échelles différentes |

## 8. Toutes les commandes de l'étape

| Commande | Ce qu'elle fait |
|---|---|
| `python scripts/verifier_etape.py 2.2` | Tous les contrôles de l'étape |
| `python scripts/cartes_controle.py` | Redessine les cinq images |

Les images sont dans `docs/rendu/figures/`.

## 9. Erreurs rencontrées

**La zone « Sud saharien » était fausse.** Sur ses 725 points de terre, 280 étaient en Mauritanie, soit 39 %. La zone « Oriental » dépassait en Algérie, et le Rif recouvrait un morceau de l'Oriental. Les rectangles ont été réduits. Sans la carte, personne ne l'aurait vu : **aucun message d'erreur ne prévient dans ce cas.**

**Agadir semblait presque aussi chaude que Marrakech.** La case d'ERA5 la plus proche de la ville est centrée dans les terres. La case voisine, sur la côte, donne 28 °C contre 35 °C à Marrakech. Un résultat de zone est donc plus sûr qu'un résultat de ville.

## 10. Ce qui n'est pas parfait

- Nos zones sont des rectangles, pas les vraies régions administratives.
- Près des côtes, 25 km restent trop grossiers.
- ERA5 est une réanalyse, pas une mesure directe.

## 11. Le jury peut demander

**Pourquoi des rectangles et pas les régions officielles ?**
Un rectangle est simple à vérifier et ne dépend d'aucun fond de carte. Nos rectangles évitent les pays voisins et ne se recouvrent pas.

**Pourquoi n'y a-t-il pas de frontières sur vos cartes ?**
Le projet étudie le climat, pas les limites politiques. Nous montrons seulement la côte et quelques villes.

**Pourquoi ne pas utiliser directement les modèles mondiaux ?**
L'image 4 le montre : une case d'IPSL mesure environ 140 sur 240 km. Agadir, Marrakech et l'Atlas y sont mélangés.

## 12. Vérifie que tu as compris

1. Que contient un masque ?
2. Quelle différence entre météo et climatologie ?
3. Pourquoi garder la même échelle pour deux cartes voisines ?
4. Pourquoi avoir réduit la zone « Sud saharien » ?
5. Pour la pluie, prend-on la moyenne ou le total de l'année ?

---
**Réponses :** 1. Des vrai et des faux, un par point. 2. La météo est un jour précis, la climatologie est une moyenne sur beaucoup d'années. 3. Pour que la même couleur veuille dire la même valeur. 4. 39 % de ses points de terre étaient en Mauritanie. 5. Le total.
