# Étape 4.1 : le graphe et le Superviseur

> Phase 4 · 25 décembre 2026 · Fichiers : `src/agents/etat.py`, `demandes.py`, `regles.py`, `superviseur.py`, `graphe.py`, `lancement.py`, `scripts/lancer.py`, `scripts/tester_demandes.py`

## 1. En une minute

Jusqu'ici, tu lançais les programmes un par un. Maintenant, tu écris une question en français, et un **Superviseur** organise le travail : il comprend la demande, appelle chaque agent dans le bon ordre, refait une étape si elle échoue, puis **s'arrête et attend ton accord**. Si l'ordinateur s'éteint, on reprend où on en était.

## 2. Où on est dans le projet

```text
"question" ─► SUPERVISEUR ─► Collecteur ─┐
                  ▲                      │     chaque agent rend la main
                  ├──────────────────────┘     au Superviseur
                  ├─► Downscaler ─► ...
                  └─► PAUSE HUMAINE ─► publication
```

Le circuit est complet, mais trois pièces sont encore **vides** : les faits (étape 5.1), le texte et sa vérification (étape 5.2). Elles l'annoncent avec une alerte « PROVISOIRE ».

## 3. Les notions à connaître

### Graphe et nœud
Un **nœud** est une fonction, une **flèche** dit où aller ensuite. L'ensemble est un graphe. La bibliothèque `LangGraph` le fait tourner. Une simple chaîne ne suffirait pas : ici on peut revenir en arrière.

### État
Le cahier partagé des agents. Chacun le lit, puis y écrit son résultat. Il est petit : des textes, des nombres, des chemins de fichiers. Jamais des millions de températures.

### Point de sauvegarde (*checkpoint*)
Après chaque nœud, l'état est écrit dans `executions/memoire.sqlite`. C'est comme la sauvegarde d'un jeu vidéo : après une panne, on repart du dernier point.

### Planification et routage
| | Planification | Routage |
|---|---|---|
| Question | Que veut l'utilisateur ? | Quelle est l'étape suivante ? |
| Qui décide | Le modèle de langage | **Du code seulement** |
| Pourquoi | Comprendre une phrase est difficile à programmer | L'ordre doit être sûr et testable |

### Règle par défaut
Si Gemini ne répond pas, des règles simples décident à sa place. Le système s'affaiblit, mais il ne tombe pas.

## 4. Ce qui a été fait, fichier par fichier

| Fichier | Rôle |
|---|---|
| `etat.py` | Les champs de l'état. Les alertes s'ajoutent, elles ne s'effacent jamais |
| `demandes.py` | Comprend une demande avec des mots-clés ; contrôle les villes du plan de Gemini |
| `regles.py` | La règle par défaut de chaque étape. Ensemble, elles forment le « pipeline fixe » |
| `superviseur.py` | `planifier`, `router`, `traiter_imprevu` |
| `graphe.py` | Les nœuds, les flèches, la mémoire, la pause |
| `lancement.py` | `demarrer`, `reprendre`, `lire` |

### Le plan est contrôlé deux fois
1. **La forme**, par le contrat : zones connues, périodes connues.
2. **Le sens**, par `controler_plan` : si tu cites Oujda et que le plan oublie l'Oriental, le code l'ajoute. Si tu cites Fès, qui n'est dans aucune zone, le code refuse, même si Gemini avait accepté.

### L'imprévu
Si un nœud échoue, l'erreur est écrite dans l'état. Gemini répond à une question **fermée** : réessayer, continuer avec une alerte, ou arrêter. Le code garde le dernier mot : pas plus de deux nouveaux essais, et jamais de suite sans résultat de secours.

## 5. Les bibliothèques

| Bibliothèque | Rôle |
|---|---|
| `langgraph` | Faire tourner le graphe, avec `interrupt` pour la pause |
| `langgraph-checkpoint-sqlite` | Sauvegarder l'état dans un fichier SQLite |

## 6. Les tests

| Test | Ce qu'il empêche |
|---|---|
| Chaque branche du routage | Un état sans suite |
| 13 pannes qui durent toujours | Une boucle infinie |
| Le pire cas tient sous la limite | Un arrêt brutal du graphe |
| Un programme tué, un autre qui reprend | Un travail perdu ou refait |
| La pause n'écrit rien | Une écriture en double à la reprise |
| Budget déjà consommé gardé après une reprise | Dépasser 25 appels |

## 7. Toutes les commandes de l'étape

| Commande | Ce qu'elle fait |
|---|---|
| `python scripts/verifier_etape.py 4.1` | Tous les contrôles |
| `python scripts/lancer.py "ta question"` | Lance les agents |
| `python scripts/lancer.py "ta question" --sans-llm` | Sans Gemini |
| `python scripts/lancer.py --reprendre derniere` | Continue après un arrêt |
| `python scripts/lancer.py --reprendre derniere --decision approuver` | Répond à la pause |
| `python scripts/tester_demandes.py` | Les 12 demandes avec Gemini |
| `python scripts/lire_trace.py` | Ce qui s'est passé, ligne par ligne |

**À essayer :** lance une question, appuie sur `Ctrl+C` au milieu, puis reprends.

## 8. Les choix importants

- **Le modèle de langage ne choisit jamais le chemin.** On peut donc tester toutes les branches sans lui.
- **Budget épuisé : on continue avec les règles.** Les calculs n'ont pas besoin de Gemini.
- **Une seule correction demandée par l'humain**, puis il faut approuver ou refuser.

## 9. Une erreur trouvée

La limite du graphe était de 25 pas. Un circuit normal passe, mais chaque agent coûte deux pas : l'agent, puis le Superviseur. Quand toutes les boucles vont au bout, il en faut environ 65. L'exécution aurait donc planté justement dans les cas difficiles. La limite est maintenant de 80, et un test mesure le pire cas.

**Leçon :** tester aussi le cas où tout va mal.

## 10. Ce qui n'est pas parfait

- Un seul modèle climatique pour l'instant ; le choix de cinq arrive à l'étape 4.2.
- Les mots-clés ne comprennent ni l'arabe ni les grosses fautes : 9 demandes sur 12.
- Nador est hors de notre rectangle « Oriental » : la demande est refusée, avec une explication.

## 11. Le jury peut demander

**Pourquoi un Superviseur, et pas une chaîne ?**
Pour revenir en arrière : modèle cassé, méthode refusée, texte faux. Une chaîne va toujours tout droit.

**Est-ce que l'IA décide tout ?**
Non. Elle comprend la demande et explique. Le code contrôle, calcule et choisit le chemin.

**Que se passe-t-il si Gemini tombe en panne ?**
Les règles par défaut décident, et une alerte apparaît.

**Comment être sûr que cela s'arrête ?**
Chaque boucle a un compteur, écrit dans l'état. Des tests font échouer chaque nœud sans fin et vérifient l'arrêt.

**Pourquoi la pause humaine ?**
Un rapport sur le climat peut influencer des décisions. Un humain en prend la responsabilité.

## 12. Vérifie que tu as compris

1. Qui choisit l'étape suivante, Gemini ou le code ?
2. Où est sauvegardé l'état ?
3. Pourquoi ne met-on pas les températures dans l'état ?
4. Gemini accepte une question sur Fès. Que fait le code ?
5. Que veut dire une alerte « PROVISOIRE » ?

---
**Réponses :** 1. Le code. 2. Dans `executions/memoire.sqlite`. 3. Il serait énorme et lent à sauvegarder ; on met le chemin du fichier. 4. Il refuse : Fès n'est dans aucune des six zones. 5. Cette pièce est encore vide ; elle sera écrite dans une étape suivante.
