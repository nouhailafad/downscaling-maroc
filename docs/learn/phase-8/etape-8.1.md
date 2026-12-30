# Étape 8.1 : les expériences

> Phase 8 · 27 décembre 2026 · Fichiers : `evaluation/exactitude.py`, `evaluation/experiences.py`, `evaluation/prompts/`, `scripts/experiences.py`, `tests/test_experiences.py`

> **Depuis l'étape 9.1**, les expériences ont été refaites avec quatre périodes. Les nouveaux nombres sont dans `EVALUATION.md`, partie 3. Cette fiche décrit la première mesure.

## 1. En une minute

Question honnête : les agents servent-ils à quelque chose ? On pose les mêmes trois demandes à plusieurs systèmes, et on mesure tout de la même façon. Un résultat décevant est gardé et expliqué.

## 2. Où on est dans le projet

Le système est fini et il résiste aux pannes (7.3). Ici, on ne l'améliore pas : on le **mesure**.

```
3 demandes ─► agents ───────────────┐
           ─► pipeline fixe ────────┤
           ─► un prompt sans données┤─► même contrôle ─► tableau
           ─► un prompt + résultats ┘
```

## 3. Les notions à connaître

### Expérience comparative
- **C'est quoi ?** On compare deux systèmes en changeant une seule chose.
- **Pourquoi ici ?** « Les agents marchent bien » ne veut rien dire sans comparaison.
- **Exemple.** Agents et pipeline fixe utilisent les mêmes données et le même code. Seul le modèle de langage est en plus.

### Pipeline fixe
- **C'est quoi ?** Le même programme, sans modèle de langage : des règles décident, et un texte à trous est rempli.
- **Pourquoi ici ?** Si une règle simple fait aussi bien, il faut le dire.

### Retrait d'élément (ablation)
- **C'est quoi ?** On enlève une pièce et on regarde ce qui se casse.
- **Exemple.** Sans étiquettes, l'agent écrit lui-même les nombres. Combien sont faux ?

### Instrument de mesure
- **C'est quoi ?** Le programme qui compte les bons et les mauvais nombres.
- **Pourquoi ici ?** S'il se trompe, toutes les conclusions sont fausses. On l'essaie donc d'abord sur des textes dont on connaît la réponse.

### Relecteur à l'aveugle
- **C'est quoi ?** Celui qui note ne sait pas qui a écrit.
- **Pourquoi ici ?** Le Vérificateur donne une note sur 7 aux quatre systèmes, avec exactement la même question.

### Série
- **C'est quoi ?** L'expérience complète, refaite avec de nouvelles réponses.
- **Pourquoi ici ?** Un modèle de langage ne répond pas deux fois pareil. Un seul essai peut être un hasard.

## 4. Les cinq expériences

| N° | Question | Comment |
|---|---|---|
| E1 | Que gagne-t-on avec un modèle de langage ? | Agents contre pipeline fixe |
| E2 | Un seul prompt suffisait-il ? | Sans données, puis avec les bons résultats donnés dans le prompt |
| E3 | Le système résiste-t-il ? | Résultats de l'étape 7.3 |
| E4 | Les nombres sont-ils vrais ? | Tous les rapports de l'ordinateur, relus dans leur PDF |
| E5 | À quoi sert chaque pièce ? | On retire les contrôles, la boucle, la diversité, les étiquettes |

La deuxième version de E2 est importante. Un prompt sans données est un adversaire trop facile. Avec les bons résultats dans le prompt, il a une vraie chance.

## 5. Ce qui a été fait, fichier par fichier

### `evaluation/exactitude.py`
Il lit une phrase comme un lecteur, sans regarder les étiquettes :

1. il trouve les nombres qui ont une unité (°C, jours, %, mm) et ignore « 2050 » ou « SSP2-4.5 » ;
2. il cherche la zone, la période, le scénario et l'indicateur écrits à côté ;
3. il compare au fichier de référence.

