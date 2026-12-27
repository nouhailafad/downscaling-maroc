# Étape 8.2 : un dépôt propre

> Phase 8 · 27 décembre 2026 · Fichiers : `README.md`, `scripts/demo.py`, `scripts/preparer_demo.py`, `scripts/verifier_depot.py`, `donnees_demo/`, `docs/exemple/`, `tests/test_demo.py`, `src/config.py`, `src/llm/client.py`

## 1. En une minute

Une autre personne doit pouvoir installer le projet et le voir marcher, sans nous poser une question. Elle n'a ni nos 3 Go de données, ni notre clé Gemini. On lui livre donc les **vrais résultats**, déjà calculés, dans moins de 1 Mo. Puis un programme vérifie qu'une copie neuve fonctionne et qu'aucune clé ne traîne dans l'historique.

## 2. Où on est dans le projet

Tout marche sur nos ordinateurs depuis l'étape 7. Ici, on vérifie que tout marche **ailleurs**.

```
nos données (3 Go) ─► preparer_demo.py ─► donnees_demo/ (0,5 Mo) ─► git ─► copie neuve ─► demo.py
```

## 3. Les notions à connaître

### Reproductible
- **C'est quoi ?** Une autre personne, avec les mêmes fichiers, obtient le même résultat.
- **Pourquoi ici ?** « Ça marche chez moi » n'est pas une preuve.
- **Exemple.** Dans une copie neuve, trois tests échouaient. Ils utilisaient nos données sans le dire. Chez nous, on ne pouvait pas le voir.

### Clone
- **C'est quoi ?** Une copie complète d'un dépôt Git, faite avec `git clone`.
- **Pourquoi ici ?** Un clone contient seulement ce qui est enregistré dans Git. Un fichier oublié se voit tout de suite.

### Historique Git
- **C'est quoi ?** Toutes les anciennes versions de tous les fichiers.
- **Pourquoi ici ?** Une clé effacée aujourd'hui est encore dans le commit d'hier. Il faut relire tout l'historique, pas seulement les fichiers actuels.

### Secret
- **C'est quoi ?** Une valeur qui donne un accès : une clé, un mot de passe.
- **Règle.** Une clé publiée est perdue : on la supprime chez le fournisseur, puis on en crée une autre. L'effacer du fichier ne suffit pas.

### Étiquette de version (tag)
- **C'est quoi ?** Un nom donné à un commit : `v1.0`.
- **Pourquoi ici ?** On retrouve exactement la version montrée, même si le projet continue.

## 4. Ce qui a été fait, fichier par fichier

### `scripts/preparer_demo.py`
À lancer une fois, sur l'ordinateur qui a les données. Il copie :

- les changements de chaque modèle et de chaque méthode, 42 petits fichiers ;
- les notes des méthodes, 56 petits fichiers ;
- deux cartes ;
- les réponses de Gemini aux trois exemples.

Il rejoue ensuite les trois exemples **sans réseau**. S'il manque une seule réponse, il le dit et échoue.

### `src/config.py`
```python
DOSSIERS = {"reelles": "donnees", "synthetiques": "donnees_synthetiques", "demo": "donnees_demo"}
```
Une variable d'environnement choisit le dossier. Le reste du programme ne change pas : ce sont les mêmes agents et le même code.

### `src/llm/client.py`
Le client cherche une réponse dans cet ordre : les réponses gardées sur l'ordinateur, puis les réponses livrées, puis Gemini. Il n'écrit jamais dans les réponses livrées.

### `scripts/demo.py`
Choisit les données de démonstration et ouvre l'application. Avec `--essai`, tout se passe dans le terminal.

### `scripts/verifier_depot.py`
| Contrôle | Comment |
|---|---|
| Aucune clé, même effacée | Il relit chaque ligne ajoutée dans chaque commit |
| Aucun fichier interdit, même ancien | `.env`, `.nc`, `.venv` |
| Aucun gros fichier, aucun lien cassé | Il lit le dernier commit |
| Une copie neuve marche | Il clone, puis lance la démonstration sans notre clé |

