# PHASES : les 9 phases et leurs 30 étapes

**Pour l'assistant et DeepAI :** une seule étape à la fois. Le contrat d'une étape ne change pas sans une ligne dans `DECISIONS.md`.
**Pour toi :** les tests marqués « À la main » sont ceux que **tu** lances. L'assistant peut en ajouter.

| Phase | Étapes | Niveau | Moment conseillé (4 jours) |
|---|---|---|---|
| 1. Socle technique | 1.1 à 1.3 | Socle | Jour 1, matin |
| 2. Données | 2.1 à 2.4 | Socle | Jour 1, midi |
| 3. Downscaling de la température | 3.1 à 3.3 | Socle | Jour 1, après-midi |
| 4. Graphe et agents | 4.1 à 4.4 | Socle | Jour 2, matin |
| 5. Rapport vérifié | 5.1 à 5.3 | Socle | Jour 2, après-midi |
| 6. Passer à la cible | 6.1 à 6.6 | Cible | Jour 2 soir et jour 3 |
| 7. Interface et pannes | 7.1 à 7.3 | Cible | Jour 3, fin de journée |
| 8. Évaluation et MCP | 8.1, 8.2 | Bonus | Jour 4, matin |
| 9. Livrables | 9.1, 9.2 | Obligatoire | Jour 4 |

**Trois points de contrôle**
- **Fin du jour 1 :** une carte corrigée crédible. Sinon, on n'avance pas : unités et grille d'abord.
- **Fin du jour 2 :** une demande donne un PDF. Sinon, on finit le socle avant la phase 6.
- **Fin du jour 3 :** plus aucune nouvelle fonction scientifique.

*Différence avec le guide PDF :* la pluie et BCSD passent de la phase 3 à la phase 6, pour que les étapes se suivent dans l'ordre réel.

---

# Phase 1 : socle technique

## 1.1 Prise en main du kit et journal des traces
- **But :** comprendre le code fourni, et pouvoir enregistrer ce que font les agents.
- **Fichiers :** `src/journal.py`, `tests/test_journal.py`, `docs/learn/phase-1/etape-1.1.md`.
- **Contrat :** `Journal(id_execution, dossier=None)` ; `.ecrire(agent, type_, entree="", sortie="", duree_s=None, tokens=None, cache=None)` ajoute une ligne JSON dans `executions/{id}/trace.jsonl` ; `lire_trace(id_execution) -> list[dict]`. Types permis : `llm`, `outil`, `decision`, `boucle`, `alerte`. Un texte qui ressemble à une clé d'API est masqué.
- **Fiche learn :** elle explique **tout le code du kit**, module par module, en plus du journal. C'est la plus longue du projet.
- **À la main :**
  1. `python -m pytest` → tous réussis, au moins 38.
  2. `python -c "from src.journal import Journal, lire_trace; j=Journal('essai'); j.ecrire('moi','outil',sortie='bonjour é'); print(lire_trace('essai'))"` → une ligne, accent correct.

## 1.2 Contrats pydantic
- **But :** refuser toute réponse d'agent mal formée ou hors liste.
- **Fichiers :** `src/agents/contrats.py`, `tests/test_contrats.py`.
- **Contrat :** les 6 contrats de `docs/ARCHITECTURE.md`, partie 3. Champs identiques aux schémas des prompts. Valeurs permises lues dans `config.yaml`, jamais recopiées. Messages d'erreur en français, utilisables par un LLM pour se corriger. Les champs inconnus sont refusés.
- **À la main :**
  1. `python -m pytest tests/test_contrats.py -v` → plan valide accepté ; zone inconnue, variable inconnue, étapes en désordre et doublon de modèle refusés.
  2. L'exemple JSON du prompt `superviseur_systeme.md` est accepté par `Plan`.

