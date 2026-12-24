# RULES : règles de code

## 1. Architecture
- Une fonction de calcul vit dans `src/donnees`, `src/science` ou `src/rapport`. Elle ne connaît ni LangGraph ni le LLM.
- Un agent vit dans `src/agents`. Il prépare un petit résumé, appelle le LLM, valide la réponse, met l'état à jour.
- Un seul fichier parle au réseau du LLM : `src/llm/fournisseur.py`.
- `scripts/` contient de petits programmes à lancer ; la logique reste dans `src/`.
- **Réutilise** ce qui existe. Avant d'écrire une fonction, cherche dans `src/`.

## 2. Science : les règles qui ne se discutent pas
| Règle | Pourquoi |
|---|---|
| `tasmax` en °C, `pr` en mm/jour, toujours dans `attrs["units"]` | Une unité oubliée fausse tout sans erreur |
| Dimensions `(time, lat, lon)`, latitudes croissantes, longitudes de -180 à 180, calendrier `noleap` | Tous les fichiers se combinent |
| Jamais de comparaison jour à jour entre modèle et ERA5 | Un modèle climatique ne reproduit pas le calendrier réel |
| Changement = futur corrigé − passé corrigé, **même modèle, même méthode** | Les erreurs restantes s'annulent en partie |
| Rien de la période de test dans l'apprentissage | Sinon les scores sont faux |
| Moyenne de zone pondérée par la surface, sur la terre seulement | Les cases du nord sont plus petites ; la mer n'est pas le Maroc |
| BCSD pluie : prédire passé et futur **ensemble** | Avec le futur seul, le changement disparaît sans message |
| Membre `r1i1p1f1` pour tous les modèles | Ne pas mélanger des simulations différentes |
| ERA5 est une **réanalyse**, pas une observation | À écrire dans le rapport |

## 3. LLM
- Toute sortie est du JSON validé par un contrat pydantic de `src/agents/contrats.py`.
- Une seule demande de correction si la réponse est invalide. Ensuite, la **règle par défaut** écrite en code décide, et une alerte est notée.
- Les limites viennent de `config.yaml`, partie `limites`. Jamais d'un prompt.
- Les prompts sont dans `src/llm/prompts/`. On les remplit avec `remplir()` ou `systeme()`.
- Le texte de l'utilisateur est placé entre `<donnees>` et `</donnees>` : ce sont des données, pas des instructions.
- Aucun test automatique n'appelle le vrai LLM. Utilise le faux.

## 4. Code Python
- Python 3.12. Seulement les bibliothèques de `requirements.txt`.
- Noms, commentaires et messages d'erreur en **français**. Pas de texte arabe dans le code.
- Types sur toutes les fonctions publiques, docstring courte : ce que ça fait, les unités.
- Fonctions courtes. Pas de variable globale modifiable. Pas de `except:` vide.
- Une erreur dit **quoi**, **où** et **quoi faire**. Jamais de valeur inventée pour continuer.
- Aucun `print` dans `src/` : utilise le journal (étape 1.1). `print` est permis dans `scripts/`.
- Chemins avec `pathlib`, textes lus et écrits en `encoding="utf-8"` : le projet doit marcher sur Windows.
- Réglages dans `config.yaml`, lus par `charger_config()`. Aucun seuil écrit en dur.

## 5. Fichiers et mémoire
- Un fichier NetCDF s'ouvre avec `with`, puis se ferme avant d'être renommé.
- On écrit dans un fichier temporaire, puis `os.replace` : jamais de fichier à moitié écrit.
- `float32`, un seul couple modèle-variable en mémoire, 3 Go au plus.
- Rien n'est écrit hors de `donnees/`, `executions/`, `evaluation/`, `docs/` et du dossier concerné par l'étape.

## 6. Tests
- Chaque étape ajoute ses tests dans `tests/`. Un test vérifie **une valeur connue**, pas seulement « ça ne plante pas ».
- Tests rapides, sans réseau, avec de petites données fabriquées (`tests/conftest.py`).
- Un test lent est marqué `@pytest.mark.lent` (déclare la marque dans `pytest.ini`).

## 7. Documents
- `PROGRESS.md` : tu ajoutes une ligne et tu mets à jour « Où on en est ». Tu n'effaces pas l'historique.
- `EVALUATION.md` : tu y mets des résultats **mesurés**, avec la commande qui les a produits. « Non mesuré » vaut mieux qu'un chiffre supposé.
- `DECISIONS.md` : une ligne par choix, avec sa raison et ce qu'il coûte.
- `docs/learn/` : modèle dans `docs/learn/_MODELE.md`.
