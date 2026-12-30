# Étape 9.1 : quatre périodes, de 2021 à 2100

> Phase 9 · 30 décembre 2026 · Fichiers : `notebooks/periodes_colab.ipynb`, `config.yaml`, `src/periodes.py`, `src/science/execution.py`, `src/agents/demandes.py`, `src/agents/redacteur.py`, `src/rapport/`, `src/interface/resultats.py`, `tests/test_periodes.py`

## 1. En une minute

La version 1.0 connaissait deux périodes : 2041-2060 et 2081-2100. À la question « et en 2030 ? », elle répondait « pas de données ». On ajoute 2021-2040 et 2061-2080. Il n'y a plus de trou entre 2021 et 2100, et les anciens résultats n'ont pas bougé d'un seul chiffre.

## 2. Où on est dans le projet

```
Colab ─► 96 fichiers ─► contrôle ─► correction ─► indicateurs ─► faits ─► rapport et application
                                                                 192 ─► 384
```

Les agents et les méthodes sont les mêmes. Seule la liste des périodes a changé, et tout ce qui comptait sur « deux » a été relu.

## 3. Les notions à connaître

### Période de climat
- **C'est quoi ?** Une moyenne sur vingt ans.
- **Pourquoi ici ?** Une seule année peut être chaude ou froide par hasard. Vingt ans montrent la tendance.
- **Exemple.** « 2030 » veut dire « la moyenne de 2021 à 2040 », pas l'année 2030.

### Raccord
- **C'est quoi ?** L'endroit où un fichier finit et où le suivant commence : le 31 décembre 2040, puis le 1er janvier 2041.
- **Pourquoi ici ?** Si un fichier venait d'une autre version du modèle, on verrait un saut. On a mesuré l'écart entre ces deux jours : il est normal pour tous les modèles.

### Non-régression
- **C'est quoi ?** Vérifier qu'un ajout n'a rien cassé.
- **Exemple.** On a comparé les 4 032 anciens changements avec les nouveaux : 0 différence.

### Graine
- **C'est quoi ?** Un numéro qui fixe un tirage au hasard. Même graine, même tirage.
- **Pourquoi ici ?** On ajoute un bruit minuscule aux jours sans pluie. Avant, le numéro dépendait de la place de la période dans la liste. En ajoutant 2021-2040 au début, tous les numéros auraient changé, et les résultats aussi. Le numéro est maintenant attaché à la période.

### Protocole gelé
- **C'est quoi ?** Les règles sont écrites avant de voir les résultats.
- **Pourquoi ici ?** On change les périodes, donc l'empreinte des règles change. On l'a gelée de nouveau **avant** de calculer. Les seuils, les modèles et les méthodes sont les mêmes.

## 4. Ce qui a été fait, fichier par fichier

### `config.yaml`
```yaml
futurs:
  "2021-2040": [2021, 2040]
  "2041-2060": [2041, 2060]
  "2061-2080": [2061, 2080]
  "2081-2100": [2081, 2100]
```

### `src/periodes.py`, nouveau
Une seule règle pour tout le programme : quelle période contient une année, quels mots désignent une période, quelles périodes citer.

| Dans la question | Période étudiée |
|---|---|
| « en 2030 » | 2021-2040 |
| « entre 2030 et 2080 » | 2021-2040, 2041-2060 et 2061-2080 |
| « dans les prochaines années » | 2021-2040 |
| « fin de siècle » | 2081-2100 |
| rien | les quatre |
| « en 2015 » | refusée, avec la liste des périodes |

### Le rapport
- Le texte cite la période la plus proche et la plus lointaine. Une phrase dit que les autres sont en tableau.
- Une page n'a la place que pour quatre colonnes de valeurs : chaque variable a donc deux tableaux.

### L'application
Avec quatre périodes, le tableau des régions montre l'évolution dans le temps pour le scénario choisi.

## 5. Ce que les nouvelles périodes apprennent

Température maximale moyenne, de la zone qui change le moins à celle qui change le plus :

| Scénario | 2021-2040 | 2041-2060 | 2061-2080 | 2081-2100 |
|---|---|---|---|---|
| SSP2-4.5 | +0,9 à +1,6 °C | +1,6 à +2,4 °C | +2,0 à +2,7 °C | +2,3 à +3,1 °C |
| SSP5-8.5 | +1,0 à +1,4 °C | +1,8 à +2,6 °C | +2,8 à +4,0 °C | +4,4 à +5,6 °C |