## 1.3 Client LLM : cache, budget, validation
- **But :** un appel au LLM renvoie toujours un objet valide, ou une erreur claire.
- **Fichiers :** `src/llm/client.py`, `tests/test_client.py`, `scripts/tester_llm.py`.
- **Contrat :** `ClientLLM(fournisseur, budget, dossier_cache, journal=None)` ; `.appeler(agent, systeme, utilisateur, schema: type[BaseModel]) -> BaseModel` ; attributs `appels`, `reponses_du_cache`. Exceptions `BudgetEpuise`, `SortieInvalide`. La clé du cache contient modèle, prompts et schéma. Un seul essai de correction, avec l'erreur exacte. Le JSON entouré de texte est extrait. `FauxFournisseur(reponses)` pour les tests.
- **À la main :**
  1. `python -m pytest tests/test_client.py -v` → 2ᵉ appel identique servi par le cache ; 3ᵉ appel refusé avec un budget de 2 ; réponse invalide corrigée une fois.
  2. `python scripts/tester_llm.py` → le vrai LLM renvoie un `Plan` pour « canicules à Agadir vers 2050 », zone `souss_massa`. Relance : réponse immédiate, depuis le cache.

---

# Phase 2 : données

*Coder avec `MODE_DONNEES=synthetiques`, puis relancer sur les vraies données dès qu'elles arrivent.*

## 2.1 Contrôle qualité et manifeste
- **But :** détecter un fichier cassé avant qu'il fausse un résultat.
- **Fichiers :** `src/donnees/qualite.py`, `src/donnees/manifeste.py`, `scripts/construire_manifeste.py`, `tests/test_qualite.py`.
- **Contrat :** `controler(da_brut, variable, debut, fin) -> ResultatQualite(statut, raisons)`, statut `ok`, `suspect` ou `casse`. Contrôles : nombre de jours selon le calendrier, vides, plage de valeurs, moyenne annuelle, juillet plus chaud que janvier, doublons, unité. Seuils de `config.yaml`, partie `qualite`. `construire_manifeste()` écrit `manifeste.csv` avec une ligne par fichier. Un fichier illisible est `casse`, sans arrêter le programme.
- **À la main :**
  1. `python -m pytest tests/test_qualite.py -v` → 3 fichiers abîmés détectés : kelvins étiquetés °C, année manquante, latitude inversée.
  2. `python scripts/construire_manifeste.py` → tableau affiché ; aucun `casse` sur les données synthétiques.

## 2.2 Masque de terre, contour et zones
- **But :** ne compter que la terre, et seulement le Maroc pour « Maroc entier ».
- **Fichiers :** `src/donnees/masques.py`, `scripts/carte_zones.py`, `tests/test_masques.py`.
- **Contrat :** `masque_terre(grille) -> DataArray[bool]` ; `masque_zone(nom, grille) -> DataArray[bool]`. Contour lu dans un fichier local dont le chemin est dans `config.yaml`. Le masque est enregistré une fois, puis relu sans réseau.
- **Décision humaine avant de coder :** choisir le fichier de contour du pays, noter sa source dans `DECISIONS.md`. Les fonds de carte ne tracent pas tous les limites du Sud de la même façon : vérifie ce qui est attendu dans ton université.
- **À la main :**
  1. `python -m pytest tests/test_masques.py` → Marrakech est sur la terre ; un point à 12° O, 33° N est en mer ; aucune zone vide.
  2. `python scripts/carte_zones.py` → ouvre l'image : côte à la bonne place, 6 rectangles bien placés.

## 2.3 Préparation des fichiers
- **But :** passer des fichiers bruts à des fichiers prêts, tous au même format.
- **Fichiers :** `src/donnees/preparation.py`, `scripts/preparer_donnees.py`, `tests/test_preparation.py`.
- **Contrat :** `preparer_era5(variable)` et `preparer_gcm(modele, variable, experience, debut, fin)` écrivent dans `prepare/`. Réutilise `src/donnees/chargement.py`. Seuls les fichiers `ok` ou `suspect` du manifeste passent. Compression, `float32`, écriture temporaire puis renommage, reprise après coupure. Le modèle reste sur sa grille grossière.
- **À la main :**
  1. `python scripts/preparer_donnees.py` deux fois → la 2ᵉ fois, tout est « déjà prêt ».
  2. `python -c "import xarray as xr,glob; [print(f, dict(xr.open_dataset(f).sizes)) for f in glob.glob('donnees_synthetiques/prepare/*.nc')[:4]]"` → 34 × 365 = 12 410 jours pour le passé.

