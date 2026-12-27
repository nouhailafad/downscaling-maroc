# Étape 7.1 : l'application, poser une question et suivre les agents

> Phase 7 · 26 décembre 2026 · Fichiers : `app.py`, `src/agents/lanceur.py`, `src/interface/`, `.streamlit/config.toml`, `static/`, `scripts/verifier_interface.py`, `tests/test_lanceur.py`, `tests/test_interface.py`

## 1. En une minute

Avant, il fallait taper une commande. Maintenant, on ouvre une page, on écrit sa question et on **voit** les agents travailler : qui fait quoi, combien de temps, quand le Superviseur renvoie un texte à corriger. À droite, la page montre les décisions : modèles retenus, méthode de correction, alertes.

La science n'a pas changé. La page montre, elle ne calcule rien.

## 2. Où on est dans le projet

```text
clic ─► lanceur ─► fil séparé ─► agents ─► SQLite + trace
                                              ▲
navigateur ◄── page, relue chaque seconde ────┘
```

Ensuite : l'étape 7.2 ajoute l'exploration des résultats et les boutons pour valider.

## 3. Les notions à connaître

### Streamlit
- **C'est quoi ?** Une bibliothèque Python qui transforme un fichier Python en page web, sans écrire de HTML ni de JavaScript.
- **Pourquoi ici ?** L'application est faite en Python, comme le reste.

### La page rejouée
- **C'est quoi ?** À chaque clic, Streamlit exécute `app.py` **du début à la fin**.
- **Le piège.** Si le calcul est écrit dans la page, chaque clic le relance.
- **Exemple.** Un calcul de 40 secondes dans la page, trois clics : 120 secondes de travail pour rien.

### Le fil d'exécution (thread)
- **C'est quoi ?** Un second travail qui avance en même temps que le premier, dans le même programme.
- **Pourquoi ici ?** Les agents travaillent dans un fil, la page reste disponible.
- **Image.** La cuisine prépare le plat pendant que le serveur continue à parler aux clients.

### Le verrou (lock)
- **C'est quoi ?** Une porte qui laisse passer un seul fil à la fois.
- **Pourquoi ici ?** Deux clics peuvent arriver au même moment. Sans verrou, chacun pense être le premier, et deux études partent.

### La session
- **C'est quoi ?** La petite mémoire d'une fenêtre de navigateur (`st.session_state`). Elle disparaît si on recharge la page.
- **Notre choix.** L'identifiant de l'étude est dans **l'adresse** (`?execution=...`), pas dans la session. Recharger retrouve donc la même étude.

## 4. Ce qui a été fait, fichier par fichier

### `src/agents/lanceur.py`
Le lien entre la page et les agents. Quatre fonctions :

| Fonction | Rôle |
|---|---|
| `demarrer(demande, options)` | Lance une étude et rend son identifiant tout de suite |
| `etat(id)` | Tout ce que la page affiche |
| `repondre(id, decision)` | La réponse de l'humain, utilisée à l'étape 7.2 |
| `continuer(id)` | Reprend une étude coupée |

```python
with _VERROU:
    for t in _TRAVAUX.values():
        if (t.demande, t.options) == (demande, options) and (t.actif or time.monotonic() - t.debut < DOUBLE_CLIC_S):
            return t.id
```
Avec le verrou : si la même question est déjà en cours, ou vient de partir, on rend l'identifiant existant. C'est la protection contre le double clic.

### `src/interface/recit.py`
Transforme le résultat d'un agent en une phrase : « 5 modèles retenus sur 8. » Il ne contient pas Streamlit, donc il se teste facilement.

### `src/interface/accueil.py` et `suivi.py`
La page de la question, puis la page de l'étude.

```python
@st.fragment(run_every=1.0)
def _vivant(identifiant):
```
Cette partie de la page se redessine seule chaque seconde. Quand l'étude est finie, le rafraîchissement s'arrête.

### `src/interface/style.py` et `.streamlit/config.toml`
L'apparence du rapport : noir, blanc, bordeaux, police STIX. La page reste claire même si le navigateur est en mode sombre. `address = "localhost"` : la page est visible seulement sur cet ordinateur.

### `app.py`
Une vingtaine de lignes. Il choisit la page selon l'adresse. Si une erreur arrive, l'utilisateur lit une phrase et le détail va dans `executions/erreur_interface.txt`.

## 5. Les bibliothèques

| Nom | Rôle |
|---|---|
| `streamlit` | La page web |
| `threading` | Les fils et le verrou, livrés avec Python |
| `streamlit.testing` | Tester la page sans navigateur |

## 6. Les tests

| Test | Ce qu'il empêche |
|---|---|
| Huit clics en même temps, une seule exécution | Des calculs en double |
| Recharger la page, aucune nouvelle exécution | Un calcul relancé |
| Programme tué, puis reprise | Un travail perdu |
| Erreur imprévue : phrase en français, détail dans la trace | Une page pleine de code |
| Adresse `../../.env` refusée | Lire un fichier secret par l'adresse |
| Contraste d'au moins 4,5 pour chaque texte | Une page illisible au vidéoprojecteur |

## 7. Toutes les commandes de l'étape

| Commande | Ce qu'elle fait |
|---|---|
| `python -m streamlit run app.py` | Ouvre l'application. `Ctrl+C` dans le terminal l'arrête |
| `python scripts/verifier_interface.py` | Vérifie l'application comme un utilisateur |
| `python scripts/verifier_etape.py 7.1` | Tous les contrôles de l'étape |

## 8. Ce qui n'est pas parfait

- Fermer le terminal arrête l'étude. Le travail fait est gardé, et un bouton permet de reprendre.
- Une seule étude à la fois : l'ordinateur n'a pas assez de mémoire pour deux calculs confortables.
- La réponse au brouillon se donne encore dans le terminal. Les boutons arrivent à l'étape 7.2.

## 9. Questions qu'on peut te poser

**Pourquoi un fil séparé ?**
Streamlit rejoue la page à chaque clic. Dans la page, le calcul serait relancé ou coupé.

**Que se passe-t-il si je recharge pendant le calcul ?**
Rien. L'adresse contient l'identifiant, la page relit l'état sur le disque.

**Et si l'ordinateur s'éteint ?**
L'état est écrit après chaque agent. On reprend à la dernière étape finie.

**La page peut-elle montrer un nombre différent du rapport ?**
Non : elle lit le même état. Elle ne calcule rien.

**Que veut dire « réponse gardée » ?**
La même demande a déjà été faite au modèle de langage. Sa réponse est relue dans le cache, sans requête.

**Que veut dire « réponse refusée » ?**
Le code a trouvé une erreur dans la réponse et a demandé une correction.

## 10. Vérifie que tu as compris

1. Que fait Streamlit à chaque clic ?
2. À quoi sert le verrou ?
3. Où est gardé l'identifiant de l'étude ?
4. Qui écrit l'état sur le disque ?
5. Quelle différence entre `st.session_state` et l'adresse ?

---
**Réponses :** 1. Il rejoue tout le fichier `app.py`. 2. À laisser passer un seul clic à la fois. 3. Dans l'adresse de la page. 4. LangGraph, après chaque nœud, dans SQLite. 5. La session disparaît si on recharge la page, l'adresse reste.