| Verdict | Exemple, avec +2,0 °C sous SSP2-4.5 et +2,4 °C sous SSP5-8.5 |
|---|---|
| conforme | « 2,0 °C sous SSP2-4.5 » |
| ambigu | « 2,4 °C sous SSP2-4.5 » : le nombre existe, mais pour l'autre scénario |
| absent | « 1,2 °C sous SSP2-4.5 » : aucun résultat ne vaut cela |

L'arrondi écrit compte :

```python
return abs(abs(x) - self.valeur) <= 0.5 * 10 ** -self.decimales + ARRONDI_CSV
```
« 2,0 » accepte de 1,95 à 2,05. « 2 » accepte de 1,5 à 2,5.

### `evaluation/experiences.py`
Les expériences. La classe `Carnet` est le client normal, avec une mémoire : elle garde chaque réponse. On peut ainsi relire la **première** version d'une section et compter ses erreurs avant les contrôles, sans aucune requête de plus.

```python
if carnet is not None and carnet.coupure is not None:
    raise carnet.coupure
```
Si Gemini s'arrête au milieu, l'étude se termine quand même avec les règles. Très bien pour l'utilisateur, mais ici ce serait une fausse étude « d'agents ». Elle n'est pas comptée.

### `evaluation/prompts/`
Les consignes des systèmes comparés. Elles reprennent celles du vrai Rédacteur, mot pour mot, sauf la partie sur les chiffres. Une seule différence à la fois.

### `scripts/experiences.py`
Lance tout et écrit trois fichiers dans `evaluation/resultats/` : les tableaux, les détails, et tous les textes.

## 6. Les bibliothèques

Aucune nouvelle.

## 7. Les tests

| Test | Ce qu'il empêche |
|---|---|
| 12 textes justes : tout est conforme | Un instrument trop sévère |
| Chaque valeur décalée de 0,2 °C ou d'une unité : 283 repérées sur 284 | Un instrument aveugle |
| Scénarios inversés, mauvais sens, mauvais signe | Un vrai nombre au mauvais endroit |
| Les consignes ne diffèrent que sur les chiffres | Une comparaison injuste |
| Gemini manque au milieu : l'étude n'est pas comptée | Les règles comptées comme des agents |
| Arrêt, puis reprise : mêmes textes, moins de requêtes | Tout recommencer après une limite |

## 8. Toutes les commandes de l'étape

| Commande | Ce qu'elle fait |
|---|---|
| `python scripts/verifier_etape.py 8.1` | Les tests, puis les expériences |
| `python scripts/experiences.py` | Trois séries, 15 à 40 minutes |
| `python scripts/experiences.py --series 1` | Une seule série |
| `python scripts/experiences.py --sans-llm` | Ce qui ne demande rien à Gemini |

## 9. Ce qu'on sait déjà, sans Gemini

- **La boucle de méthode n'a jamais servi** avec nos données : une méthode passe toujours du premier coup. Elle protège contre un cas qui n'est pas arrivé.
- **La règle de diversité ne change pas le groupe** : les cinq meilleurs scores, parmi les modèles acceptés, sont déjà variés.
- **La diversité compte quand même.** Un groupe sans modèle très sensible donnerait un intervalle de 0,7 °C au lieu de 2,4 °C. Le rapport paraîtrait très sûr, à tort.

### Avec Gemini, trois séries

| Question | Réponse |
|---|---|
| Les agents choisissent-ils mieux que la règle ? | Non. Mêmes modèles, même méthode, mêmes nombres |
| Un prompt sans données suffit-il ? | Non. 24 nombres sur 208 se retrouvent dans nos calculs, même si l'ordre de grandeur est souvent bon |
| Un prompt avec les bons résultats suffit-il ? | Presque : aucun nombre faux. Il oublie 6 désaccords entre modèles sur 54 et il est plus long |
| Les étiquettes ont-elles évité des erreurs ? | Pas ici : 525 nombres justes sur 525 sans elles. Elles donnent une garantie |
| Les contrôles du texte servent-ils ? | Oui : 12 premières versions sur 27 avaient une erreur, aucune à la fin |