## 2.4 Noter les huit modèles
- **But :** donner au Collecteur un tableau pour choisir.
- **Fichiers :** `src/donnees/notation.py`, `scripts/noter_modeles.py`, `tests/test_notation.py`.
- **Contrat :** `noter_modeles() -> DataFrame` : cycle saisonnier `tasmax` 25 %, cycle `pr` 25 %, carte `tasmax` 20 %, carte `pr` 20 %, tendance `tasmax` 10 %, chacun ramené entre 0 et 1. Colonnes : modèle, institut, statut, `score_global`, `rang_tasmax`, `rang_pr`, sensibilité. Avant toute correction, sur la terre.
- **À la main :**
  1. `python -m pytest tests/test_notation.py` → un faux modèle égal à ERA5 est premier ; un modèle décalé de 10 °C est dernier.
  2. `python scripts/noter_modeles.py` → 8 lignes, scores entre 0 et 1.

---

# Phase 3 : downscaling de la température

## 3.1 Lancer une correction, avec cache
- **But :** une fonction qui charge, interpole, corrige et enregistre, sans refaire deux fois le même calcul.
- **Fichiers :** `src/science/execution.py`, `scripts/corriger.py`, `tests/test_execution.py`.
- **Contrat :** `executer_correction(modele, variable, scenario, periode, methode, reglages=None) -> Path`. Empreinte selon `docs/ARCHITECTURE.md`, partie 7. Un seul modèle en mémoire. Durée et mémoire maximale dans le journal.
- **À la main :**
  1. `python scripts/corriger.py --modele IPSL-CM6A-LR --variable tasmax --scenario ssp585 --periode 2081-2100 --methode QDM` → chemin, durée, mémoire sous 3 Go.
  2. Même commande → « depuis le cache », moins de 5 secondes.

## 3.2 Validation, scores et barrières
- **But :** prouver que la correction sert à quelque chose, sans tricher.
- **Fichiers :** `src/science/validation.py`, compléter `src/science/metriques.py`, `scripts/valider.py`, `tests/test_validation.py`.
- **Contrat :** `valider(modele, variable, methode, reglages=None) -> DataFrame` ; `tableau_scores(variable, modeles) -> DataFrame` avec biais, distribution, extrêmes, global, `ecart_signal`, `barrieres`. Extrêmes de `tasmax` : jour le plus chaud de l'année, jours > 35 °C. Compétence par rapport à l'interpolation, poids de `config.yaml`. Dans cette étape : découpage 1981–2000 / 2001–2014. Les 3 blocs sont prévus dans la signature, activés à l'étape 6.3.
- **À la main :**
  1. `python -m pytest tests/test_validation.py -v` → **test de fuite** : changer les années de test ne change pas les paramètres appris.
  2. `python scripts/valider.py --modele IPSL-CM6A-LR --variable tasmax` → interpolation à 0, QDM positif, toutes ses barrières « OK ».

## 3.3 Première carte
- **But :** voir le résultat avec tes yeux.
- **Fichiers :** `src/rapport/cartes.py`, `scripts/carte_changement.py`, `tests/test_cartes.py`.
- **Contrat :** `carte_changement(champs: dict[str, DataArray], variable, titre, sortie) -> Path`. Même échelle pour toutes les cartes d'une figure. Rouge progressif pour la température, brun-vert centré sur zéro pour la pluie. Mer masquée. Titre avec modèle, scénario, période.
- **À la main, avec les VRAIES données :**
  1. Carte de `tasmax` moyenne de juillet, passé : la côte atlantique est plus fraîche que l'intérieur, l'Atlas plus frais que la plaine.
  2. Carte du changement 2081–2100, SSP5-8.5 : positive partout. Un résultat de 0 ou de +12 °C est un bug.

