# PROGRESS : où en est le projet

> **DeepAI** met ce fichier à jour à la fin de chaque étape. **Toi**, tu passes une étape à « validée » après tes tests. On n'efface jamais l'historique.

## Où on en est

- **Étape en cours :** 1.1, plan à demander
- **Dernière étape validée :** 0, kit de démarrage
- **Ce qui marche :** `python -m pytest` → 35 tests réussis ; `python scripts/essai_rapide.py` sur les données synthétiques
- **Problèmes ouverts :** aucun
- **Prochaine action exacte :** envoyer le message 1 de `FIRST_PROMPT.md`

## Données

| Donnée | État | Date |
|---|---|---|
| ERA5 `tasmax`, 34 années | à télécharger | |
| ERA5 `pr`, 34 années | à télécharger | |
| IPSL-CM6A-LR, passé et 4 futurs, 2 variables | à extraire | |
| Passé des 7 autres modèles | à extraire | |
| Futurs des modèles retenus | attend l'étape 4.3 | |

## Étapes

États : `à faire`, `plan approuvé`, `codée`, `validée`, `abandonnée`.

| Étape | Titre | État | Date | Tests | Remarque |
|---|---|---|---|---|---|
| 0 | Kit de démarrage | validée | | 35 réussis | |
| 1.1 | Prise en main et journal | à faire | | | |
| 1.2 | Contrats pydantic | à faire | | | |
| 1.3 | Client LLM | à faire | | | |
| 2.1 | Qualité et manifeste | à faire | | | |
| 2.2 | Masques et zones | à faire | | | |
| 2.3 | Préparation | à faire | | | |
| 2.4 | Note des modèles | à faire | | | |
| 3.1 | Correction avec cache | à faire | | | |
| 3.2 | Validation et barrières | à faire | | | |
| 3.3 | Première carte | à faire | | | |
| 4.1 | Graphe et reprise | à faire | | | |
| 4.2 | Superviseur | à faire | | | |
| 4.3 | Collecteur | à faire | | | |
| 4.4 | Downscaler | à faire | | | |
| 5.1 | Faits | à faire | | | |
| 5.2 | Rédacteur et contrôle | à faire | | | |
| 5.3 | PDF et approbation, **fin du socle** | à faire | | | |
| 6.1 | Pluie | à faire | | | |
| 6.2 | BCSD | à faire | | | |
| 6.3 | Validation complète | à faire | | | |
| 6.4 | Huit indicateurs | à faire | | | |
| 6.5 | Incertitude | à faire | | | |
| 6.6 | Rapport complet, **fin de la cible** | à faire | | | |
| 7.1 | Interface | à faire | | | |
| 7.2 | Approbation et historique | à faire | | | |
| 7.3 | Six pannes | à faire | | | |
| 8.1 | Expériences | à faire | | | |
| 8.2 | MCP | à faire | | | |
| 9.1 | Dépôt propre | à faire | | | |
| 9.2 | Rapport et diapositives | à faire | | | |

## Journal

Le plus récent en haut. Une entrée par étape : ce qui a été fait, fichiers, tests, écarts avec le plan, reste à faire.

### Étape 0, kit de démarrage
- Réglages, données, trois méthodes, métriques, appels au LLM, 14 prompts, scripts de téléchargement, notebook Colab.
- Testé : 35 tests ; correction complète sur données synthétiques.
- **Non testé :** le téléchargement réel avec ton compte Earth Engine, la vitesse de Colab, le vrai LLM.

## Notes de reprise

*(Colle ici le résumé du message 7 de `WORKFLOW.md`.)*
