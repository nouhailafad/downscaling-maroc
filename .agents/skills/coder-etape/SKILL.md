---
name: coder-etape
description: Coder une étape X.Y dont le plan est approuvé, avec tests, fiche docs/learn, PROGRESS, EVALUATION et compte rendu. À utiliser après un accord explicite.
---

# Coder une étape approuvée

1. Relis le plan **et** les corrections reçues. En cas de conflit, les corrections gagnent.
2. Écris d'abord les tests des critères d'acceptation, puis le code.
3. Lance `python -m pytest`. Corrige jusqu'à ce que **tout** passe, anciens tests compris. N'affaiblis aucun test.
4. Lance les scripts de l'étape avec `MODE_DONNEES=synthetiques`, ou les vraies données si elles existent.
5. Écris la fiche avec le skill `ecrire-fiche-learn`.
6. Mets à jour :
   - `PROGRESS.md` : « Où on en est », la ligne de l'étape à l'état `codée` (seule l'étudiante écrit `validée`), une entrée du journal ;
   - `EVALUATION.md` : la ligne de l'étape, avec des valeurs mesurées ;
   - `DECISIONS.md` : seulement si un choix a été fait.
7. **Aucune commande Git qui modifie** le dépôt. `git status` et `git diff` sont permis.
8. Termine par ce compte rendu, et rien d'autre :

```text
COMPTE RENDU - étape X.Y
FICHIERS : créés ; modifiés
SIGNATURES : fonctions publiques
TESTS : commande exacte et sortie complète de pytest
SCRIPTS LANCÉS : commande et sortie utile, avec le mode de données
ÉCARTS : ce qui diffère du plan, et pourquoi
NON VÉRIFIÉ : ce que je n'ai pas pu exécuter
À VÉRIFIER À LA MAIN : ce que l'étudiante doit regarder
FICHE : chemin de la fiche learn
```