---

# Phase 4 : graphe et agents

## 4.1 État, graphe et reprise
- **But :** faire tourner le circuit complet sans LLM, et le reprendre après une coupure.
- **Fichiers :** `src/agents/etat.py`, `src/agents/graphe.py`, `scripts/lancer.py`, `tests/test_graphe.py`.
- **Contrat :** `construire_graphe(services) -> graphe compilé` avec `SqliteSaver` dans `executions/etats.sqlite`. `services` regroupe client LLM, journal et fonctions, pour pouvoir les remplacer dans les tests. Les 6 agents utilisent leurs règles par défaut. `python scripts/lancer.py "demande" [--sans-llm] [--reprendre ID]`.
- **À la main :**
  1. `python scripts/lancer.py "chaleur au Maroc" --sans-llm` → les nœuds s'affichent dans l'ordre, puis pause « approbation ».
  2. Lance, arrête avec Ctrl+C pendant le Downscaler, puis `--reprendre ID` → le Collecteur n'est pas rejoué.

## 4.2 Superviseur
- **But :** comprendre la demande et refuser poliment ce qui est hors sujet.
- **Fichiers :** `src/agents/superviseur.py`, `tests/test_superviseur.py`, `scripts/tester_demandes.py`.
- **Contrat :** plan par LLM, validé ; plan standard si échec ; routage de `docs/ARCHITECTURE.md`, partie 5 ; cas imprévu avec le prompt `superviseur_imprevu_systeme`. Hors périmètre : réponse courte qui dit ce que le système **peut** faire.
- **À la main :** `python scripts/tester_demandes.py` → lit `evaluation/demandes_test.yaml` ; au moins 7 demandes sur 8 comprises. Lis les erreurs une par une.

## 4.3 Collecteur
- **But :** choisir les modèles, remplacer un modèle cassé, demander les fichiers manquants.
- **Fichiers :** `src/agents/collecteur.py`, `tests/test_collecteur.py`.
- **Contrat :** règles de `docs/ARCHITECTURE.md`, partie 4, vérifiées par du code ; refus renvoyé une fois au LLM, puis règle par défaut. Mode socle : un seul modèle permis, avec alerte. Écrit `demande_extraction.json` au format de `notebooks/demande_extraction.json` pour les futurs manquants.
- **À la main :**
  1. `python -m pytest tests/test_collecteur.py -v` → deux modèles du même institut refusés ; score cité faux refusé ; modèle cassé remplacé.
  2. Lis les raisons données par le vrai LLM : citent-elles de vrais scores ?
  3. Copie la demande dans Drive et relance le notebook Colab pour les futurs.

## 4.4 Downscaler
- **But :** choisir la méthode à partir des scores, avec une vraie raison.
- **Fichiers :** `src/agents/downscaler.py`, `tests/test_downscaler_agent.py`.
- **Contrat :** le LLM reçoit le tableau de `tableau_scores` en texte. Le code refuse une méthode qui échoue à une barrière ou un score mal recopié. Si aucune méthode ne passe : un réglage de `config.yaml`, partie `alternatives`, 2 essais au plus, puis repli.
- **À la main :**
  1. `python -m pytest tests/test_downscaler_agent.py -v` → EQM avec signal déformé refusée, même avec le meilleur score.
  2. `python scripts/lancer.py "chaleur au Maroc en fin de siècle"` avec le vrai LLM → choix et raison visibles dans la trace.

---

# Phase 5 : rapport vérifié

