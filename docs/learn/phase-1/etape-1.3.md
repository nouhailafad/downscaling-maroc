# Étape 1.3 : le client LLM

> Phase 1 · 24 décembre 2026 · Fichiers : `src/llm/fournisseur.py`, `src/llm/client.py`, `src/llm/enregistrement.py`, `scripts/tester_llm.py`, `tests/test_client.py`

## 1. En une minute

Les agents posent des questions à Gemini. Mais Gemini peut être occupé, répondre mal, ou avoir une limite par jour. Le **client LLM** s'occupe de tout cela. Un agent appelle une seule fonction, et il reçoit soit un objet valide, soit une erreur claire.

## 2. Où on est dans le projet

```text
agent ─► client.py ─► cache ? ──oui──► objet valide
                        │non
                        ▼
                      budget ─► fournisseur.py ─► Gemini
                                                    │
        objet valide ◄── contrat (1.2) ◄── JSON ◄───┘
                            │ refusé : une seule correction
```
Tout est noté dans le journal de l'étape 1.2.

## 3. Les notions à connaître

### API
- **C'est quoi ?** Une porte par laquelle un programme parle à un autre, par Internet.
- **Ici :** on envoie une question à Gemini, il renvoie un texte.

### Token
- **C'est quoi ?** Un petit morceau de mot, l'unité de mesure des modèles de langage. Une page fait quelques centaines de tokens.

### Température (du modèle de langage)
- **C'est quoi ?** Le degré de hasard des réponses. 0 = presque toujours pareil, 1 = plus varié. Rien à voir avec la météo.
- **Ici :** 0,2, car on veut des décisions stables.

### Cache
- **C'est quoi ?** On garde une réponse pour ne pas reposer la même question.
- **Pourquoi ici ?** Plus rapide, gratuit, et le résultat ne change pas entre deux essais.

### Budget
- **C'est quoi ?** Un nombre maximal de requêtes par exécution : 25.
- **Pourquoi ici ?** Un agent qui tourne en boucle ne peut pas vider la limite du jour.

### Codes d'erreur
| Code | Sens | Ce que fait le programme |
|---|---|---|
| 429, par minute | Trop de demandes | Attend, puis recommence |
| 429, par jour | Limite du jour atteinte | S'arrête tout de suite : attendre ne sert à rien |
| Pas de code | Internet coupé : la demande n'est pas partie | Attend 2, 4, 8, 15, puis 30 secondes. Ne compte pas dans le budget |
| 503 | Serveur surchargé | Attend 5, 15, puis 45 secondes |
| 404 | Ce modèle n'existe pas | Passe au modèle suivant |
| 400 ou 401, clé refusée | Mauvaise clé | S'arrête avec un message clair |

## 4. Ce qui a été fait, fichier par fichier

### `src/llm/fournisseur.py`
- **Rôle :** le seul fichier qui parle à Internet.
- `_respecter_le_rythme` : la limite gratuite est de 15 requêtes par minute. Le programme note l'heure de chaque départ. À la 16ᵉ en moins de 60 secondes, il attend.
- `_delai_conseille` : Gemini écrit parfois « réessayez dans 27 s ». On respecte ce délai.

### `src/llm/client.py`

```python
plan = client.appeler("superviseur", systeme, utilisateur, Plan)
```
Le dernier mot est le contrat attendu. Le résultat `plan` est un objet `Plan` valide.

Le déroulé :
1. **Cache.** Même question, même modèle, même température, même contrat ? On relit la réponse.
2. **Budget.** On compte une requête. S'il n'en reste plus : `BudgetEpuise`.
3. **Appel**, puis `extraire_json` : trouve l'objet, même si Gemini ajoute du texte autour.
4. **Contrat.** Si la réponse est refusée, on renvoie **les erreurs exactes** à Gemini, une seule fois.
5. Encore refusée ? `SortieInvalide`.

```python
ERREURS_LLM = (BudgetEpuise, SortieInvalide, FournisseurIndisponible)
```
Ce sont les trois erreurs possibles. Quand un agent en reçoit une, il applique sa **règle par défaut**, écrite en code. Le projet marche donc même sans Gemini.

### `src/llm/enregistrement.py`
| Classe | Rôle |
|---|---|
| `FauxFournisseur` | Joue des réponses écrites à la main, pour les tests |
| `EnregistrerFournisseur` | Garde les vraies réponses de Gemini |
| `RejouerFournisseur` | Relit ces réponses, sans Internet |

### `src/llm/compteur.py` et `scripts/cle.py` (ajoutés le 27 décembre)
Au début, chaque programme comptait ses demandes tout seul. L'application et un script lancés ensemble pouvaient dépasser la limite. Le compteur est maintenant dans un fichier commun, `executions/limites_gemini.json`.

