# PROGRESS : où en est le projet

## Où on en est

- **Étape en cours :** 1.2, livrée, à vérifier sous Windows
- **Dernière étape validée :** 1.1, nettoyage et outils
- **Problèmes ouverts :** la correction de la pluie est instable dans les zones très sèches et crée des valeurs impossibles, plus de 1 600 mm/jour (à traiter à l'étape 3.1)
- **Prochaine action :** `python scripts/verifier_etape.py 1.2`

## Données

| Donnée | État |
|---|---|
| ERA5 `tasmax` et `pr`, 34 années | complet, contrôlé le 24 décembre |
| CMIP6, passé des 8 modèles | complet, contrôlé le 24 décembre |
| CMIP6, 4 futurs d'IPSL-CM6A-LR | complet, contrôlé le 24 décembre |
| CMIP6, futurs des 7 autres modèles, 56 fichiers | complet le 24 décembre ; contenu à contrôler à l'étape 2.1 |

## Étapes

États : `à faire`, `livrée`, `validée`, `abandonnée`. Une étape devient `validée` après sa vérification sous Windows.

| Étape | Titre | État | Date | Tests | Remarque |
|---|---|---|---|---|---|
| 0 | Base du projet | validée | 2026-12-24 | 35 réussis | |
| 1.1 | Nettoyage et outils | validée | 2026-12-24 | 50 réussis | vérifiée sous Windows |
| 1.2 | Journal et contrats | livrée | 2026-12-24 | 81 réussis | |
| 1.3 | Client LLM | à faire |  |  | |
| 2.1 | Contrôler et préparer | à faire |  |  | |
| 2.2 | Terre, zones, cartes | à faire |  |  | |
| 2.3 | Note des 8 modèles | à faire |  |  | |
| 3.1 | Moteur rapide | à faire |  |  | |
| 3.2 | Validation et barrières | à faire |  |  | |
| 3.3 | BCSD | à faire |  |  | |
| 3.4 | Indicateurs | à faire |  |  | |
| 4.1 | Graphe et Superviseur | à faire |  |  | |
| 4.2 | Collecteur | à faire |  |  | |
| 4.3 | Downscaler | à faire |  |  | |
| 4.4 | Boucles et reprise | à faire |  |  | |
| 5.1 | Faits et contrôle | à faire |  |  | |
| 5.2 | Rédacteur et Vérificateur | à faire |  |  | |
| 5.3 | PDF et approbation, **socle** | à faire |  |  | |
| 6.1 | Choix, gel, calcul complet | à faire |  |  | |
| 6.2 | Incertitude et Évaluateur | à faire |  |  | |
| 6.3 | Rapport complet, **cible** | à faire |  |  | |
| 7.1 | Question et suivi | à faire |  |  | |
| 7.2 | Résultats, approbation, hors ligne | à faire |  |  | |
| 7.3 | Six pannes | à faire |  |  | |
| 8.1 | Expériences | à faire |  |  | |
| 8.2 | Dépôt propre | à faire |  |  | |
| 8.3 | Rapport écrit | à faire |  |  | |
| 8.4 | Diapositives et jury | à faire |  |  | |
| 8.5 | MCP, bonus | à faire |  |  | |

## Journal

Le plus récent en haut.

### Étape 1.2, journal et contrats
- `src/journal.py` : une ligne JSON par événement, clés masquées, reprise propre après un arrêt.
- `src/agents/contrats.py` : huit contrats. Un test compare chaque prompt à son contrat.
- `config.yaml` : les indicateurs sont maintenant rangés par variable.

### Étape 1.1, nettoyage et outils
- Dépôt nettoyé, documents réécrits, plan ajouté.
- `verifier_etape.py` : une commande par étape, un seul fichier de sortie, clés masquées.
- `sonder.py` : mémoire, vitesse, environnement BCSD.
- Mesuré sous Windows (8 processeurs) : `scikit-downscale` fonctionne avec Python 3.9 ; QDM sur 100 points en 51 s ; 1,3 Go de mémoire libre seulement, à surveiller.

### Étape 0, base du projet
- Réglages, lecture des données, interpolation, EQM et QDM, métriques, appels au LLM, 14 prompts, téléchargements.