## 5.1 Fabrique des faits
- **But :** transformer les résultats en une liste numérotée, seule source de chiffres du rapport.
- **Fichiers :** `src/rapport/faits.py`, `src/science/indices.py` (seulement `TXmoy`, `TXx`, `TX35`), `tests/test_faits.py`.
- **Contrat :** `fabriquer_faits(plan, selection, choix) -> list[Fait]`. Changement calculé avec le passé corrigé du **même** modèle. `afficher(fait, signe=False)` : « 4,6 °C », virgule française, borne basse et borne haute s'il y a plusieurs modèles. Si l'intervalle change de signe, affichage signé obligatoire. Avec un seul modèle : pas d'intervalle, `accord` vide, alerte.
- **À la main :**
  1. `python -m pytest tests/test_faits.py -v` → passé 20 °C et futur 24,6 °C donnent +4,6 °C.
  2. Choisis un fait et recalcule-le toi-même avec `xarray` : même valeur.

## 5.2 Rédacteur, contrôle par code, Vérificateur
- **But :** aucun chiffre inventé ne passe.
- **Fichiers :** `src/agents/redacteur.py`, `src/rapport/controle.py`, `src/agents/verificateur.py`, `tests/test_controle.py`.
- **Contrat :** le Rédacteur écrit section par section. `controler_texte(sections, faits) -> list[Erreur]` applique les 6 contrôles de `docs/ARCHITECTURE.md`, partie 4. Le code passe **avant** le LLM Vérificateur. Seules les sections en erreur sont réécrites, 2 fois au plus. Ensuite, le rapport part à l'humain avec ses erreurs affichées.
- **À la main :**
  1. `python -m pytest tests/test_controle.py -v` → « augmente de 30 % », `{{F999}}`, « deux fois plus » et un verbe contraire au signe sont détectés ; « 2081-2100 » et « SSP5-8.5 » sont acceptés.
  2. Lis un vrai brouillon : est-il clair pour quelqu'un qui n'est pas du domaine ?

## 5.3 PDF et approbation : fin du socle
- **But :** le premier rapport complet.
- **Fichiers :** `src/rapport/pdf.py`, compléter `src/agents/graphe.py`, `tests/test_pdf.py`.
- **Contrat :** `fabriquer_pdf(rapport, faits, figures, statut, sortie) -> Path` avec `reportlab`, police DejaVu Sans (fournie avec `matplotlib`). Bandeau « BROUILLON, NON VALIDÉ » tant que l'humain n'a pas approuvé. Mention Copernicus. Pause avec `interrupt`, reprise avec `approuver`, `corriger` ou `refuser`. Le PDF final est écrit dans le nœud **suivant** la pause.
- **À la main :**
  1. `python scripts/lancer.py "Comment va évoluer la chaleur à Marrakech en fin de siècle ?"` → PDF brouillon, accents corrects, carte lisible.
  2. Approuve → le bandeau disparaît, date et nom apparaissent.
  3. Compare 5 chiffres du PDF avec la liste des faits.

---

# Phase 6 : passer à la cible

## 6.1 La pluie
- **But :** même chaîne pour `pr`, avec ses pièges.
- **Fichiers :** compléter `src/science/metriques.py`, `src/science/validation.py`, `src/science/execution.py`, `tests/test_pluie.py`.
- **Contrat :** extrêmes de `pr` : pluie maximale en un jour, plus longue série sèche. Barrière sur la fréquence des jours humides (≥ 1 mm). Écart de signal en points de pourcentage. `methodes.py` fait déjà EQM et QDM pour la pluie : ne pas la réécrire.
- **À la main :** `python scripts/valider.py --modele IPSL-CM6A-LR --variable pr` → aucune valeur vide ; barrière du signal d'EQM probablement en échec (c'est normal, et intéressant).

## 6.2 BCSD dans son environnement
- **But :** ajouter la méthode du catalogue sans casser le reste.
- **Fichiers :** `bcsd_env/bcsd.py` (Python 3.9), `src/science/bcsd.py`, compléter `corriger`, `tests/test_bcsd.py`.
- **Avant :** crée l'environnement, une seule fois.
  ```bash
  pip install uv
  uv venv --python 3.9 bcsd_env/.venv
  uv pip install --python bcsd_env/.venv -r bcsd_env/requirements.txt
  ```
