# Étape 4.4 : boucles, budget et reprise

> Phase 4 · 25 décembre 2026 · Fichiers : `evaluation/scenarios.py`, `scripts/scenarios.py`, `tests/test_scenarios.py`

## 1. En une minute

Quand tout va bien, le système marche. Mais si un fichier est abîmé ? Si Gemini ne répond plus ? Si l'ordinateur s'éteint ? Cette étape **provoque sept situations difficiles** et vérifie que le système se répare, ou s'explique. Il ne doit jamais planter ni tourner sans fin.

## 2. Où on est dans le projet

La phase 4 est finie : le Superviseur, le Collecteur et le Downscaler travaillent ensemble. La phase 5 ajoute les faits, le texte et le PDF.

## 3. Les notions à connaître

### Terminaison
La garantie qu'un programme s'arrête. Chaque boucle a un compteur et une limite : deux remplacements, deux réglages, deux corrections du texte.

### Dégradation contrôlée
Quand une pièce manque, le système continue avec moins, et **le dit**. Une alerte est toujours mieux qu'un résultat silencieusement faux.

### Trace
Le journal d'une exécution, une ligne par événement. C'est la preuve de ce qui s'est passé.

### Coût d'une exécution
Le nombre d'appels à Gemini, les tokens et le temps. Notre limite est de 25 appels.

## 4. Les sept situations

| N° | Panne provoquée | Ce que fait le système |
|:-:|---|---|
| 1 | Aucune | 5 modèles, aucun nouvel essai |
| 2 | EC-Earth3 illisible pendant le calcul | Remplacé par MRI-ESM2-0, avec une alerte |
| 3 | EC-Earth3 et IPSL illisibles | Deux remplaçants ; il avertit qu'aucun modèle très sensible ne reste |
| 4 | Aucune méthode acceptée pour la pluie | Deux réglages essayés, puis interpolation et alerte |
| 5 | Gemini muet | Les règles par défaut font tout |
| 6 | 3 appels seulement | 3 décisions avec un LLM simulé, la 4ᵉ avec la règle |
| 7 | Programme tué | Un autre programme reprend, sans refaire le Collecteur |

**Important :** aucune donnée n'est abîmée. La panne est simulée en mémoire, puis enlevée.

## 5. Ce qui a été fait

| Fichier | Rôle |
|---|---|
| `evaluation/scenarios.py` | Les pannes, les sept scénarios, les contrôles communs |
| `scripts/scenarios.py` | Les joue avec les vrais calculs |
| `tests/test_scenarios.py` | Les mêmes, en quelques secondes, avec de petits tableaux |

### Les contrôles faits à chaque fois
- L'exécution est finie, ou elle attend un humain.
- Jamais plus de 25 appels.
- Aucun compteur au-dessus de sa limite.
- Aucun tableau de scores demandé deux fois.

## 6. Lire une trace

```text
python scripts/lire_trace.py
```

| Type | Sens |
|---|---|
| `decision` | Le Superviseur choisit la suite |
| `outil` | Un agent a fini son travail |
| `llm` | Un appel à Gemini |
| `boucle` | On recommence quelque chose |
| `alerte` | Un problème, à dire au lecteur |

À la fin, le tableau « Coût par agent » montre qui a pris du temps et qui a consommé des appels.

## 7. Trois corrections venues des vraies réponses de Gemini

**Une phrase fausse avec de vrais nombres.** Gemini a écrit que INM-CM5-0 était « le seul modèle de sensibilité inférieure à 2,7 ». Faux : NorESM2-MM est à 2,5. Tous les nombres étaient vrais, donc le contrôle n'avait rien vu. En plus, la phrase copiait l'exemple de notre consigne. Nous avons enlevé l'exemple, et le code vérifie maintenant « le seul », « le plus sensible » et « le meilleur score ».

**Une note prise pour une erreur.** Gemini a écrit « biais de 0,67 » comme un défaut. C'était une **compétence**, où 1 est parfait. La colonne s'appelle maintenant `competence_biais`.

**Un test trop strict.** Un test refusait de lire une réponse que le contrat avait déjà refusée.

**Leçon :** il faut lire les vraies réponses du modèle, pas seulement regarder si le programme dit « réussi ».

## 8. Les tests

| Test | Ce qu'il empêche |
|---|---|
| Les sept scénarios | Un plantage dans un cas difficile |
| Tous les modèles cassés sauf un | Un rapport avec trop peu de modèles : arrêt propre |
| Un scénario raté est vu | Un contrôle qui dit toujours oui |
| Les pannes ne laissent rien | Une panne simulée qui reste active |

## 9. Toutes les commandes de l'étape

| Commande | Ce qu'elle fait |
|---|---|
| `python scripts/verifier_etape.py 4.4` | Tous les contrôles |
| `python scripts/scenarios.py` | Les sept situations |
| `python scripts/scenarios.py 2 7` | Seulement les numéros 2 et 7 |
| `python scripts/lire_trace.py` | La dernière exécution |

## 10. Ce qui n'est pas parfait

- Les pannes sont simulées. Une vraie panne peut être différente.
- Le code ne comprend pas toutes les phrases : il vérifie seulement quelques tournures.
- Une petite modification de la consigne a changé le choix de Gemini. La liste finale des modèles sera donc fixée une seule fois, à l'étape 6.1.

## 11. Le jury peut demander

**Et si Internet est coupé pendant la démonstration ?**
Les règles par défaut prennent la suite. C'est le scénario 5.

**Comment être sûr qu'il n'y a pas de boucle infinie ?**
Chaque boucle a un compteur dans l'état, et le graphe a une limite de 80 pas. Les tests font échouer chaque pièce.

**Le LLM peut-il encore se tromper ?**
Oui, dans une phrase. Les nombres et quelques affirmations sont vérifiés. Le reste est relu par un humain avant la publication.

**Pourquoi continuer avec un modèle en moins ?**
Avec au moins trois modèles, le résultat garde un sens, et l'alerte prévient le lecteur. En dessous, on s'arrête.

## 12. Vérifie que tu as compris

1. Que veut dire « terminaison » ?
2. Que fait le système si Gemini ne répond pas ?
3. Pourquoi le scénario 3 donne-t-il une alerte sur la diversité ?
4. Après un arrêt brutal, le Collecteur est-il refait ?
5. Comment une phrase peut-elle être fausse avec de vrais nombres ?

---
**Réponses :** 1. La garantie que le programme s'arrête. 2. Les règles par défaut décident, avec des alertes. 3. EC-Earth3 et IPSL sont les deux seuls modèles très sensibles. 4. Non, son résultat est sauvegardé. 5. Elle peut en tirer une conclusion fausse, comme « c'est le seul ».
