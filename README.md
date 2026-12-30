# Climat Maroc : downscaling climatique par un système multi-agents

Projet du module IA Agentique, catalogue n° 17 : « Agent de modélisation climatique régionale par downscaling ».

On pose une question en français : « Comment vont évoluer les canicules à Agadir vers 2050 ? ». Six agents choisissent des modèles climatiques mondiaux, les corrigent avec ERA5, mesurent l'incertitude et rédigent un rapport PDF. Chaque nombre du rapport vient d'un calcul et il est vérifié par du code. Rien n'est publié sans l'accord d'un humain.

> **Le code calcule, le modèle de langage décide et explique.**

![La page d'accueil : la question, trois exemples, la Terre vue de l'espace](docs/images/accueil.jpg)

## La démonstration en 5 commandes

Sans clé, sans télécharger les données et sans Internet après l'installation. Il faut Python 3.12 et Git. Sous Windows, dans PowerShell :

```powershell
git clone ADRESSE_DU_DEPOT downscaling-maroc ; cd downscaling-maroc
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts/demo.py
```
Sous macOS ou Linux : `python3.12 -m venv .venv`, puis `source .venv/bin/activate`.

La page s'ouvre à l'adresse `http://localhost:8501`. Choisis un des trois exemples, puis « Lancer l'étude ». Pour arrêter : `Ctrl+C` dans le terminal.

La démonstration contient les **vrais résultats** du projet pour les six régions (`donnees_demo/`, moins de 1 Mo). Les textes des agents sont gardés pour les trois exemples. Pour une autre question, les règles du programme écrivent le rapport, et la page le dit. Sans ouvrir la page : `python scripts/demo.py --essai`.