- **Avant 2040**, les deux scénarios donnent presque la même chaleur. Les émissions n'ont pas encore eu le temps de faire une différence.
- **Après 2060**, ils se séparent. Le poids du scénario dans les différences passe de 2 % à 65 %.
- **La pluie** reste incertaine au début : en 2021-2040, le changement est petit, et les modèles ne sont pas toujours d'accord sur le signe.

## 6. Les tests

| Test | Ce qu'il empêche |
|---|---|
| Les périodes se suivent sans trou | Une année oubliée |
| Chaque futur garde sa graine | Des anciens résultats qui changent en silence |
| Un tableau a quatre colonnes au plus, et aucun fait n'est perdu | Une page illisible, ou un nombre oublié |
| « puis » ne remonte jamais le temps | « en 2081-2100, puis en 2021-2040 » |
| Deux sources presque égales sont citées ensemble | « surtout du modèle » avec 44 % contre 43 % |

## 7. Toutes les commandes de l'étape

| Commande | Ce qu'elle fait |
|---|---|
| `python scripts/verifier_installation.py` | Compte les fichiers : `futurs 16/16` |
| `python scripts/preparer_donnees.py` | Contrôle et prépare les nouveaux fichiers seulement |
| `python scripts/calcul_complet.py` | Refait les calculs, puis les compare à la référence |
| `python scripts/preparer_demo.py` | Refait la démonstration, avec Gemini |
| `python scripts/experiences.py` | Refait les expériences de l'étape 8.1 |
| `python scripts/compter_sens.py` | Compte les « augmente » et « diminue » écrits quand le signe est incertain |
| `python scripts/verifier_etape.py 9.1` | Les quatre premières commandes, puis les tests, deux rapports et l'application |

## 8. Les choix, et les autres possibilités

| Choix | Autre possibilité | Pourquoi |
|---|---|---|
| Des périodes de 20 ans | Une valeur par année | Une année seule ne dit rien du climat |
| Quatre périodes par défaut | Demander à l'utilisateur | Une réponse complète, et rien à préciser |
| 2015-2020 téléchargé, mais pas étudié | En faire une période | Six ans, c'est trop court |

## 9. Erreurs rencontrées

| Symptôme | Cause | Solution |
|---|---|---|
| Des moyennes étranges dans Colab : 9,38 °C au lieu de 26,54 °C | Le programme additionnait des millions de nombres peu précis (`float32`) | Calculer la moyenne en `float64`. Les données étaient justes |
| Le rapport disait « surtout du modèle » pour 44 % contre 43 % | Ce cas n'existait pas avec deux périodes | Citer les deux sources |
| Une expérience injuste pour le prompt unique | Sa consigne citait encore deux périodes | Lire les périodes dans `config.yaml`, et refaire la mesure |
| Des nombres qui se touchent sous une carte | Une figure avec une seule carte est étroite | Écrire un nombre sur deux |

## 10. Ce qui n'est pas parfait

- Un seul prompt qui reçoit nos résultats recopie les nombres aussi bien que les agents : 1344 sur 1344. Il est moins prudent : il affirme une hausse ou une baisse pour 25 signes incertains sur 86, les agents pour 0 sur 33.
- Le texte ne cite que deux périodes sur quatre. Les autres sont dans les tableaux.
- En 2021-2040, une partie du changement peut venir du hasard du climat, et on n'a qu'une simulation par modèle.

## 11. Le jury peut demander

**Pourquoi pas une valeur pour chaque année ?** Une projection ne dit pas le temps d'une année précise. Elle dit la tendance.

**Pourquoi les résultats de 2050 n'ont-ils pas changé ?** Chaque période est corrigée à part, à partir du même apprentissage sur 1981-2014. Ajouter une période ne touche pas aux autres.

**Vous avez changé les règles après les résultats ?** Non. Les seuils et les méthodes sont les mêmes. Seules les périodes sont ajoutées, et le nouveau gel est daté et expliqué dans `DECISIONS.md`.

**Que manque-t-il entre 2014 et 2021 ?** Les fichiers existent, mais six ans ne suffisent pas pour une moyenne de climat.

## 12. Vérifie que tu as compris

1. Que veut dire « 2030 » dans un rapport ?
2. Pourquoi les deux scénarios se ressemblent-ils avant 2040 ?
3. À quoi sert une graine ?
4. Combien de nombres anciens ont changé ?
5. Pourquoi le texte ne cite-t-il que deux périodes ?

---
**Réponses :** 1. La moyenne de 2021 à 2040. 2. Les émissions n'ont pas encore eu le temps de faire une différence. 3. À obtenir le même tirage au hasard à chaque fois. 4. Aucun, sur 4 032. 5. Pour rester court ; les tableaux donnent les quatre.