Quand il trouve une clé, il dit **où**, jamais la clé elle-même.

## 5. Les bibliothèques

Aucune nouvelle. `subprocess` lance Git et relit sa réponse.

## 6. Les tests

| Test | Ce qu'il empêche |
|---|---|
| Les 4 032 changements livrés sont ceux du calcul de référence | Une démonstration avec d'autres nombres que le projet |
| La démonstration refuse un nouveau calcul | Un résultat inventé faute de données |
| Une clé mise puis effacée est retrouvée | Une fuite cachée dans l'historique |
| Une clé inventée pour un test est acceptée | Une fausse alerte |
| Un lien cassé du README est vu | Une première impression ratée |

## 7. Toutes les commandes de l'étape

| Commande | Ce qu'elle fait |
|---|---|
| `python scripts/preparer_demo.py` | Fabrique la démonstration, avec Gemini |
| `git add .` puis `git commit -m "..."` | Enregistre, car le contrôle porte sur le dernier commit |
| `python scripts/verifier_etape.py 8.2` | Les tests, la démonstration, l'historique, une copie neuve |
| `python scripts/demo.py` | Ouvre la démonstration |
| `git push` | Envoie sur GitHub |
| `git tag v1.0` puis `git push origin v1.0` | Donne un nom à cette version, puis l'envoie |

## 8. Les choix, et les autres possibilités

| Choix | Autre possibilité | Pourquoi |
|---|---|---|
| Vrais résultats | Données inventées | Les mêmes nombres que dans nos rapports |
| Réponses livrées | Demander une clé à la personne | Cinq commandes, et rien à créer |
| Plan de travail retiré | Le garder | Il servait à construire. Il reste dans l'historique |

## 9. Erreurs rencontrées

| Symptôme | Cause | Solution |
|---|---|---|
| Trois tests échouent dans une copie neuve | Ils lisaient nos données complètes | Ils lisent la démonstration |
| Les résultats livrés ne sont pas retrouvés sur un autre ordinateur | Leur nom dépendait de la date des fichiers de données | Sans ces fichiers, le nom dépend seulement de la configuration |

## 10. Ce qui n'est pas parfait

- Pour une question nouvelle, sans clé, le texte est écrit par les règles du programme.
- L'installation demande Internet et environ 2 Go de bibliothèques.
- Le contrôle connaît les formes de clés les plus courantes, et nos propres clés. Une forme inconnue lui échapperait.

## 11. Le jury peut demander

**Peut-on refaire vos résultats ?** Oui, de deux façons. En cinq commandes avec les résultats livrés. Ou complètement, avec `SETUP.md` et `DATASETS.md`, en téléchargeant les données.

**La démonstration est-elle truquée ?** Non. Ce sont les mêmes agents et le même code. Les calculs et les réponses de Gemini sont gardés, pas inventés. Un test compare les 4 032 changements au calcul de référence.

**Comment savez-vous qu'aucune clé n'est publique ?** Un programme relit chaque ligne de chaque ancien commit, et cherche aussi nos vraies clés.

## 12. Vérifie que tu as compris

1. Pourquoi essayer dans une copie neuve ?
2. Pourquoi effacer une clé d'un fichier ne suffit-il pas ?
3. Que contient `donnees_demo/` ?
4. Que fait la démonstration pour une question nouvelle ?
5. À quoi sert `v1.0` ?

---
**Réponses :** 1. Pour voir ce qui dépend de notre ordinateur sans qu'on le sache. 2. Elle reste dans l'historique : il faut la supprimer chez le fournisseur. 3. De vrais résultats et les réponses de Gemini aux trois exemples. 4. Les règles du programme écrivent le rapport, et la page le dit. 5. À retrouver exactement la version montrée.