**Un défaut trouvé.** Un rapport des agents parlait de « Casablanca-Trader ». Tous les nombres étaient justes, donc personne ne l'avait vu. Le gardien contrôle maintenant aussi les noms des zones.

## 10. Les choix, et les autres possibilités

| Choix | Autre possibilité | Pourquoi |
|---|---|---|
| Écrire « 9 sur 9 » | Écrire « 100 % » | Neuf cas ne permettent pas un pourcentage |
| Référence calculée à part | Les faits des agents | Un système ne se contrôle pas avec ses propres nombres |
| Trois demandes choisies le 24 décembre | En choisir maintenant | Les choisir après coup permettrait de tricher |

## 11. Erreurs rencontrées

| Symptôme | Cause | Solution |
|---|---|---|
| Des nombres justes comptés faux dans « de 2,3 °C (Sud saharien) à 3,1 °C (Oriental) » | Une parenthèse fermée était lue comme encore ouverte | Compter les parenthèses ouvertes et fermées |
| Des nombres justes comptés absents dans « et respectivement −24 % et −38 % » | Le contrôle cherchait la période la plus proche | Avec « respectivement », il regarde toute la phrase |
| Des désaccords comptés comme oubliés | Il lisait une seule phrase plus loin | Il lit la fin du paragraphe et le reste du rapport |
| Deux scénarios inversés acceptés | Une valeur seule pouvait correspondre à une borne | Une valeur seule doit être la valeur centrale |

## 12. Ce qui n'est pas parfait

- Trois demandes, c'est peu. On compte, on ne généralise pas.
- La note sur 7 vient du même modèle de langage que les textes. Les agents ont déjà corrigé leur texte avec ce relecteur : ils partent avec un avantage.
- Un nombre arrondi à l'entier peut être conforme par hasard.
- « Absent » veut dire « introuvable dans nos calculs », pas toujours « faux ».

## 13. Le jury peut demander

**Pourquoi ne pas comparer seulement à un modèle de langage sans données ?** Ce serait trop facile. La vraie question est : avec les bons résultats dans un seul prompt, a-t-on encore besoin des agents ?

**Comment savez-vous que votre contrôle est juste ?** On l'a essayé dans les deux sens : des textes justes, tous acceptés, et des erreurs minuscules, de 0,2 °C ou d'une unité : 283 repérées sur 284. La dernière est une valeur de 33,5 écrite 33 au lieu de 34.

**Alors, à quoi servent les agents ?** Pas à mieux choisir : la règle fixe fait pareil. Ils comprennent une demande libre (12 sur 12, contre 9 sur 12 pour les règles), ils disent quand les modèles ne sont pas d'accord, et ils corrigent leur texte.

**Un seul prompt recopie aussi bien les nombres. Pourquoi des étiquettes ?** Parce que recopier juste 1158 fois ne garantit pas la fois suivante. Avec une étiquette, l'agent ne peut pas écrire un nombre faux. Mais on n'a pas mesuré de gain, et on le dit.

**Pourquoi trois séries ?** Le modèle de langage varie d'une réponse à l'autre. Trois séries montrent si le résultat tient.

## 14. Vérifie que tu as compris

1. Quelle est la seule différence entre les agents et le pipeline fixe ?
2. Que veut dire « ambigu » ?
3. Pourquoi essayer l'instrument avant les expériences ?
4. Pourquoi jeter une étude si Gemini s'arrête au milieu ?
5. Pourquoi écrire « 9 sur 9 » et non « 100 % » ?

---
**Réponses :** 1. Le modèle de langage. 2. Le nombre est vrai pour une autre zone, période ou un autre scénario de la phrase. 3. S'il se trompe, toutes les conclusions sont fausses. 4. Les règles ont fini le travail : ce n'est plus une étude d'agents. 5. Neuf cas sont trop peu pour un pourcentage.
