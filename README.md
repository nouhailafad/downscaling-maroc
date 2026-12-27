# Downscaling climatique du Maroc par un système multi-agents

Projet du module IA Agentique, catalogue n° 17 : « Agent de modélisation climatique régionale par downscaling ».

On pose une question en français, par exemple « Comment vont évoluer les canicules à Agadir vers 2050 ? ». Six agents choisissent des modèles climatiques mondiaux, les corrigent avec ERA5, mesurent l'incertitude et rédigent un rapport PDF. Chaque chiffre du rapport vient d'un calcul et il est vérifié par du code. Rien n'est publié sans l'accord d'un humain.

> **Le code calcule, le modèle de langage décide et explique.**

## État

En construction. L'avancement est dans `PROGRESS.md`, le plan détaillé dans `PLAN.md`.

## Installation rapide (Windows, PowerShell)

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
python -m pytest
```
Le détail, les clés et les autres systèmes : `SETUP.md`. Les données : `DATASETS.md`.

## Ouvrir l'application

```powershell
python -m streamlit run app.py
```
La page s'ouvre dans le navigateur, à l'adresse `http://localhost:8501`. Pour l'arrêter : `Ctrl+C` dans le terminal.

## Commandes utiles

```powershell
python scripts/verifier_etape.py 1.1       # contrôle complet d'une étape du plan
python scripts/verifier_installation.py    # installation et état des données
python scripts/preparer_donnees.py         # contrôle et prépare toutes les données
python scripts/cartes_controle.py          # cinq cartes de contrôle
python scripts/noter_modeles.py            # note les 8 modèles face à ERA5
python scripts/corriger.py                 # corrige un modèle avec EQM et QDM
python scripts/valider.py                  # scores et barrières de chaque méthode
python scripts/installer_bcsd.py           # environnement séparé de BCSD
python scripts/calculer_changements.py     # indicateurs, changements futurs et cartes
python scripts/lancer.py "ta question"      # lance les agents ; --sans-llm : règles seulement ; --hors-ligne : réponses gardées
python scripts/tester_demandes.py          # le Superviseur comprend-il 12 demandes ?
python scripts/tester_collecteur.py        # choix des 5 modèles, puis pannes simulées
python scripts/tester_downscaler.py        # choix de la méthode de correction
python scripts/scenarios.py                # sept situations difficiles
python scripts/pannes.py                   # six pannes réelles, sur une copie des données
python scripts/experiences.py              # les agents contre un pipeline fixe et contre un seul prompt
python scripts/montrer_faits.py            # les nombres du rapport, et le gardien
python scripts/montrer_rapport.py          # lire le rapport, avant le PDF
python scripts/tester_redaction.py         # un rapport saboté est-il repéré ?
python scripts/controler_pdf.py            # le PDF validé dit-il exactement ce qui a été calculé ?
python scripts/tester_evaluateur.py        # d'où vient l'incertitude, et le bilan de l'agent
python scripts/calcul_complet.py           # choix gelé, puis tous les calculs ; se reprend après un arrêt
python scripts/essai_rapide.py             # une correction complète sur un modèle
python scripts/cle.py ajouter              # colle la clé Gemini : elle n'est pas affichée
python scripts/cle.py etat                 # Google accepte-t-il encore des demandes ? heure de remise à zéro
python scripts/tester_llm.py               # trois vraies demandes à Gemini
python scripts/lire_trace.py               # ce que les agents ont fait, et leur coût
python scripts/verifier_interface.py       # l'application démarre-t-elle, suit-elle une étude ?
python -m pytest                           # tous les tests
```

## Le dépôt

| Dossier ou fichier | Contenu |
|---|---|
| `config.yaml` | Tous les réglages : zones, périodes, modèles, seuils, limites |
| `src/donnees/` | Lire et préparer les données |
| `src/science/` | Corriger, valider, mesurer |
| `src/llm/` | Appeler le modèle de langage, prompts |
| `src/agents/` | Les agents et leur graphe |
| `src/rapport/` | Faits, cartes, PDF |
| `app.py`, `src/interface/` | L'application Streamlit |
| `evaluation/` | Pannes, expériences, contrôle des nombres, référence |
| `scripts/` | Programmes à lancer |
| `tests/` | Tests automatiques |
| `notebooks/` | Extraction de CMIP6 dans Google Colab |
| `docs/learn/` | Une fiche par étape, expliquée pour une débutante |

## Documents

| Fichier | Rôle |
|---|---|
| `PROJECT_SPEC.md` | Ce que le projet doit faire, et ses limites |
| `docs/ARCHITECTURE.md` | Agents, contrats, graphe |
| `DECISIONS.md` | Les choix et leurs raisons |
| `EVALUATION.md` | Les résultats mesurés |
| `RULES.md` | Les règles de code et de science |
| `docs/AUDIT_NOTEBOOK.md` | Du premier prototype à ce projet |
| `docs/GIT.md`, `docs/DEPANNAGE.md` | Aide-mémoire |

## Sources et mentions

Contient des informations modifiées du service Copernicus Climate Change (2026). Ni la Commission européenne ni l'ECMWF ne sont responsables de l'usage qui en est fait. Trait de côte : Natural Earth, domaine public. Données CMIP6 : Programme mondial de recherche sur le climat (WCRP), copie publique Pangeo. Photo de la Terre : NASA, Blue Marble. Polices : STIX et Geist, licence OFL, copiées dans `static/`.