- **Contrat :** échange par fichiers NetCDF, 10 minutes au plus par appel. ERA5 est moyenné sur la grille du modèle, corrigé, puis l'écart (température) ou le rapport (pluie) est interpolé et recombiné avec la moyenne mensuelle fine d'ERA5. **Passé et futur sont prédits ensemble.** Si l'environnement échoue : BCSD « indisponible », alerte, le reste continue.
- **À la main :** `python -m pytest tests/test_bcsd.py -v` → pluie future divisée par deux : rapport entre 0,4 et 0,6, et **pas** 1,0.
- **Limite de temps :** plus d'une heure bloquée sur l'environnement ? Récris la correction avec `xsdba` dans l'environnement principal et note l'écart dans `DECISIONS.md`.

## 6.3 Validation complète, puis gel des seuils
- **But :** le vrai tableau de scores du projet.
- **Fichiers :** compléter `src/science/validation.py`, `scripts/valider_tout.py`.
- **Contrat :** 4 découpages, 5 modèles, 2 variables, 4 méthodes. Reprise possible. Climatologies et quantiles recalculés **sans** les années de test, BCSD compris.
- **À la main :**
  1. Lance `python scripts/valider_tout.py` **le soir** (compte 2 à 4 heures).
  2. Lis le tableau, ajuste les seuils **une seule fois** dans `config.yaml`, mets `seuils_geles: true`, note la date et la raison dans `DECISIONS.md`.

## 6.4 Les huit indicateurs
- **But :** répondre aux vraies questions : canicule, sécheresse, fortes pluies.
- **Fichiers :** compléter `src/science/indices.py`, `src/rapport/faits.py`, `tests/test_indices.py`.
- **Contrat :** les 8 codes de `config.yaml`. `VCJ` : jours dans une série d'au moins 3 jours au-dessus du 90ᵉ centile de mai à septembre du passé corrigé du même modèle. `CDD` sur l'année hydrologique, du 1ᵉʳ septembre au 31 août. Zone sous 50 mm/an : changement en mm, message fragile.
- **À la main :** `python -m pytest tests/test_indices.py -v` → 5 jours chauds de suite comptent 5, 2 jours comptent 0 ; une année sans pluie donne `CDD` = 365.

## 6.5 Incertitude et agent Évaluateur
- **But :** dire à quel point croire chaque résultat.
- **Fichiers :** `src/science/incertitude.py`, `src/agents/evaluateur.py`, `tests/test_incertitude.py`.
- **Contrat :** médiane et intervalle 10–90 % **par scénario** ; parts de variance modèle, scénario, méthode, reste (analyse de variance sur 5 × 2 × 3 valeurs, interpolation exclue), avec et sans EQM ; accord sur le signe ; `formule_autorisee` attribuée par du code. L'Évaluateur interprète, il ne change aucune étiquette.
- **Règle des formules :** accord ≥ 4/5 et intervalle d'un seul signe : « Les modèles s'accordent sur » ; accord ≥ 4/5 et intervalle qui contient zéro : « La plupart des modèles indiquent » ; accord 3/5 : « Les modèles ne s'accordent pas sur ».
- **À la main :** `python -m pytest tests/test_incertitude.py -v` → si seuls les modèles diffèrent, la part « modèle » vaut 100 % ; la somme fait toujours 100 % ; valeurs toutes égales sans division par zéro.

## 6.6 Cartes d'accord et rapport complet
- **But :** le rapport de la cible.
- **Fichiers :** compléter `src/rapport/cartes.py`, `src/rapport/figures.py`, `src/rapport/pdf.py`.
- **Contrat :** hachures où l'accord est de 3/5 ; graphique des parts d'incertitude ; tableau par zone ; annexe avec tous les faits et les alertes.
- **À la main :** lance les 3 demandes du dossier `evaluation/` marquées `experience: true`. Lis chaque PDF en entier.