- **Par minute.** Il garde l'heure des demandes des 60 dernières secondes. S'il y en a déjà 15, on attend que la plus ancienne sorte.
- **Par jour.** Quand Google répond « limite du jour atteinte », il garde l'heure de retour : minuit en Californie, donc 8 h au Maroc en hiver. Avant cette heure, aucune demande n'est envoyée, et la page le dit.
- **C'est Google qui décide.** Notre compteur voit seulement les demandes parties de cet ordinateur. Si la clé sert ailleurs, c'est la réponse 429 de Google qui dit la vérité. `python scripts/cle.py etat` envoie une demande très courte pour le savoir. Google ne donne jamais le nombre de demandes restantes ; le total est sur la page d'AI Studio.
- **L'heure.** Chaque réponse de Google porte son heure. Elle corrige une horloge d'ordinateur fausse.
- **La clé.** `python scripts/cle.py ajouter` la demande sans l'afficher, l'essaie, puis l'écrit dans `.env`. Le compteur garde seulement une empreinte, jamais la clé.

**Pourquoi une seule clé ?** Google compte les limites par projet, pas par clé. Changer de clé dans le même projet ne donne rien. Changer de projet pour dépasser la limite est interdit par ses conditions. Le cache et les règles du programme suffisent.

### `scripts/tester_llm.py`
Trois vraies demandes : les canicules à Agadir, le climat du Maroc, la météo à Paris. La troisième doit être refusée. Puis les mêmes une seconde fois : zéro requête, tout vient du cache.

## 5. Les bibliothèques

| Nom | C'est quoi | Pourquoi celle-ci |
|---|---|---|
| `openai` | Une bibliothèque pour appeler un modèle de langage | Google accepte le même format : changer de fournisseur demande deux lignes dans `config.yaml` |
| `hashlib` | Fabrique l'empreinte d'un texte | Donne le nom du fichier de cache |
| `httpx` | Requêtes Internet | Permet d'imiter un serveur dans les tests |

## 6. Les tests

| Test | Ce qu'il empêche |
|---|---|
| JSON entouré de texte, vide, coupé | Un plantage sur une réponse imparfaite |
| Réponse puis cache | Payer deux fois la même question |
| Cache abîmé | Une vieille réponse fausse utilisée en silence |
| Une correction, puis arrêt | Une boucle sans fin |
| Budget | Une exécution qui vide la limite du jour |
| Erreurs avec la vraie bibliothèque | Des tests trop simples par rapport à la réalité |
| Enregistrer puis rejouer | Une démonstration bloquée sans Internet |

Aucun test n'appelle le vrai Gemini : ils sont rapides et gratuits.

## 7. Toutes les commandes de l'étape

| Commande | Ce qu'elle fait |
|---|---|
| `python scripts/verifier_etape.py 1.3` | Tous les contrôles de l'étape |
| `python scripts/tester_llm.py` | Les trois vraies demandes |
| `python scripts/tester_llm.py --neuf` | Oublie le cache et repose les questions |
| `python scripts/tester_llm.py --modeles` | Liste les modèles permis par la clé |

## 8. Les choix, et les autres possibilités

- **Une seule correction.** Une deuxième coûte cher et réussit rarement. La règle par défaut prend le relais.
- **Attendre avant la limite** plutôt que recevoir l'erreur 429 : une requête refusée compte peut-être quand même.
- **Le budget compte les requêtes parties**, même si la réponse est mauvaise. Une connexion coupée ne compte pas.

## 9. Erreurs rencontrées

- **Symptôme :** dans un test, la limite du jour n'était pas reconnue.
- **Cause :** Gemini met les détails de l'erreur dans une liste, et la bibliothèque `openai` affiche seulement « Error code: 429 ».
- **Solution :** lire le contenu complet de l'erreur, avec `_texte_erreur`.

Puis, au premier essai réel :
- **Symptôme :** 10 requêtes sur 13 ont échoué, et une demande est restée sans réponse.
- **Cause :** la connexion Internet était instable. Ce n'était pas une erreur de Gemini.
- **Solution :** plus d'essais, plus rapprochés, une attente de connexion de 10 secondes au plus, et la vraie cause écrite dans le journal.

## 10. Ce qui n'est pas parfait

- Le cache garde la première réponse, même si Gemini répondrait mieux aujourd'hui. L'option `--neuf` l'efface.

## 11. Le jury peut demander

**Que se passe-t-il si Gemini tombe en panne pendant la démonstration ?**
Le programme attend, puis chaque agent applique sa règle par défaut. On peut aussi rejouer des réponses enregistrées.

**Comment limitez-vous le coût ?**
Avec un budget de 25 requêtes par exécution, un cache, et une seule correction.

**Pourquoi Gemini 3.5 Flash-Lite ?**
Il est gratuit, avec 500 requêtes par jour et 15 par minute. Le modèle ne calcule rien, il choisit et rédige : un petit modèle suffit.

## 12. Vérifie que tu as compris

1. Le programme reçoit une erreur 503. Que fait-il ?
2. Pourquoi ne pas attendre quand la limite du **jour** est atteinte ?
3. Gemini répond deux fois avec une zone inconnue. Quelle erreur reçoit l'agent ?
4. Une réponse vient du cache. De combien augmente le budget utilisé ?
5. Pourquoi une température de 0,2 plutôt que 1 ?

---
**Réponses :** 1. Il attend 5 secondes, puis recommence, avec des attentes plus longues. 2. Elle ne revient que le lendemain. 3. `SortieInvalide`. 4. De 0. 5. Pour des décisions stables d'un essai à l'autre.
