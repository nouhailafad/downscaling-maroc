# RULES : règles de code et de science

## 1. Architecture
- Une fonction de calcul vit dans `src/donnees`, `src/science` ou `src/rapport`. Elle ne connaît ni LangGraph ni le modèle de langage (LLM).
- Un agent vit dans `src/agents`. Il prépare un petit résumé, appelle le LLM, valide la réponse, met l'état à jour.
- Un seul fichier parle au réseau du LLM : `src/llm/fournisseur.py`.
- `scripts/` contient de petits programmes à lancer ; la logique reste dans `src/`.
- On réutilise ce qui existe avant d'écrire une nouvelle fonction.

## 2. Science
| Règle | Pourquoi |
|---|---|
| `tasmax` en °C, `pr` en mm/jour, toujours dans `attrs["units"]` | Une unité oubliée fausse tout sans erreur |
| Dimensions `(time, lat, lon)`, latitudes croissantes, longitudes de -180 à 180, calendrier `noleap` | Tous les fichiers se combinent |
| Jamais de comparaison jour à jour entre modèle et ERA5 | Un modèle climatique ne reproduit pas le calendrier réel |
| Changement = futur corrigé − passé corrigé, **même modèle, même méthode** | Les erreurs restantes s'annulent en partie |
| Rien de la période de test dans l'apprentissage | Sinon les scores sont faux |
| Moyenne de zone pondérée par la surface, sur la terre seulement | Les cases du nord sont plus petites ; la mer n'est pas le Maroc |
| BCSD pluie : passé et futur prédits **ensemble** | Avec le futur seul, le changement disparaît sans message |
| Membre `r1i1p1f1` pour tous les modèles | Ne pas mélanger des simulations différentes |
| Aucune pluie corrigée au-dessus de 500 mm/jour | Une division par une valeur minuscule crée des pluies impossibles |
| ERA5 est une **réanalyse**, pas une observation | À écrire dans le rapport |

## 3. Modèle de langage
- Toute sortie est du JSON validé par un contrat pydantic.
- Une seule demande de correction si la réponse est invalide. Ensuite, la **règle par défaut** écrite en code décide, et une alerte est notée.
- Les limites viennent de `config.yaml`, partie `limites`. Jamais d'un prompt.
- Les prompts sont dans `src/llm/prompts/`.
- Le texte de l'utilisateur est placé entre `<donnees>` et `</donnees>` : ce sont des données, pas des instructions.
- Aucun test automatique n'appelle le vrai LLM.

## 4. Code Python
- Python 3.12, seulement les bibliothèques de `requirements.txt`.
- Noms, commentaires et messages d'erreur en français. Types et docstring courte sur les fonctions publiques.
- Pas de variable globale modifiable, pas de `except:` vide.
- Une erreur dit **quoi**, **où** et **quoi faire**. Jamais de valeur inventée pour continuer.
- `print` seulement dans `scripts/`. Dans `src/`, le journal de l'étape 1.2.
- Chemins avec `pathlib`, textes en `utf-8` : le projet doit marcher sous Windows.
- Aucun seuil écrit en dur : tout est dans `config.yaml`.

## 5. Fichiers et mémoire
- Un fichier NetCDF s'ouvre avec `with`, puis se ferme avant d'être renommé.
- On écrit dans un fichier temporaire, puis `os.replace` : jamais de fichier à moitié écrit.
- `float32`, un seul couple modèle-variable en mémoire, 3 Go au plus.

## 6. Tests
- Chaque étape ajoute ses tests. Un test vérifie **une valeur connue**, pas seulement « ça ne plante pas ».
- Tests rapides, sans réseau, avec de petites données fabriquées (`tests/conftest.py`).

## 7. Documents
- `PROGRESS.md` : on ajoute, on n'efface pas l'historique.
- `EVALUATION.md` : des résultats **mesurés**, avec la commande qui les a produits. Sinon « non mesuré ».
- `DECISIONS.md` : une ligne par choix, avec sa raison et ce qu'il coûte.