---

# Phase 7 : interface et pannes

## 7.1 Interface Streamlit
- **But :** faire la démonstration sans terminal.
- **Fichiers :** `app.py`, `src/agents/lanceur.py`, `tests/test_lanceur.py`.
- **Contrat :** champ de demande et 3 exemples ; progression des 6 agents ; décisions et raisons ; carte, faits, rapport. Le graphe tourne dans un fil séparé ; la page relit l'état depuis SQLite ; identifiant dans `st.session_state`.
- **À la main :** `streamlit run app.py` → recharge la page pendant une exécution : elle ne recommence pas.

## 7.2 Approbation, historique, mode hors ligne
- **But :** garder l'humain responsable, et une démo sans réseau.
- **Fichiers :** compléter `app.py`, `src/agents/registre.py`, `tests/test_registre.py`.
- **Contrat :** boutons Approuver, Demander une correction, Refuser ; tableau des exécutions ; case « démo hors ligne » qui utilise les caches et l'affiche clairement.
- **À la main :** coupe le Wi-Fi, coche « hors ligne », rejoue une demande déjà faite.

## 7.3 Les six pannes
- **But :** prouver que le système se répare ou s'explique.
- **Fichiers :** `evaluation/pannes.py`, `tests/test_pannes.py`.
- **Contrat :** fichier d'un modèle supprimé ; kelvins étiquetés °C ; LLM en erreur 429 ; méthode sous les barrières ; chiffre inventé dans le brouillon ; programme tué puis repris. Les pannes agissent sur une **copie**, jamais sur `donnees/`.
- **À la main :** `python evaluation/pannes.py` → tableau : 6 lignes, « réparée » ou « signalée ». Garde l'extrait de trace de chacune.

---

# Phase 8 : évaluation et MCP

## 8.1 Les expériences
- **But :** montrer ce que les agents apportent vraiment.
- **Fichiers :** `evaluation/experiences.py`, `EVALUATION.md`.
- **Contrat :** E1 à E5 de `EVALUATION.md`. Un seul script recrée tous les tableaux. Vérifie ton quota avant : environ 165 appels sans cache.
- **À la main :** relis chaque nombre du tableau et retrouve son origine. Un résultat décevant se garde.

## 8.2 Serveur MCP
- **But :** exposer les outils de données avec le protocole du chapitre 4 du cours.
- **Fichiers :** `src/mcp_serveur.py`, compléter `src/agents/collecteur.py`, `tests/test_mcp.py`.
- **Contrat :** `mcp` 2.4.0 : `from mcp.server import MCPServer`. Outils `lister_modeles`, `controler_fichier`, `noter_modeles` ; ressource `climat://manifeste`. Transport `stdio`, aucun `print`. Réglage pour revenir aux fonctions directes.
- **À la main :** même demande avec et sans MCP → même sélection de modèles.

---

# Phase 9 : livrables

## 9.1 Dépôt propre
- **But :** une autre personne installe et lance la démo.
- **Fichiers :** `README.md` réécrit, nettoyage, petite démo hors ligne.
- **À la main :** clone le dépôt dans un **nouveau** dossier, suis le README sans aide. Vérifie que le dépôt ne contient aucune clé : `git log --all --name-only | findstr /e ".env"` (Windows) ou `git log --all --name-only | grep "\.env$"`.

## 9.2 Rapport écrit et diapositives
- **But :** le rendu.
- **Fichiers :** `docs/rendu/` : plan du rapport, tableaux et figures finales, liste des sources.
- **Contrat :** DeepAI rassemble les éléments. **Les textes, c'est toi** : tu dois pouvoir défendre chaque phrase. Décris l'usage des IA.
- **À la main :** deux répétitions chronométrées ; vidéo de secours de la démo.