Pour voir un résultat sans rien installer : [un rapport, avant l'accord humain](docs/exemple/rapport_brouillon.pdf), et [la trace de ce que les agents ont fait](docs/exemple/trace.jsonl).

## Comment ça marche

```text
 question ─► SUPERVISEUR ─► Collecteur ─► Downscaler ─► calcul des ─► Évaluateur ─► Rédacteur ─► Vérificateur ─► HUMAIN ─► PDF
             comprend       choisit 5     choisit la    changements   incertitude   écrit les    relit           approuve
             la demande     modèles       méthode       (code seul)                 phrases                      ou refuse
```

- **Données.** ERA5 pour le passé (1981-2014), huit modèles CMIP6 dont cinq retenus, deux scénarios, quatre périodes futures de 2021 à 2100.
- **Correction.** Quatre méthodes comparées : interpolation, EQM, QDM et BCSD. Une méthode qui déforme le changement futur est refusée.
- **Nombres.** L'agent écrit une étiquette, `{{F012}}`. Le code la remplace par la valeur calculée, puis contrôle la phrase.
- **Pannes.** Modèle cassé, service absent, programme arrêté : le système se répare, ou le rapport dit ce qui a changé.

![Les résultats : la valeur choisie, la carte, et d'où vient l'incertitude](docs/images/resultats.jpg)

## Ce qui a été mesuré

| Mesure | Résultat |
|---|---|
| Nombres exacts dans 29 rapports, comparés à un calcul fait à part | 1811 sur 1814 dans les textes, 3336 sur 3336 dans les tableaux. Les 3 autres sont justes, mais l'instrument ne sait pas lire leur phrase |
| Pannes réelles provoquées | 6 gérées sur 6 |
| Demandes comprises | 15 sur 15, contre 12 sur 15 pour des règles par mots-clés |
| Signe incertain écrit comme une hausse ou une baisse | 0 fois sur 33 pour les agents, 25 sur 86 pour un seul prompt qui reçoit les mêmes résultats |
| Choix des modèles et de la méthode | Les agents choisissent comme une règle fixe : pas mieux |

Les détails, les limites et les résultats décevants sont dans `EVALUATION.md`.

## Limites

- ERA5 est une réanalyse, pas des mesures de stations.
- Une grille de 0,25° ne crée pas de détail réel : les modèles mondiaux ont des cases d'environ 80 à 250 km.
- L'intervalle affiché décrit un ensemble de simulations. Ce n'est pas une probabilité.
- Six régions seulement, et des moyennes sur vingt ans : 2021-2040, 2041-2060, 2061-2080 et 2081-2100. Ce ne sont pas des prévisions météo.

## Tout refaire avec les données complètes

`SETUP.md` explique l'installation et les clés, `DATASETS.md` les téléchargements. Ensuite :

```powershell
python scripts/preparer_donnees.py         # contrôle et prépare toutes les données
python scripts/noter_modeles.py            # note les 8 modèles face à ERA5
python scripts/installer_bcsd.py           # environnement séparé de BCSD
python scripts/calcul_complet.py           # tous les calculs ; se reprend après un arrêt
python -m streamlit run app.py             # l'application, avec les données complètes
```

## Autres commandes

```powershell
python -m pytest                           # tous les tests, sans réseau et sans les données
python scripts/lancer.py "ta question"     # les agents dans le terminal ; --sans-llm : règles seulement
python scripts/lire_trace.py               # ce que les agents ont fait, et leur coût
python scripts/cle.py ajouter              # colle une clé Gemini : elle n'est pas affichée. À relancer pour chaque clé
python scripts/cle.py etat                 # pour chaque clé : Google accepte-t-il encore des demandes ?
python scripts/pannes.py                   # six pannes réelles, sur une copie des données
python scripts/experiences.py              # les agents contre un pipeline fixe et contre un seul prompt
python scripts/compter_sens.py             # dit-on « diminue » quand le signe est incertain ?
python scripts/controler_pdf.py            # le PDF publié dit-il exactement ce qui a été calculé ?
python scripts/verifier_interface.py       # l'application, essayée comme par un utilisateur
python scripts/verifier_installation.py    # installation et état des données
python scripts/verifier_depot.py           # aucune clé dans l'historique, et une copie neuve qui marche
python scripts/preparer_demo.py            # refait la démonstration à partir des données complètes
```
Avec plusieurs clés Gemini, la suivante prend la suite dès que l'une est pleine pour la minute, épuisée pour la journée ou refusée. Google compte par projet : chaque clé doit venir d'un projet différent.

Les autres programmes de `scripts/` servent à étudier une étape. Leur rôle est écrit au début de chaque fichier.

## Le dépôt

| Dossier ou fichier | Contenu |
|---|---|
| `config.yaml` | Tous les réglages : zones, périodes, modèles, seuils, limites |
| `src/donnees/` | Lire et préparer les données |
| `src/science/` | Corriger, valider, mesurer |
| `src/llm/` | Appeler le modèle de langage, prompts |
| `src/agents/` | Les agents et leur graphe |
| `src/rapport/` | Faits, cartes, PDF |
| `app.py`, `src/interface/`, `static/` | L'application Streamlit |
| `donnees_demo/` | La démonstration : résultats et réponses gardées |
| `evaluation/` | Pannes, expériences, contrôle des nombres, référence |
| `scripts/` | Programmes à lancer |
| `tests/` | Tests automatiques |
| `notebooks/` | Extraction de CMIP6 dans Google Colab |
| `docs/learn/` | Une fiche par étape, en français et en arabe |

| Document | Rôle |
|---|---|
| `PROJECT_SPEC.md` | Ce que le projet doit faire, et ses limites |
| `docs/ARCHITECTURE.md` | Agents, contrats, graphe |
| `DECISIONS.md` | Les choix et leurs raisons |
| `EVALUATION.md` | Les résultats mesurés |
| `PROGRESS.md` | Le journal du projet |
| `RULES.md` | Les règles de code et de science |
| `docs/AUDIT_NOTEBOOK.md` | Du premier prototype à ce projet |
| `docs/GIT.md`, `docs/DEPANNAGE.md` | Aide-mémoire |

## Sources, licences et mentions

- **ERA5.** Contient des informations modifiées du service Copernicus Climate Change (2026). Ni la Commission européenne ni l'ECMWF ne sont responsables de l'usage qui en est fait.
- **CMIP6.** Programme mondial de recherche sur le climat (WCRP) et instituts de modélisation, copie publique Pangeo. Chaque modèle a sa propre licence. Modèles étudiés : IPSL-CM6A-LR, INM-CM5-0, MIROC6, MRI-ESM2-0, GFDL-ESM4, NorESM2-MM, MPI-ESM1-2-HR, EC-Earth3.
- **Cartes et images.** Trait de côte : Natural Earth, domaine public. Photo de la Terre : NASA, Blue Marble.
- **Polices.** STIX et Geist, licence OFL, copiée dans `static/`.
