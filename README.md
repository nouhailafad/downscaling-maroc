# Downscaling climatique du Maroc par un système multi-agents

Projet du module IA Agentique, catalogue n° 17. À partir d'une demande en français (« Comment vont évoluer les canicules à Marrakech vers 2050 ? »), six agents choisissent des modèles climatiques mondiaux, les corrigent avec ERA5, mesurent l'incertitude et rédigent un rapport PDF dont chaque chiffre est vérifié par du code.

> Ce README sera réécrit à l'étape 9.1. Pour l'instant, il explique le **kit de démarrage**.

## Par où commencer

1. Lis ce fichier, puis `docs/AUDIT_NOTEBOOK.md` : il dit ce qui a été gardé du premier notebook, et pourquoi le reste a changé.
2. Fais **tout** `SETUP.md`. C'est la seule partie sans IA : comptes, installation, téléchargements.
3. Lis `WORKFLOW.md` : c'est la méthode que tu répéteras à chaque étape.
4. Ouvre `FIRST_PROMPT.md` et envoie le premier prompt à DeepAI Code.

## Qui lit quoi

| Fichier | Rôle | Toi | DeepAI | ChatGPT ou Claude |
|---|---|:-:|:-:|:-:|
| `SETUP.md` | Tout ce que tu fais à la main avant le premier prompt | ✔ | | |
| `FIRST_PROMPT.md` | Le premier prompt, prêt à copier | ✔ | | |
| `WORKFLOW.md` | Le cycle plan → accord → code → tests → commit, et tous les messages | ✔ | | |
| `DATASETS.md` | Télécharger ERA5 et CMIP6, étape par étape | ✔ | ✔ | |
| `PHASES.md` | Les 9 phases et 30 étapes, avec tests | ✔ | ✔ | ✔ |
| `PROJECT_SPEC.md` | Ce que le projet doit faire, et ses limites | ✔ | ✔ | ✔ |
| `docs/ARCHITECTURE.md` | Agents, contrats, graphe, dépôt | ✔ | ✔ | ✔ |
| `DECISIONS.md` | Les choix et leurs raisons | ✔ | ✔ | ✔ |
| `PROGRESS.md` | Où en est le projet | ✔ | **écrit** | ✔ |
| `EVALUATION.md` | Résultats de chaque étape et des expériences | ✔ | **écrit** | |
| `AGENTS.md` | Consignes chargées par DeepAI à chaque session | | ✔ | |
| `RULES.md` | Règles de code détaillées | | ✔ | ✔ |
| `.agents/skills/` | Les 4 procédures de DeepAI | | ✔ | |
| `docs/assistant/INSTRUCTIONS.md` | Le rôle à coller dans ChatGPT ou Claude | copie | | ✔ |
| `docs/learn/` | Une fiche par étape, expliquée pour une débutante | ✔ | **écrit** | |
| `docs/GIT.md`, `docs/DEPANNAGE.md` | Aide-mémoire | ✔ | | |

## Ce qui marche déjà

| Partie | Fichiers | Origine |
|---|---|---|
| Réglages | `config.yaml`, `src/config.py` | Nouveau |
| Unités, longitudes, calendrier, interpolation, moyennes de zone | `src/donnees/` | Notebook, corrigé |
| Interpolation, EQM, QDM (température et pluie) | `src/science/methodes.py` | Nouveau, avec `xsdba` |
| QM et QDM écrits à la main | `src/science/qdm_manuel.py` | **Notebook** : sert de témoin |
| Biais, distribution, compétence, signal | `src/science/metriques.py` | Notebook, corrigé |
| Appels au LLM avec attentes et modèle de secours | `src/llm/fournisseur.py` | Notebook, restructuré |
| 14 prompts des agents | `src/llm/prompts/` | Guide du projet |
| Figure des séries | `src/rapport/figures.py` | Notebook, corrigé |
| Téléchargements | `scripts/`, `notebooks/extraction_colab.ipynb` | Notebook, corrigé |

## Commandes utiles

L'environnement `.venv` doit être activé (voir `SETUP.md`).

```bash
python -m pytest                                   # tous les tests
python scripts/verifier_installation.py            # installation et état des données
python scripts/generer_donnees_synthetiques.py     # fausses données pour coder sans attendre
python scripts/essai_rapide.py                     # correction complète sur 1 modèle
```

## Sources et mentions

Contient des informations modifiées du service Copernicus Climate Change (2026). Ni la Commission européenne ni l'ECMWF ne sont responsables de l'usage qui en est fait. Données CMIP6 : Programme mondial de recherche sur le climat (WCRP), copie publique Pangeo.
