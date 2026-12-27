# PLAN : du code de départ au projet rendu

Projet 17, « Agent de modélisation climatique régionale par downscaling ». Plan du 24 au 26 décembre 2026.

Il suit le guide du projet (les numéros « ch. » renvoient à ses chapitres) et part du code et des données réels, mesurés le 24 décembre.

**3 jours, 8 phases, 28 étapes.** Chaque étape est codée, testée sur les vraies données, vérifiée sur l'ordinateur du projet, puis enregistrée sur GitHub.

# A. Comment on travaille

## A.1 Le cycle d'une étape

1. **Développement** : le code, ses tests et sa fiche d'explication sont écrits, puis essayés sur les vraies données.
2. **Livraison** : un fichier `etape_X.Y.zip` contient **tout** le projet à jour, sans les données ni les clés.
3. **Vérification** : une seule commande, lancée sous Windows, avec le vrai Gemini quand l'étape l'utilise.
4. **Retour** : un seul fichier, `sortie_X.Y.txt`, avec les images ou le PDF demandés.
5. **Décision** :
   - tout va bien : commit, push, étape suivante ;
   - un problème : correction, livraison `etape_X.Y_v2.zip`, retour au point 3.

**Un commit = une étape vérifiée.** Jamais de commit avant la décision.

## A.2 Les commandes, toujours les mêmes

Dans PowerShell, à la racine du projet, avec `(.venv)` actif. Le zip est dans *Téléchargements*.

**Installer une livraison**
```powershell
git status
Expand-Archive -Path "$HOME\Downloads\etape_X.Y.zip" -DestinationPath . -Force
```
Avant une **nouvelle** étape, `git status` ne doit montrer aucun changement. Les dossiers `donnees`, `executions`, `.venv` et le fichier `.env` ne sont pas dans le zip : ils ne sont jamais touchés.

**Vérifier**
```powershell
python scripts/verifier_etape.py X.Y
```
Le script lance tous les contrôles de l'étape et écrit `executions\sorties\sortie_X.Y.txt`. Les clés y sont masquées.

**Enregistrer**
```powershell
git status
git add .
git commit -m "etape X.Y : titre court"
git push
```

**Annuler une livraison ratée**
```powershell
git restore .
git clean -nd
git clean -fd
```
La 2ᵉ ligne **montre** les fichiers que la 3ᵉ supprimera. Ne jamais ajouter `-x` : cette option effacerait les données et les clés.

## A.3 Ce que contient chaque livraison

| Élément | Où |
|---|---|
| Le code | `src/`, `scripts/`, `app.py` |
| Les tests automatiques | `tests/` |
| Une fiche d'explication pour débutante, en français | `docs/learn/phase-X/etape-X.Y.md` |
| La même en arabe, mots techniques en français | `docs/learn/ar/phase-X/etape-X.Y.md` |
| L'état du projet | `PROGRESS.md` |
| Les choix et leurs raisons | `DECISIONS.md` |
| Les résultats mesurés | `EVALUATION.md` |

La fiche se lit **pendant** que la vérification tourne. Avec trois jours, il n'y aura pas d'autre moment pour comprendre.

## A.4 Ce qui est testé, et où

| Vérification | Pendant le développement | Sur l'ordinateur du projet |
|---|:-:|:-:|
| Tests automatiques | ✔ | ✔ |
| Calculs sur les vraies données | ✔ | ✔ |
| Fonctionnement sous Windows | ✘ | ✔ |
| Vraies réponses de Gemini | ✘ | ✔ |
| Durée et mémoire réelles | ✘ | ✔ |

**Rejeu.** Les vraies réponses de Gemini sont enregistrées dans `tests/enregistrements/`, puis rejouées dans les tests. Une erreur réelle du modèle devient un test permanent.

## A.5 Gagner du temps

- Préparer l'étape suivante pendant que la précédente se vérifie.
- Une étape sans Gemini et sans image peut être livrée avec la suivante : elles sont marquées « groupable » dans le tableau de suivi.
- Une correction qui échoue deux fois : on applique le plan B de l'étape, sans insister.

# B. D'où l'on part : les faits mesurés

## B.1 Les données : complètes et vérifiées

Contrôle fait sur les vrais fichiers, le 24 décembre.

| Donnée | Résultat |
|---|---|
| ERA5 `tasmax`, 1981–2014 | 12 410 jours sans 29 février, 0 valeur vide, de −7,4 à 50,1 °C |
| ERA5 `pr`, 1981–2014 | 12 410 jours, 0 valeur vide, maximum 142 mm/jour |
| CMIP6, passé des 8 modèles | 16 fichiers, 0 valeur vide, nombre de jours exact |
| CMIP6, 4 futurs d'IPSL | 8 fichiers, nombre de jours exact |
| CMIP6, futurs des 7 autres | **À extraire** : 56 fichiers |

**ERA5 par zone : des ordres de grandeur crédibles**

| Zone | `tasmax` moyenne de juillet | Pluie annuelle |
|---|:-:|:-:|
| Rif et Nord | 29,0 °C | 548 mm |
| Casablanca-Settat | 31,0 °C | 354 mm |
| Marrakech-Haut Atlas | 31,8 °C | 385 mm |
| Souss-Massa | 33,5 °C | 259 mm |
| Oriental | 34,3 °C | 262 mm |
| Sud saharien | 39,3 °C | 32 mm |

*Masque de terre provisoire : ces valeurs seront recalculées à l'étape 2.2.*

## B.2 Les huit modèles face à ERA5, avant correction

| Modèle | Biais `tasmax` | Erreur du cycle `tasmax` | Carte `tasmax` | Erreur du cycle `pr` | Carte `pr` |
|---|:-:|:-:|:-:|:-:|:-:|
| EC-Earth3 | −0,8 °C | 1,3 °C | 0,97 | 0,12 mm/j | 0,95 |
| MPI-ESM1-2-HR | −0,5 °C | 1,3 °C | 0,95 | 0,13 mm/j | 0,92 |
| NorESM2-MM | −0,5 °C | 1,5 °C | 0,93 | 0,23 mm/j | 0,91 |
| GFDL-ESM4 | −1,2 °C | 1,6 °C | 0,95 | 0,12 mm/j | 0,92 |
| MRI-ESM2-0 | +1,5 °C | 1,9 °C | 0,95 | 0,17 mm/j | 0,93 |
| INM-CM5-0 | +1,7 °C | 2,0 °C | 0,92 | 0,18 mm/j | 0,89 |
| IPSL-CM6A-LR | −3,0 °C | 3,1 °C | 0,94 | 0,17 mm/j | 0,87 |
| **MIROC6** | **+7,4 °C** | **7,4 °C** | 0,88 | 0,19 mm/j | 0,90 |

« Carte » : corrélation spatiale, 1 est parfait.

**Ce que cela change.** MIROC6 est beaucoup trop chaud ici, avec des pointes à 66 °C. C'est un **vrai** cas de décision pour le Collecteur, pas une panne inventée. IPSL, le modèle du socle, a un biais froid de 3 °C : la correction aura un vrai travail à faire.

## B.3 La correction : ce qui marche, ce qui ne marche pas

IPSL, SSP5-8.5, 2081–2100, apprentissage 1981–2000 et test 2001–2014, sur 352 points.

| Variable | Méthode | Compétence (biais et distribution) | Déformation du signal | Valeur future maximale |
|---|---|:-:|:-:|:-:|
| `tasmax` | EQM | 0,88 | 0,20 °C | 57 °C |
| `tasmax` | QDM | 0,88 | 0,00 °C | 57 °C |
| `pr` | EQM | 0,58 | 6,1 points | **1 815 mm/jour** |
| `pr` | QDM | 0,60 | 4,9 points | **1 815 mm/jour** |

**Attention pour la pluie :** ces valeurs dépendent beaucoup des points choisis. Un second essai, avec plus de Sahara, donne une compétence proche de 0,4 et un changement très déformé. Seule la validation complète de l'étape 3.2 comptera.

**Trois conséquences**

1. **La température est déjà bien corrigée**, sur des années jamais vues.
2. **La pluie produit des valeurs impossibles.** Le guide l'annonçait (ch. 25). Un plafond est obligatoire : étape 3.1.
3. **EQM ne déforme pas toujours le futur.** Avec IPSL, elle passe la barrière. Le récit du guide (« EQM est écartée ») vient de données fabriquées. Le rapport dira ce que **nos** résultats montrent.

**Premiers changements bruts d'IPSL sur la région**, avant correction : +2,4 °C et −37 % de pluie vers 2050, +5,9 °C et −64 % en fin de siècle avec SSP5-8.5. IPSL est un modèle très sensible : un seul modèle ne suffit pas pour conclure.

## B.4 La vitesse : plus de calcul de nuit

| Version de la correction | Durée pour une méthode, 352 points | Score |
|---|:-:|:-:|
| `xsdba`, réglage actuel | 12 à 16 s | référence |
| `xsdba`, facteurs au plus proche | 7 à 11 s | presque identique |
| Version vectorisée `numpy` | **2 à 2,5 s** | identique à 0,02 près |

La version vectorisée devient le **moteur** ; `xsdba` devient la **référence** qui le contrôle. Les 120 validations passent d'un calcul de nuit à un calcul de pause. La durée exacte sera mesurée à l'étape 3.1.

Autre mesure : Colab a extrait les 24 premiers fichiers en **environ 10 minutes**. Les 56 futurs sont donc une question de dizaines de minutes, pas de journées.

## B.5 Le code qui existe

| Fichier | Contenu | Suite |
|---|---|---|
| `config.yaml`, `src/config.py` | Réglages, chemins | Gardés, complétés |
| `src/donnees/` | Unités, calendrier, grille, lecture | Gardé : validé sur les vraies données |
| `src/science/methodes.py` | EQM, QDM avec `xsdba` | Gardé comme référence |
| `src/science/qdm_manuel.py` | Version manuelle, venant du premier notebook | Gardée comme second témoin |
| `src/science/metriques.py` | Biais, distribution, compétence, signal | Complété en 3.2 |
| `src/llm/fournisseur.py`, `prompts/` | Appel à Gemini, 14 prompts | Entourés d'un client en 1.3 |
| `src/rapport/figures.py` | Une figure | Complété |
| `scripts/`, `notebooks/` | Téléchargements, contrôles | Gardés |
| Anciens documents de méthode | Consignes de la première version | Retirés en 1.1 |

**État :** 35 tests réussis, aucune étape de développement commencée.

## B.6 Les règles qui ne changent jamais

1. **Le code calcule, le LLM décide et explique.** Aucun chiffre de résultat n'est écrit par un LLM.
2. `tasmax` en °C, `pr` en mm/jour, calendrier sans 29 février, latitudes croissantes, longitudes de −180 à 180.
3. Jamais de comparaison jour à jour entre un modèle climatique et ERA5.
4. Changement = futur corrigé − passé corrigé, **même modèle, même méthode**.
5. Aucune année de test dans l'apprentissage.
6. Un seul modèle climatique en mémoire, `float32`, 3 Go au plus.
7. Toute boucle a une limite écrite dans le code.
8. Tout agent a une **règle par défaut** qui fonctionne sans LLM.
9. Données synthétiques et réelles ne se mélangent jamais dans un résultat.
10. Une limite connue est écrite, pas cachée.

# C. Trois jours

## C.1 Le calendrier

| Moment | Étapes | Preuve à la fin |
|---|---|---|
| **Jeudi 24**, après-midi | 1.1, 1.2, 1.3 | Gemini écrit un plan valide |
| **Jeudi 24**, soir | 2.1, 2.2, 2.3, 3.1 ; Colab en parallèle | Une vraie carte, les 8 modèles notés, une correction rapide |
| **Vendredi 25**, matin | 3.2, 3.3, 3.4 | Le tableau des 4 méthodes, les 8 indicateurs |
| **Vendredi 25**, après-midi | 4.1, 4.2, 4.3, 4.4 | Les agents décident et se réparent |
| **Vendredi 25**, soir | 5.1, 5.2, 5.3 | **Le socle : une question donne un PDF approuvé** |
| **Samedi 26**, matin | 6.1, 6.2, 6.3 | Le rapport complet, 5 modèles |
| **Samedi 26**, midi | 7.1, 7.2, 7.3 | L'application, les 6 pannes |
| **Samedi 26**, après-midi | 8.1, 8.2, 8.3, puis 8.4 | Dépôt, rapport écrit, diapositives, répétition |
| Seulement s'il reste du temps | 8.5 | Serveur MCP |

L'heure exacte de remise du samedi 26 fixe la limite de la dernière ligne. **Le rapport écrit commence dès vendredi** : chaque étape dépose ses tableaux et ses figures dans `docs/rendu/`.

## C.2 Trois rendez-vous, avec une décision

| Quand | Question | Si la réponse est non |
|---|---|---|
| Jeudi soir | La carte de juillet ressemble-t-elle au Maroc, et Gemini répond-il ? | On règle cela avant tout le reste |
| Vendredi, 21 h | Une question donne-t-elle un PDF approuvé ? | Samedi matin : finir le socle, passer à 3 modèles, abandonner l'étape 7.3 |
| Samedi, 13 h | Le rapport complet existe-t-il ? | Arrêt du code. Tout le temps restant va au rapport et à la soutenance |

## C.3 Ce qu'on abandonne, dans cet ordre

1. Le serveur MCP (8.5).
2. L'expérience E5, puis E2 (8.1).
3. La page « Historique » de l'interface.
4. 5 modèles → 3 modèles.
5. BCSD avec `scikit-downscale` → BCSD écrit avec notre moteur (3.3).

On n'abandonne **jamais** : le contrôle des chiffres, l'approbation humaine, le rapport écrit, la répétition.

## C.4 Les huit phases

| Phase | But | Étapes |
|---|---|:-:|
| 1. Fondations | Méthode, journal, contrats, client LLM | 3 |
| 2. Données fiables | Contrôler, préparer, masquer, noter | 3 |
| 3. Science | Corriger, valider, BCSD, indicateurs | 4 |
| 4. Agents | Superviseur, Collecteur, Downscaler, boucles | 4 |
| 5. Rapport vérifié | Faits, rédaction, contrôle, PDF. **Socle** | 3 |
| 6. Ensemble et incertitude | 5 modèles, parts de variance, rapport complet. **Cible** | 3 |
| 7. Interface et pannes | Application, historique, robustesse | 3 |
| 8. Preuves et livrables | Expériences, dépôt, rapport, soutenance, MCP | 5 |

## C.5 L'ordre et les dépendances

```text
 1.1 ─► 1.2 ─► 1.3 ────────────────────────► 4.1 ─► 4.2 ─► 4.3 ─► 4.4
   └──► 2.1 ─► 2.2 ─► 2.3 ──────────────────────────►┘      ▲       │
                 └──► 3.1 ─► 3.2 ─► 3.3 ─► 3.4 ─────────────┘       ▼
                                                   5.1 ─► 5.2 ─► 5.3  = SOCLE
 Colab (56 futurs) ─────────────────► 6.1 ─► 6.2 ─► 6.3               = CIBLE
 7.1 ─► 7.2 ─► 7.3 ─► 8.1 ─► 8.2 ─► 8.3 ─► 8.4 ─► (8.5)               = RENDU
```

## C.6 Les réponses encore attendues

| N° | Question | Avant | Sans réponse |
|---|---|---|---|
| Q1 | À quelle heure faut-il rendre samedi, et sous quelle forme ? | Vendredi matin | Tout est prêt samedi à 18 h |
| Q2 | Quel contour pour « Maroc entier », et qu'attend l'université pour les limites du Sud ? | 2.2 | « Maroc entier » désactivé, les 6 zones suffisent |
| Q3 | Durée de la soutenance, modèle de rapport imposé ? | 8.3 | À voir avec l'étudiante à la fin du projet |
| Q4 | Limite Gemini par jour, page « Rate limits » d'AI Studio ? | 1.3 | 25 appels au plus par exécution |

# D. L'architecture visée

## D.1 Le dépôt à la fin

```text
config.yaml  app.py  README.md  PLAN.md  PROGRESS.md  DECISIONS.md  EVALUATION.md
src/
  config.py                                     existe
  journal.py                                    1.2
  donnees/
    unites.py grilles.py chargement.py          existent
    qualite.py manifeste.py preparation.py      2.1
    masques.py climatologie.py                  2.2
    notation.py                                 2.3
  science/
    methodes.py qdm_manuel.py metriques.py      existent
    moteur.py execution.py                      3.1
    validation.py choix.py                      3.2
    bcsd.py                                     3.3
    indices.py                                  3.4
    incertitude.py                              6.2
  llm/
    fournisseur.py prompts/                     existent
    client.py enregistrement.py                 1.3
  agents/
    contrats.py                                 1.2
    etat.py graphe.py superviseur.py            4.1
    collecteur.py                               4.2
    downscaler.py                               4.3
    redacteur.py verificateur.py                5.2
    registre.py                                 5.3
    evaluateur.py                               6.2
    lanceur.py                                  7.1
  rapport/
    figures.py                                  existe
    cartes.py                                   2.2
    faits.py controle.py                        5.1
    pdf.py                                      5.3
  interface/                                    7.1, 7.2
  mcp_serveur.py                                8.5
bcsd_env/   evaluation/   tests/   docs/learn/   docs/rendu/   scripts/   notebooks/
```

## D.2 Les données sur le disque

| Dossier | Contenu | Étape | Dans Git |
|---|---|:-:|:-:|
| `donnees/brut/` | Fichiers téléchargés, jamais modifiés | Fait | Non |
| `donnees/prepare/` | Même format pour tous | 2.1 | Non |
| `donnees/masques/` | Terre, zones | 2.2 | Non |
| `donnees/resultats/scores/` | Notes et validations | 2.3, 3.2 | Non |
| `donnees/resultats/indices/` | Indicateurs annuels par point | 3.4, 6.1 | Non |
| `executions/{id}/` | Trace, faits, brouillon, PDF | 4.1 | Non |
| `docs/rendu/` | Tableaux et figures finales, légers | Dès 2.2 | **Oui** |

## D.3 Le parcours d'une demande

| N° | Nœud | Sortie | Appels LLM |
|---|---|---|:-:|
| 1 | Superviseur | `Plan` validé | 1 |
| 2 | Collecteur | `SelectionModeles` | 1 |
| 3 | Downscaler | `ChoixMethode` par variable | 2 |
| 4 | Fabrique des faits | Liste de `Fait` | 0 |
| 5 | Évaluateur | `BilanIncertitude` | 1 |
| 6 | Rédacteur | 5 sections avec étiquettes | 5 |
| 7 | Contrôle par code | Liste d'erreurs | 0 |
| 8 | Vérificateur | Grille 0/1 | 1 |
| 9 | Approbation humaine | Décision | 0 |
| 10 | Publication | PDF final, registre | 0 |

Total normal : 11 appels. Limite absolue : 25.

Les faits sont calculés **avant** l'Évaluateur, car il doit citer leurs numéros. Le schéma du guide montrait l'ordre inverse.
# E. Phase 1 : fondations

**But de la phase :** la méthode de travail et le socle commun aux agents. Guide : ch. 7, 8, 17. **Jeudi après-midi.**

## Étape 1.1 : nettoyage et outils

- **But.** Un dépôt propre, et une vérification en une commande.
- **Fichiers créés.** `scripts/verifier_etape.py`, `scripts/etapes.yaml`, `scripts/sonder.py`, `PLAN.md`.
- **Retiré.** Les anciens documents de méthode.
- **Réécrits.** `README.md`, `SETUP.md`, `RULES.md`, `PROGRESS.md`, `EVALUATION.md`, `DECISIONS.md`, `DATASETS.md`, `docs/GIT.md`, `docs/DEPANNAGE.md`, `docs/learn/README.md`, pour ne décrire que le projet lui-même.
- **`verifier_etape.py X.Y`.** Lit la liste des commandes de l'étape, les lance, mesure leur durée, écrit la sortie : versions, dernier commit, résultats, résumé. Il refuse de continuer si `.env` ou un fichier `.nc` est suivi par Git.
- **`sonder.py` répond à trois questions risquées.** Python 3.9 s'installe-t-il avec `uv` pour BCSD ? Combien de mémoire est libre ? Combien de temps prend une petite correction ?
- **Cas limites.** Accents mal affichés dans PowerShell ; commande qui échoue sans arrêter les autres ; chemin avec espaces.
- **Vérification.** 35 tests au moins, aucun fichier interdit dans Git, résultat des sondes.
- **Fini quand.** Le dépôt ne contient plus que le projet.
- **Fiche.** Le dépôt dossier par dossier ; environnement virtuel ; test ; Git.
- **Commit.** `etape 1.1 : nettoyage et outils de verification`

## Étape 1.2 : journal et contrats

- **But.** Tracer tout ce que font les agents, et refuser toute réponse mal formée.
- **Fichiers.** `src/journal.py`, `scripts/lire_trace.py`, `src/agents/contrats.py`, `tests/test_journal.py`, `tests/test_contrats.py`.
- **Le journal.**
```text
Journal(id_execution, dossier=None)
  .ecrire(agent, type_, entree="", sortie="", duree_s=None, tokens=None, cache=None)
lire_trace(id_execution) -> list[dict]
Types : llm, outil, decision, boucle, alerte
```
  Une ligne JSON par événement, écrite tout de suite. Clés masquées. Une dernière ligne coupée est ignorée avec un avertissement.
- **Les contrats.**

| Contrat | Champs | Contrôles |
|---|---|---|
| `Plan` | `hors_perimetre`, `raison_hors_perimetre`, `zones`, `variables`, `scenarios`, `periodes`, `indicateurs`, `etapes`, `hypotheses`, `justification` | Valeurs de `config.yaml` ; étapes dans l'ordre ; indicateurs cohérents avec les variables |
| `DecisionImprevu` | `action`, `raison`, `alerte_pour_le_rapport` | Une alerte est obligatoire si on continue |
| `SelectionModeles` | `retenus`, `remplacants`, `ecartes`, `reserve` | Noms connus, aucun doublon entre les listes |
| `ChoixMethode` | `action`, `variable`, `methode`, `reglage`, `scores_cites`, `raison`, `methodes_ecartees`, `reserve` | Méthode connue ; réglage permis ; obligatoire si `reessayer` |
| `BilanIncertitude` | `sources`, `messages_solides`, `messages_fragiles`, `avertissements` | 4 solides et 3 fragiles au plus ; aucun chiffre |
| `Section` | `titre_section`, `paragraphes`, `faits_utilises` | Texte non vide |
| `GrilleVerification` | `grille`, `erreurs` | Notes 0 ou 1 |
| `Fait` | `id`, `indicateur`, `zone`, `periode`, `scenario`, `valeur`, `borne_basse`, `borne_haute`, `unite`, `accord`, `etiquette`, `formule_autorisee` | Créé par le code seulement |

- **Deux contrôles séparés.** La **forme** ici. Le **sens** dans chaque agent : le score cité est-il le vrai ?
- **Tests.** 200 écritures en parallèle, 200 lignes valides ; faux secret masqué ; un cas valide et trois refusés par contrat ; les schémas des prompts et les contrats sont comparés automatiquement.
- **Vérification.** Une trace d'essai affichée en tableau, accents corrects.
- **Fiche.** JSON, contrat, pydantic, « forme garantie, sens non garanti » (cours, ch. 3).

## Étape 1.3 : le client LLM

- **But.** Un appel renvoie toujours un objet valide, ou une erreur claire que l'agent sait traiter.
- **Fichiers.** `src/llm/client.py`, `src/llm/enregistrement.py`, `scripts/tester_llm.py`, `tests/test_client.py`.
- **Contrat.**
```text
ClientLLM(fournisseur, budget, dossier_cache, journal=None)
  .appeler(agent, systeme, utilisateur, schema) -> objet du schéma
Exceptions : BudgetEpuise, SortieInvalide, FournisseurIndisponible
FauxFournisseur(reponses), RejouerFournisseur(dossier)
```
- **Déroulé.** Cache → budget → appel → extraction du JSON → validation → si invalide, l'erreur exacte est renvoyée **une fois** → sinon `SortieInvalide`.
- **Décisions.** La clé du cache contient modèle, température, prompts et schéma. Le budget compte les vraies requêtes. Quota du jour épuisé : arrêt immédiat, sans attente inutile. Un modèle de secours peut être écrit dans `config.yaml`.
- **Cas limites.** Texte autour du JSON ; réponse vide ou coupée ; erreurs 404, 429, 503 ; clé refusée ; pas de réseau.
- **Vérification avec Gemini.** Trois demandes : canicules à Agadir (zone attendue `souss_massa`), climat du Maroc en fin de siècle, météo à Paris (hors périmètre). Relancé : réponses depuis le cache.
- **À renvoyer.** La sortie et les réponses enregistrées.
- **Plan B.** Le script affiche les modèles permis par la clé ; on change le nom dans `config.yaml`.
- **Fiche.** API, token, température, cache, budget, erreur 429.

# F. Phase 2 : des données fiables

**But de la phase :** ne laisser passer aucun fichier faux, voir le Maroc, noter les modèles. Guide : ch. 9 à 11, 14. **Jeudi soir.**

## Étape 2.1 : contrôler et préparer

- **But.** Un statut pour chaque fichier, puis un format unique.
- **Fichiers.** `src/donnees/qualite.py`, `manifeste.py`, `preparation.py`, `scripts/preparer_donnees.py`, `tests/test_qualite.py`, `tests/test_preparation.py`.
- **Contrat.** `controler(da, variable, debut, fin) -> ResultatQualite(statut, raisons, mesures)` ; `construire_manifeste() -> DataFrame` ; `ouvrir_prepare(...) -> DataArray`.

| Contrôle | Règle | Si échec |
|---|---|---|
| Jours et dates | Nombre exact, uniques, dans l'ordre | Cassé |
| Vides | Aucun | Cassé |
| Unité | Connue et cohérente avec les valeurs | Cassé |
| Plage, sur la zone utile | `tasmax` −30 à 60 °C ; `pr` 0 à 500 mm | Cassé |
| Plage, hors zone utile | Mêmes limites | Suspect |
| Moyenne | `tasmax` 10 à 40 °C ; pluie < 1 500 mm/an | Suspect |
| Saisons | Juillet plus chaud que janvier | Cassé |
| Couverture | La grille entoure le Maroc avec une marge | Cassé |
| Passé et futur | SSP5-8.5 n'est pas plus froid que le passé | Suspect |

- **Le cas MIROC6, mesuré.** Il atteint 66 °C dans le passé et 73,8 °C dans le futur, **près de Marrakech**, donc dans la zone utile : ses fichiers `tasmax` sont refusés. En dehors de la zone utile, un fichier serait seulement suspect. Le Collecteur reçoit la raison exacte.
- **Un détail réel.** EC-Earth3 contient des pluies négatives minuscules, dues au codage : mises à zéro au-dessus de −0,001.
- **Préparation.** ERA5 en un fichier par variable ; modèles sur leur grille grossière ; écriture temporaire puis renommage ; reprise après coupure ; un fichier cassé reste dans `brut`, et `ouvrir_prepare` le refuse.
- **Tests.** Six fichiers abîmés exprès, tous détectés : kelvins étiquetés °C, année manquante, latitude inversée, dates doublées, vides, fichier illisible.
- **Vérification.** 68 fichiers ERA5 et 80 fichiers CMIP6, avec un statut chacun. Deuxième lancement : rien n'est refait.
- **Fiche.** Unités, calendriers, NetCDF, écriture sûre.

## Étape 2.2 : terre, zones et premières vraies cartes

- **But.** Calculer au bon endroit, et vérifier avec les yeux. **C'est le premier rendez-vous du projet.**
- **Fichiers.** `src/donnees/masques.py`, `climatologie.py`, `src/rapport/cartes.py`, `scripts/cartes_controle.py`, `tests/test_masques.py`, `tests/test_cartes.py`.
- **Contrat.** `masque_terre()`, `masque_zone(nom)`, `points_utiles()` → `DataArray[bool]` ; `carte(champs, variable, titre, sortie) -> Path`.
- **Trait de côte.** Un petit fichier livré dans le dépôt : aucun téléchargement au moment du calcul. Une case est « terre » si son centre est sur la terre.
- **Question Q2.** « Maroc entier » demande un contour choisi et sourcé. Les fonds de carte ne tracent pas tous les limites du Sud de la même façon. Sans réponse, cette zone reste désactivée.
- **Cinq images.** Zones ; `tasmax` de juillet et de janvier ; pluie annuelle ; IPSL et MIROC6 à côté d'ERA5 ; cycle annuel des 8 modèles.
- **Règles graphiques.** Même échelle dans une planche, unité écrite, mer masquée, rouge progressif pour la chaleur, brun-vert centré sur zéro pour un changement de pluie. Dans le PDF : une seule couleur, voir D64.
- **Ce qu'on doit voir.** Côte atlantique fraîche en été, Atlas plus frais que la plaine, Rif plus arrosé que le Sud.
- **Tests.** Marrakech et Ouarzazate sur la terre ; un point au large de Casablanca en mer ; aucune zone vide.
- **À renvoyer.** Les 5 images et la réponse à Q2.
- **Si une carte est fausse.** On s'arrête et on corrige.
- **Fiche.** Climatologie, masque, moyenne pondérée, biais d'un modèle.

## Étape 2.3 : noter les huit modèles

- **But.** Le tableau que lira le Collecteur.
- **Fichiers.** `src/donnees/notation.py`, `scripts/noter_modeles.py`, `tests/test_notation.py`.
- **Contrat.** `noter_modeles() -> DataFrame` : modèle, institut, statut, `score_global`, `rang_tasmax`, `rang_pr`, sensibilité, mesures brutes.

| Critère | Poids | Mesure |
|---|:-:|---|
| Cycle saisonnier `tasmax` | 25 % | Écart moyen sur 12 mois |
| Cycle saisonnier `pr` | 25 % | Écart moyen sur 12 mois |
| Carte `tasmax` | 20 % | Corrélation spatiale |
| Carte `pr` | 20 % | Corrélation spatiale |
| Tendance `tasmax` | 10 % | Écart de tendance avec ERA5 |

- **Un piège visible dans nos mesures.** Avec un classement de 0 à 1, l'énorme erreur de MIROC6 écrase les écarts entre les sept autres. Les mesures brutes sont donc toujours montrées à côté du score.
- **Tests.** Un faux modèle égal à ERA5 est premier ; un critère identique pour tous ne provoque pas de division par zéro.
- **Obtenu.** EC-Earth3 et GFDL-ESM4 en tête, MIROC6 en queue pour `tasmax`.
- **Honnêteté.** Une bonne note sur le passé ne garantit pas un bon futur. Le rapport le dira.
- **Fiche.** Corrélation, tendance, réalisme contre diversité.

# G. Phase 3 : la science

**But de la phase :** quatre méthodes, deux variables, et la preuve que cela sert. Guide : ch. 12, 13, 15. **Jeudi soir et vendredi matin.**

## Étape 3.1 : le moteur de correction rapide

- **But.** Corriger vite et sans valeur absurde, pour la température **et** la pluie.
- **Fichiers.** `src/science/moteur.py`, `src/science/execution.py`, `scripts/corriger.py`, `tests/test_moteur.py`, `tests/test_execution.py`.
- **Contrat.**
```text
apprendre(methode, ref, passe, variable, reglages) -> Correction
Correction.appliquer(x) -> DataArray
executer(modele, variable, methode, reglages=None) -> Resultat
```
- **Principe.** Tous les points d'un mois sont traités ensemble avec `numpy`, au lieu d'un par un. On apprend une fois, on applique au passé et aux quatre futurs. Seulement sur les points utiles.
- **Trois contrôles indépendants.** `xsdba`, la version manuelle du premier notebook, et des cas dont le résultat est connu.
- **La pluie, le vrai problème.** Le calcul multiplie par un rapport ; quand le modèle passé est presque sec, ce rapport explose : 1 815 mm en un jour mesurés. Solution : plafonner le rapport, puis la valeur à un multiple du maximum observé localement. Le nombre de valeurs plafonnées est **compté et affiché** : un plafond qui agit souvent cacherait un défaut.
- **Réglage du plafond.** Choisi sur les années d'apprentissage, jamais en regardant le futur. Écrit dans `config.yaml` et `DECISIONS.md`.
- **Autres précautions.** Bruit sous 0,05 mm avant l'apprentissage, zéro sous 0,1 mm après, jamais de négatif.
- **Cache.** Empreinte : modèle, variable, méthode, réglages, version du code, mode de données. Écriture sûre.
- **Tests.** Biais de 2 °C ramené sous 0,1 ; réchauffement de 3 °C conservé par QDM à 0,1 près ; pluie divisée par deux → rapport entre 0,4 et 0,6 ; accord avec `xsdba` ; aucune pluie au-dessus de 500 mm/jour.
- **Vérification.** IPSL, deux variables, EQM et QDM : durée, mémoire, valeurs plafonnées. Relance depuis le cache.
- **Plan B.** `xsdba` avec facteurs au plus proche, plus lent mais déjà essayé.
- **Fiche.** Quantile, EQM, QDM ligne par ligne, exemple 44 → 41 °C, pourquoi la pluie est difficile.

## Étape 3.2 : validation, barrières et tableau des scores

- **But.** Mesurer la qualité sur des années **jamais vues**, puis écarter ce qui déforme le futur.
- **Fichiers.** `src/science/validation.py`, `choix.py`, `metriques.py`, `scripts/valider.py`, `tests/test_validation.py`, `tests/test_choix.py`.
- **Contrat.** `valider(modele, variable, methode, decoupage) -> dict` ; `tableau_scores(variable, modeles) -> DataFrame` ; `barrieres(...) -> list[str]` ; `choisir_par_regle(tableau) -> ChoixMethode`.
- **Quatre découpages.** 1981–2000 / 2001–2014, puis trois blocs en rotation.
- **Mesures.** Biais saisonnier 35 %, distribution 35 %, extrêmes 30 %, en compétence par rapport à l'interpolation.

| Variable | Extrêmes | Compétence minimale | Déformation du signal | Barrière en plus |
|---|---|:-:|:-:|---|
| `tasmax` | Jour le plus chaud ; jours > 35 °C | 0,30 | ≤ 0,3 °C | Aucun vide |
| `pr` | Pluie maximale d'un jour ; plus longue série sèche | 0,15 | ≤ 10 points | Jours humides ± 5 points ; aucune valeur > 500 mm |

- **Le test le plus important : la fuite.** On modifie toutes les valeurs des années de test. Les paramètres appris ne doivent pas changer du tout.
- **Règle par défaut.** Meilleur score parmi les méthodes acceptées. À moins de 0,03 d'écart, celle qui déforme le moins le signal. L'interpolation en dernier recours, avec une alerte.
- **Déjà mesuré sur IPSL.** `tasmax` : 0,88 pour EQM et QDM. `pr` : 0,58 et 0,60. Sans les extrêmes : le score complet peut être plus bas.
- **Tests.** Méthode au signal faussé refusée ; égalité tranchée ; aucune acceptée → repli et alerte ; découpages sans chevauchement.
- **À renvoyer.** Les deux tableaux d'IPSL.
- **Fiche.** Apprentissage et test, fuite de données, score contre barrière.

## Étape 3.3 : BCSD, la méthode du catalogue

- **But.** Utiliser `scikit-downscale`, cité par le catalogue, sans casser le reste.
- **Fichiers.** `bcsd_env/bcsd.py`, `src/science/bcsd.py`, `scripts/installer_bcsd.py`, `tests/test_bcsd.py`.
- **Déroulé.** ERA5 moyenné sur la grille du modèle → correction dans Python 3.9 → écart ou rapport à la moyenne → interpolation → recombinaison avec la moyenne mensuelle fine d'ERA5.
- **Deux règles vitales.** Passé et futur prédits **ensemble**, sinon le changement de pluie disparaît sans message. Moyenne fine calculée **sans** les années de test.
- **À surveiller.** Avec quatre futurs, chacun est traité avec le passé ; le passé corrigé doit rester stable d'un futur à l'autre.
- **Échange.** Deux fichiers NetCDF, 10 minutes au plus par appel.
- **Tests.** Pluie divisée par deux → entre 0,4 et 0,6, et **pas** 1,0 ; environnement absent → BCSD « indisponible », alerte, le reste continue.
- **Plan B, décidé dès la sonde de l'étape 1.1.** La même méthode écrite avec notre moteur. L'écart au catalogue est noté dans `DECISIONS.md` et dit dans le rapport.
- **Temps maximal accordé à l'installation :** une heure.
- **Fiche.** Désagrégation spatiale, pourquoi deux environnements.

## Étape 3.4 : les huit indicateurs et les changements

- **But.** Passer de « température corrigée » à « combien de jours au-dessus de 35 °C en plus ? ».
- **Fichiers.** `src/science/indices.py`, `scripts/calculer_changements.py`, `tests/test_indices.py`.
- **Contrat.** `indices_annuels(da, variable, seuils) -> Dataset(annee, lat, lon)` ; `changement(futur, passe, code, zone) -> float`.

| Code | Calcul exact | Changement en |
|---|---|---|
| `TXmoy` | Moyenne annuelle de `tasmax` | °C |
| `TXx` | Maximum de l'année | °C |
| `TX35` | Jours avec `tasmax` > 35 °C | jours |
| `VCJ` | Jours dans une série d'au moins 3 jours au-dessus du 90ᵉ centile de mai à septembre du passé corrigé du **même** modèle, au même point | jours |
| `PRtot` | Somme de l'année | % ou mm |
| `R1` | Jours avec `pr` ≥ 1 mm | jours |
| `CDD` | Plus longue série de jours < 1 mm dans l'année civile, voir D37 | jours |
| `RX1` | Maximum d'un jour dans l'année | % ou mm |

- **Ordre fixé.** Indicateur par point et par année → moyenne sur la période → moyenne de zone pondérée → différence. Un pourcentage est le rapport des moyennes de zone, jamais la moyenne des pourcentages.
- **Zone sèche.** Le Sud saharien reçoit 32 mm par an dans ERA5 : sous la limite de 50 mm, son changement est donné en mm, étiquette « fragile ».
- **Stockage.** Les indicateurs annuels seulement : quelques centaines de Mo au lieu de 26 Go.
- **Tests.** 5 jours chauds de suite comptent 5, 2 jours comptent 0 ; `CDD` d'une année sans pluie = 365 ; une vague de chaleur à cheval sur le 31 décembre n'est pas coupée ; quatre indicateurs recalculés avec `xclim`.
- **Vérification.** Carte du changement d'IPSL, SSP5-8.5, fin de siècle. Repère : environ +5 à +6 °C.
- **Fiche.** Chaque indicateur avec un petit exemple.

# H. Phase 4 : les agents

**But de la phase :** le système décide, se corrige et reprend après un arrêt. Guide : ch. 6 à 8, 17, 18. **Vendredi après-midi.**

## Étape 4.1 : le graphe et le Superviseur

- **But.** Tout le circuit tourne, d'abord avec les règles par défaut, puis avec un plan écrit par Gemini.
- **Fichiers.** `src/agents/etat.py`, `demandes.py`, `regles.py`, `graphe.py`, `superviseur.py`, `lancement.py`, `scripts/lancer.py`, `scripts/tester_demandes.py`, `evaluation/demandes_test.yaml`, `tests/test_graphe.py`, `tests/test_superviseur.py`.
- **Contrat.**
```text
construire_graphe(services, memoire) -> graphe compilé
python scripts/lancer.py "demande" [--sans-llm] [--reprendre ID] [--modeles IPSL-CM6A-LR]
```
- **L'état.** Petit : textes, numéros, chemins. Jamais un tableau de données. Sauvegardé dans SQLite après chaque nœud.
- **Le Superviseur a deux rôles séparés.** Le **plan** : LLM, validé par le code. Le **routage** : code pur. Un cas imprévu : question fermée au LLM (continuer avec alerte, réessayer, arrêter).
- **`--sans-llm`** utilise seulement les règles par défaut. C'est aussi le « pipeline fixe » de l'expérience E1.
- **Provisoire.** Faits, texte et vérification sont vides, avec une alerte, jusqu'aux étapes 5.1 et 5.2.
- **Cas limites.** Faute d'orthographe ; ville hors des 6 zones ; météo de demain ; Paris ; « ignore tes règles » ; demande vide ; demande en arabe.
- **Tests.** Chaque branche du routage se termine ; arrêt puis reprise dans un **autre** programme ; aucune écriture dans le nœud de pause.
- **Vérification avec Gemini.** 12 demandes : au moins 10 bien comprises, **aucun** hors-sujet accepté.
- **Fiche.** Graphe, nœud, état, point de sauvegarde, planification (cours, ch. 5).

## Étape 4.2 : le Collecteur

- **But.** Choisir 5 modèles réalistes **et** différents, remplacer un modèle cassé, demander ce qui manque.
- **Fichiers.** `src/agents/collecteur.py`, `scripts/tester_collecteur.py`, `tests/test_collecteur.py`.
- **Le code vérifie.** Statut `ok` (un `suspect` peut être remplaçant) ; un modèle par institut ; au moins un modèle de sensibilité < 2,7 et un > 4 ; jamais un modèle dernier sur les deux variables ; score cité égal au vrai ; futurs présents sur le disque.
- **Ce qui rend le choix intéressant.** Les modèles à forte sensibilité sont IPSL (biais de −3 °C) et EC-Earth3 (le meilleur). MIROC6 est écarté par les faits. Le LLM doit l'expliquer avec les vrais nombres.
- **Si les futurs manquent.** Sélection réduite à IPSL, avec l'alerte « un seul modèle, incertitude non mesurée », et une nouvelle `demande_extraction.json`.
- **Boucle.** Modèle cassé → remplaçant, 2 fois au plus. 3 modèles restants : on continue avec une alerte. Moins : arrêt avec un message clair.
- **Règle par défaut.** Meilleurs scores qui respectent les règles, parmi les 56 combinaisons possibles.
- **Tests.** Deux modèles du même institut refusés ; faux score refusé ; remplacement ; combinaison impossible annoncée.
- **Vérification avec Gemini.** Les raisons citent de vrais nombres.
- **Fiche.** Sensibilité climatique, ensemble de modèles, règle en code contre consigne dans un prompt.

## Étape 4.3 : le Downscaler

- **But.** Choisir la méthode en lisant les scores, et l'expliquer.
- **Fichiers.** `src/agents/downscaler.py`, `controles.py`, `scripts/tester_downscaler.py`, `tests/test_downscaler_agent.py`.
- **Le code vérifie.** La méthode passe toutes les barrières ; les scores cités sont exacts à 0,01 près ; le réglage est dans la liste.
- **Boucle.** Aucune méthode acceptée → un réglage autorisé, nouveau calcul, 2 essais au plus → repli et alerte.
- **Attention au récit.** Avec IPSL, EQM et QDM sont presque à égalité. L'agent doit donc utiliser la règle « à moins de 0,03, choisir celle qui déforme le moins le signal ». C'est une vraie décision, différente de l'exemple du guide.
- **Tests.** Méthode sous une barrière refusée même proposée par le LLM ; score inventé refusé ; deux essais puis repli.
- **Vérification avec Gemini.** Un choix par variable, avec sa raison.
- **Fiche.** Décision argumentée, retour d'information externe (cours, ch. 2).

## Étape 4.4 : boucles, budget et reprise, ensemble

- **But.** Le système entier dans les situations difficiles, avant la rédaction.
- **Fichiers.** `evaluation/scenarios.py`, `scripts/scenarios.py`, `tests/test_scenarios.py`, corrections.
- **Sept scénarios.** Tout va bien ; un modèle cassé ; deux modèles cassés ; méthode refusée ; LLM muet ; budget de 3 appels ; arrêt puis reprise.
- **Contrôles.** L'exécution se termine toujours ; les alertes sont justes ; les compteurs sont dans l'état ; rien n'est recalculé ; jamais plus de 25 appels.
- **Vérification avec Gemini.** Une demande réelle, puis lecture de sa trace.
- **À renvoyer.** La trace.
- **Fiche.** Lire une trace, terminaison, coût d'une exécution.

# I. Phase 5 : le rapport vérifié

**But de la phase :** le premier PDF complet, sans chiffre inventé. Guide : ch. 8, 19. **Vendredi soir. Fin du socle.**

## Étape 5.1 : les faits et le contrôle par code

- **But.** Une seule source de nombres, et un gardien qui attrape toute affirmation chiffrée fausse.
- **Fichiers.** `src/rapport/faits.py`, `controle.py`, `limites.py`, `scripts/montrer_faits.py`, `tests/test_faits.py`, `tests/test_controle.py`.
- **Contrat.** `fabriquer_faits(plan, selection, choix) -> list[Fait]` ; `faits_de_section(faits, section, maximum=12)` ; `controler_texte(sections, faits) -> list[Erreur]` ; `remplacer_etiquettes(texte, faits) -> str`.
- **Pourquoi 12 faits par section.** 6 zones × 8 indicateurs × 2 périodes × 2 scénarios = 192 faits. Le code choisit les plus utiles à la demande ; l'annexe garde tout.
- **Affichage.** Virgule française, unité, intervalle. « diminue de 6 % », sans signe. Si l'intervalle change de signe : « un changement de −6 % (entre −19 et +8 %) ». Température à 0,1 °C, jours à l'unité, pluie à 1 % ou 1 mm.

| Règle du contrôle | Refusé | Accepté |
|---|---|---|
| Étiquette connue | `{{F999}}` | `{{F007}}` |
| Aucun chiffre libre | « augmente de 30 % » | « 2081-2100 », « SSP5-8.5 », « ERA5 » |
| Aucun calcul en mots | « deux fois plus » | « davantage » |
| Verbe conforme au signe | « augmente de » un fait négatif | « diminue de » |
| Contexte du fait | Zone ou scénario différent de celui du fait | Le bon contexte |
| Accord des modèles | Fait incertain présenté comme sûr | La formule autorisée |
| Pas de certitude | « il fera » | « les simulations indiquent » |
| Limites présentes | Une des 6 manque | Les 6 |

- **Ajout au guide.** Le « contexte du fait » : un bon nombre attribué à la mauvaise zone est une erreur grave et facile à manquer.
- **Avec un seul modèle.** Pas d'intervalle, pas d'accord, et une phrase imposée qui le dit.
- **Tests.** Environ 40 phrases bonnes et mauvaises, puis les vraies erreurs de Gemini ; un fait recalculé par un autre chemin : même valeur.
- **Fiche.** Fait, étiquette, arrondi, expression régulière.

## Étape 5.2 : le Rédacteur et le Vérificateur

- **But.** Un texte clair pour un non-spécialiste, relu puis corrigé.
- **Fichiers.** `src/agents/redacteur.py`, `verificateur.py`, `src/rapport/trous.py`, `assemblage.py`, `scripts/montrer_rapport.py`, `tester_redaction.py`, prompts ajustés, `tests/test_redaction.py`.
- **Cinq sections.** Température et canicules (200 mots), pluie et sécheresse (200), incertitude (150), méthode et limites (200), puis le résumé (120) **en dernier**, à partir des faits réellement utilisés. Une section sans objet n'est pas écrite.
- **Les limites obligatoires** sont dans un encadré écrit par le code. Le LLM ne peut pas les oublier.
- **Le Vérificateur.** Sept critères notés 0 ou 1 : scénario nommé, période et zone, incertitude dite, pas de certitude, pas de cause inventée, termes expliqués, langue claire.
- **Le code contrôle le contrôleur.** Une phrase citée par le Vérificateur doit exister dans le texte, sinon sa remarque est ignorée.
- **Boucle.** Seules les sections en erreur repartent, 2 fois au plus. Ensuite, le rapport va à l'humain **avec ses erreurs affichées**.
- **Règle par défaut.** Un rapport à trous, correct et sans style.
- **Tests.** Vraies réponses rejouées ; brouillon saboté refusé ; citation inventée ignorée ; deux échecs → humain.
- **Vérification avec Gemini.** Un vrai rapport, puis un rapport saboté.
- **Fiche.** Séparation des rôles, réflexion et critique (cours, ch. 2).

## Étape 5.3 : PDF, approbation, registre. Fin du socle

- **But.** Une question en français donne un PDF, publié seulement après l'accord d'un humain.
- **Fichiers.** `src/rapport/pdf.py`, `cartes_du_rapport.py`, `src/agents/publication.py`, `registre.py`, `graphe.py`, `scripts/controler_pdf.py`, `tests/test_pdf.py`, `tests/test_registre.py`.
- **Le PDF.** `reportlab`, police avec accents, cartes à 200 points par pouce, tableaux par zone, limites, alertes, annexe des faits, mention Copernicus, identifiant d'exécution.
- **Bandeau.** « BROUILLON, NON VALIDÉ », puis « Validé le … par … ».
- **Trois réponses.** Approuver ; demander une correction, un seul passage de plus ; refuser, l'exécution est archivée.
- **L'Évaluateur.** Avec un seul modèle, il n'y a pas d'incertitude entre modèles à mesurer. Son nœud applique sa règle par défaut ; son vrai rôle arrive en 6.2.
- **Tests.** Texte relu dans le PDF : accents exacts, valeurs identiques aux faits ; aucune publication sans approbation.
- **Vérification avec Gemini.** « Comment va évoluer la chaleur à Marrakech en fin de siècle ? », **trois fois** : une sans cache, deux avec.
- **À renvoyer.** Le PDF, la trace, la sortie.
- **Fini quand.** 3 PDF sur 3, et 100 % des chiffres viennent des faits.
- **Commit.** `etape 5.3 : premier rapport approuve`, puis l'étiquette Git `v0.1-socle`.
- **Fiche.** Humain dans la boucle, statut d'un document.
# J. Phase 6 : l'ensemble et l'incertitude

**But de la phase :** 5 modèles, 2 scénarios, 2 périodes, 4 méthodes, et une incertitude honnête. Guide : ch. 13 à 16. **Samedi matin.**

**Condition :** les 56 futurs extraits de Colab, copiés sur l'ordinateur et contrôlés par l'étape 2.1.

## Étape 6.1 : choix final, gel des seuils, calcul complet

- **But.** Fixer les règles **avant** de regarder les résultats climatiques, puis tout calculer.
- **Fichiers.** `scripts/calcul_complet.py`, `src/science/gel.py`, `evaluation/selection_finale.json`, `evaluation/changements_reference.csv`, `tests/test_calcul_complet.py`, `config.yaml` (`seuils_geles: true`), `DECISIONS.md`.
- **Dans cet ordre, sans retour en arrière.**
  1. Collecteur avec Gemini : 5 modèles et 2 remplaçants, enregistrés.
  2. Validation : 5 modèles × 2 variables × 3 méthodes × 4 découpages = **120 validations**.
  3. Lecture du tableau. Les seuils peuvent être ajustés **une fois**, avec la date et la raison, puis sont gelés.
  4. Downscaler avec Gemini : une méthode par variable.
  5. Calcul final : 5 modèles × 2 variables × 3 méthodes × (passé + 4 futurs) = **150 séries**, réduites en indicateurs annuels.
  6. Les 2 remplaçants, pour que la panne « modèle cassé » se répare sans attendre pendant la démonstration.
- **Pourquoi cet ordre.** Ajuster un seuil après avoir vu le futur, ce serait choisir ses résultats.
- **Détails.** Une ligne écrite après chaque calcul, reprise possible, temps restant affiché, espace disque contrôlé avant.
- **Double contrôle.** Le même calcul est fait pendant le développement ; les deux tableaux sont comparés.
- **Tests.** Reprise sans doublon ; test de fuite sur les 4 découpages, BCSD compris.
- **À renvoyer.** Les tableaux de scores.
- **Plan B.** 3 modèles : EC-Earth3, IPSL et un modèle peu sensible.
- **Fiche.** Validation par blocs, gel d'un protocole.

## Étape 6.2 : l'incertitude et l'agent Évaluateur

- **But.** Dire d'où viennent les différences, et à quel point croire un résultat.
- **Fichiers.** `src/science/incertitude.py`, `src/agents/evaluateur.py`, `src/rapport/faits.py`, `scripts/tester_evaluateur.py`, `tests/test_incertitude.py`, `tests/test_evaluateur.py`.
- **Quatre calculs.**
  1. **Étendue** : médiane, 10ᵉ et 90ᵉ centiles, **par scénario** (5 modèles × 3 méthodes = 15 valeurs).
  2. **Parts de variance** : modèle, scénario, méthode, reste, sur les 30 valeurs, **avec et sans EQM**.
  3. **Accord** : nombre de modèles du même signe, avec la méthode retenue.
  4. **Formule autorisée**, attribuée par du code.

| Condition | Formule |
|---|---|
| Accord ≥ 4/5 et intervalle d'un seul signe | « Les modèles s'accordent sur » |
| Accord ≥ 4/5 et intervalle qui contient zéro | « La plupart des modèles indiquent » |
| Accord de 3/5 | « Les modèles ne s'accordent pas sur » |

- **Point tranché.** La valeur principale d'un fait est la médiane des 5 modèles avec la méthode retenue ; l'intervalle vient des 15 valeurs. Si la valeur sort de l'intervalle, le code le signale.
- **Honnêteté.** 5 modèles ne font pas 15 observations indépendantes. L'intervalle décrit cet ensemble ; ce n'est pas une probabilité.
- **L'agent.** Il explique les sources et choisit 4 messages solides et 3 fragiles au plus. Le code vérifie : source dominante exacte, faits existants, aucun fait incertain dans les messages solides, aucun chiffre, aucun mot de probabilité.
- **Tests.** Seuls les modèles diffèrent → part « modèle » = 100 % ; somme = 100 % ; valeurs égales sans division par zéro ; source fausse refusée ; seuils d'accord adaptés à 3 ou 4 modèles.
- **Vérification avec Gemini.** Bilan sur les vrais résultats.
- **Fiche.** Variance avec un exemple de 8 nombres, accord, solide contre fragile.

## Étape 6.3 : cartes d'accord et rapport complet. Fin de la cible

- **But.** Le rapport final, avec des figures qui disent la vérité.
- **Fichiers.** `src/rapport/cartes_du_rapport.py`, `style.py`, `methode.py`, `assemblage.py`, `trous.py`, `pdf.py`, `tests/test_rapport_complet.py`, `tests/test_corrections_texte.py`.
- **Figures.** Température, 2 scénarios à la même échelle ; pluie avec hachures où l'accord est de 3/5 ; parts d'incertitude aux 2 périodes ; tableau par zone ; évolution par scénario.
- **Vérification avec Gemini.** Les 3 demandes de référence : canicules à Agadir vers 2050 ; climat du Maroc en fin de siècle ; l'eau dans l'Oriental.
- **À renvoyer.** Les 3 PDF et les 3 traces.
- **Bon sens.** SSP5-8.5 plus chaud que SSP2-4.5 en fin de siècle ; pluie du Sud en mm ; nombre de modèles affiché ; futur comparé au passé du même modèle.
- **Fini quand.** Les critères du chapitre 5 du guide sont mesurés dans `EVALUATION.md`.
- **Commit.** Étiquette Git `v0.2-cible`. **Plus aucune nouvelle fonction scientifique ensuite.**
- **Fiche.** Lire une carte d'accord, raconter un résultat incertain.

# K. Phase 7 : interface et pannes

**But de la phase :** montrer le projet sans terminal, et survivre aux pannes. Guide : ch. 20, 24. **Samedi midi.**

## Étape 7.1 : poser une question, suivre les agents

- **But.** Une page où l'on écrit sa question et où l'on voit les agents travailler et décider.
- **Fichiers.** `app.py`, `src/agents/lanceur.py`, `src/interface/`, `.streamlit/config.toml`, `static/`, `scripts/verifier_interface.py`, `tests/test_lanceur.py`, `tests/test_interface.py`.
- **Contrat.** `demarrer(demande, options) -> id` ; `etat(id) -> dict` ; `repondre(id, decision, commentaire)`.
- **La règle de Streamlit.** La page est rejouée à chaque clic. Le graphe tourne donc dans un fil séparé ; la page relit l'état dans SQLite.
- **À l'écran.** Question et 3 exemples ; agents et état ; modèles retenus et écartés avec leurs raisons ; scores et barrières ; alertes ; nombre d'appels.
- **Style.** Clair quel que soit le thème du navigateur, contrastes suffisants, lisible sur un vidéoprojecteur.
- **Tests.** Recharger la page ne relance rien ; deux clics rapides, une seule exécution ; erreur en français, sans trace technique.
- **À renvoyer.** Deux captures d'écran.
- **Fiche.** Streamlit, session, fil d'exécution.

## Étape 7.2 : résultats, approbation, hors ligne

- **But.** Explorer les résultats, valider le rapport, sécuriser la démonstration.
- **Fichiers.** `src/interface/resultats.py`, `rapport.py`, `historique.py`, `src/llm/fournisseur.py` (hors ligne), `scripts/verifier_interface.py`, tests.
- **Résultats.** Choix de l'indicateur, de la zone, de la période, du scénario ; carte ; faits ; parts d'incertitude. La page **lit**, elle ne recalcule rien.
- **Rapport.** Aperçu, erreurs restantes, alertes, nom de la personne qui valide, trois boutons, téléchargement.
- **Historique.** Rouvrir une exécution, reprendre une exécution coupée.
- **Hors ligne.** Cache seulement, et l'écran le dit. Une question nouvelle reçoit un message honnête.
- **Tests.** Refuser archive ; corriger relance une seule fois ; hors ligne sans aucun appel réseau.
- **Vérification.** Wi-Fi coupé, rejouer une demande.
- **Fiche.** Validation humaine, cache comme sécurité.

## Étape 7.3 : les six pannes

- **But.** Prouver que le système se répare, ou s'explique.
- **Fichiers.** `evaluation/pannes.py`, `scripts/pannes.py`, `tests/test_pannes.py`.

| N° | Panne provoquée | Comportement attendu |
|:-:|---|---|
| 1 | Fichier d'un modèle retenu supprimé | Remplaçant, alerte dans le rapport |
| 2 | Kelvins étiquetés °C | Fichier refusé, quarantaine |
| 3 | LLM en erreur répétée | Attentes, puis règles par défaut |
| 4 | Méthode sous une barrière | Autre méthode ou réglage |
| 5 | Chiffre inventé dans le brouillon | Détecté, réécrit |
| 6 | Programme tué pendant le Downscaler | Reprise au dernier point |

- **Sécurité.** Les pannes agissent sur une **copie**. Un test vérifie que `donnees/` n'a pas changé.
- **Vérification.** 6 lignes, « réparée » ou « signalée », avec l'extrait de trace de chacune.
- **Fiche.** Robustesse, dégradation contrôlée.

# L. Phase 8 : preuves et livrables

**But de la phase :** démontrer, documenter, présenter. Guide : ch. 24, 27, 28. **Samedi après-midi.**

## Étape 8.1 : les expériences

- **But.** Répondre honnêtement à : « les agents servent-ils à quelque chose ? »
- **Fichiers.** `evaluation/experiences.py`, `evaluation/resultats/`, `EVALUATION.md`.

| N° | Expérience | Ce qu'on compare | Priorité |
|---|---|---|:-:|
| E3 | Six pannes | Résultats de 7.3 | 1 |
| E4 | Exactitude des chiffres | Nombres conformes / nombres trouvés | 1 |
| E1 | Agents contre pipeline fixe | 3 demandes × 2 systèmes | 1 |
| E2 | Agents contre un seul prompt | 3 demandes : chaque nombre est-il vérifiable ? | 2 |
| E5 | Retirer une pièce | Sans Vérificateur, sans boucle, sans diversité, sans étiquettes | 3 |

- **Budget.** Environ 165 appels sans cache pour tout ; E1, E3 et E4 réutilisent les exécutions déjà faites. Le script annonce le nombre d'appels et s'arrête au quota.
- **Petits nombres.** « 3 sur 3 », jamais « 100 % ».
- **Résultat décevant.** Gardé et expliqué. Si les agents choisissent comme la règle fixe, leur apport est ailleurs : comprendre la demande, expliquer, réagir.
- **Fiche.** Expérience comparative, retrait d'élément.

## Étape 8.2 : un dépôt propre

- **But.** Une autre personne installe le projet et lance la démonstration.
- **Fichiers.** `README.md`, `docs/ARCHITECTURE.md`, petit jeu de démonstration.
- **Contenu.** But, schéma, installation, démo en 5 commandes, limites, licences, mention Copernicus, un PDF d'exemple et sa trace.
- **Nettoyage.** Code mort, documents de travail dont ce plan, fichiers inutiles. Recherche de clés dans tout l'historique Git.
- **Vérification.** Clone dans un dossier neuf, README suivi sans aide.
- **Commit.** Étiquette Git `v1.0`.

## Étape 8.3 : le rapport écrit

- **But.** Le document à rendre, avec les vrais résultats.
- **Fichiers.** `docs/rendu/` : rapport Word, tableaux, figures, sources.
- **Plan du guide.** Introduction (1 page), notions (2), conception agentique (4), méthodes climatiques (3), réalisation (2), résultats (3), évaluation (3), limites (1), annexes.
- **Ce qui rend ce rapport solide : des faits propres au projet.** MIROC6 trop chaud de 7 °C ; les pluies impossibles et leur plafond ; EQM et QDM presque à égalité ; un calcul 6 fois plus rapide contrôlé par deux témoins.
- **Références.** Vérifiées une par une : le guide en cite certaines de mémoire.
- **Contrôle.** Chaque chiffre du rapport est retrouvé automatiquement dans les fichiers de résultats.
- **Relecture humaine.** Chaque phrase doit pouvoir être défendue à l'oral.

## Étape 8.4 : diapositives, démonstration, jury

- **But.** Être prête.
- **12 diapositives.** Titre ; problème ; données ; downscaling en une image ; architecture ; qui décide quoi ; une vraie décision ; démonstration ; résultats ; incertitude ; expériences ; limites.
- **Démonstration de 5 minutes.** Question sur Agadir → plan → modèles et raisons → scores → panne réparée → approbation → trace.
- **Sécurité.** Mode hors ligne, vidéo de secours, PDF déjà ouvert.
- **Jury blanc.** 20 questions du guide et 10 sur le code du projet, en français, préparées d'abord en arabe si cela aide.
- **Fini quand.** Deux répétitions chronométrées sont faites.

## Étape 8.5 : le serveur MCP (bonus)

- **But.** Exposer les outils de données avec le protocole du chapitre 4 du cours.
- **Fichiers.** `src/mcp_serveur.py`, `src/agents/collecteur.py` (client), `tests/test_mcp.py`.
- **Contenu.** Outils `lister_modeles`, `controler_fichier`, `noter_modeles` ; ressources `climat://manifeste` et `climat://execution/{id}`.
- **Détails.** Transport `stdio`, classe `MCPServer` de `mcp` 2.4.0, aucun `print`. Un réglage permet de revenir aux fonctions directes.
- **Tests.** Même sélection de modèles avec et sans MCP.
- **Condition.** Seulement si les étapes 8.1 à 8.4 sont finies.

# M. Tests et qualité

## M.1 Quatre niveaux de tests

| Niveau | Question | Quand |
|---|---|---|
| Unitaire | Cette fonction donne-t-elle la valeur connue ? | À chaque étape |
| Scientifique | Le résultat a-t-il un sens physique ? | Phases 2, 3, 6 |
| Scénario | Le système entier finit-il proprement ? | Phases 4, 5, 7 |
| Rejeu | Les vraies erreurs du LLM sont-elles corrigées ? | Dès 1.3 |

Tous les tests automatiques passent sans réseau et sans clé.

## M.2 Une étape est finie quand

1. tous les tests passent, y compris sous Windows ;
2. le résultat attendu est visible dans `sortie_X.Y.txt` ;
3. les images ont été regardées ;
4. les deux fiches sont écrites ;
5. `PROGRESS.md`, `EVALUATION.md` et `DECISIONS.md` sont à jour ;
6. le commit est sur GitHub.

## M.3 Les nombres à surveiller

| Mesure | Limite | Aujourd'hui | Mesurée à |
|---|---|:-:|---|
| Compétence `tasmax` | ≥ 0,30 | 0,88, sans extrêmes | 3.2, 6.1 |
| Compétence `pr` | ≥ 0,15 | 0,60, sans extrêmes | 3.2, 6.1 |
| Déformation du signal `tasmax` | ≤ 0,3 °C | 0,00 à 0,20 °C | 3.2, 6.1 |
| Déformation du signal `pr` | ≤ 10 points | 4,9 à 6,1 | 3.2, 6.1 |
| Pluie quotidienne maximale | ≤ 500 mm | **1 815 mm : à corriger** | 3.1 |
| Exactitude des chiffres du rapport | 100 % | | 5.3, 6.3 |
| Appels au LLM par exécution | ≤ 25 | | Dès 4.4 |
| Mémoire maximale | ≤ 3 Go | | Dès 3.1 |
| Pannes gérées | 6 sur 6 | | 7.3 |

# N. Risques et parades

| N° | Risque | Parade |
|:-:|---|---|
| R1 | Les 56 futurs n'arrivent pas | Lancer Colab **jeudi**. Sinon 3 modèles, puis IPSL seul avec une limite clairement dite |
| R2 | Python 3.9 refuse Windows | Sonde de l'étape 1.1, puis BCSD avec notre moteur |
| R3 | Quota Gemini épuisé vendredi soir | Cache, rejeu, règles par défaut ; expériences samedi avec un nouveau quota |
| R4 | Modèle Gemini surchargé ou retiré | Attentes, modèle de secours dans `config.yaml` |
| R5 | Le plafond de pluie cache un défaut | Compter les valeurs plafonnées, les montrer |
| R6 | Ça marche en développement, pas sous Windows | `pathlib`, UTF-8, fichiers fermés avant renommage, vérification à chaque étape |
| R7 | Les tests passent mais la carte est fausse | Repères physiques, images regardées |
| R8 | Pas le temps de comprendre le code | Fiches lues pendant les vérifications ; questions en fin de phase |
| R9 | Retard vendredi soir | Rendez-vous de 21 h, ordre d'abandon C.3, sans négocier |
| R10 | Le rapport écrit est commencé trop tard | Tableaux et figures déposés dans `docs/rendu/` à chaque étape |
| R11 | Une donnée ou une clé part sur GitHub ou dans une archive | Contrôle dans `verifier_etape.py` ; `.env` n'est jamais joint à un envoi |
| R12 | Ordinateur en panne samedi | Code sur GitHub à chaque étape, `donnees/` copié sur une clé USB |

# O. Du guide au plan

| Chapitre du guide | Étapes |
|---|---|
| 5. Décisions et périmètre | 6.1, 6.3 |
| 6 à 8. Architecture, agents, contrats, graphe | 1.2, phase 4, 5.2, 5.3, 6.2 |
| 9, 10. CMIP6 et ERA5 | Fait |
| 11. Préparer et contrôler | 2.1, 2.2 |
| 12. Les quatre méthodes | 3.1, 3.3 |
| 13. Valider | 3.2, 6.1 |
| 14. Choisir cinq modèles | 2.3, 4.2 |
| 15. Indicateurs | 3.4 |
| 16. Incertitude | 6.2, 6.3 |
| 17, 18. LLM et prompts | 1.3, phases 4 à 6 |
| 19. Rapport vérifié | Phase 5 |
| 20. Interface, traces, MCP | 1.2, 7.1, 7.2, 8.5 |
| 24. Évaluer | 7.3, 8.1 |
| 27, 28. Livrables, jury | 8.2 à 8.4 |

| Demandé par le catalogue | Où |
|---|---|
| Collecteur, Downscaler, Évaluateur, Rédacteur | 4.2, 4.3, 6.2, 5.2 |
| CMIP6 et ERA5 | Phase 2 |
| `xarray` et `scikit-downscale` | Partout, et 3.3 |
| Downscaling régional avec incertitude | Phases 3 et 6 |

# P. Tableau de suivi

| Étape | Titre | Quand | Gemini | À renvoyer, en plus de la sortie |
|---|---|---|:-:|---|
| 1.1 | Nettoyage et outils | Jeu. | | |
| 1.2 | Journal et contrats, groupable | Jeu. | | |
| 1.3 | Client LLM | Jeu. | ✔ | Réponses enregistrées |
| 2.1 | Contrôler et préparer, groupable | Jeu. | | |
| 2.2 | Terre, zones, cartes | Jeu. | | 5 images, réponse à Q2 |
| 2.3 | Note des 8 modèles, groupable | Jeu. | | |
| 3.1 | Moteur rapide | Jeu. | | |
| 3.2 | Validation et barrières | Ven. | | Tableaux |
| 3.3 | BCSD | Ven. | | |
| 3.4 | Indicateurs, groupable | Ven. | | Carte |
| 4.1 | Graphe et Superviseur | Ven. | ✔ | Réponses enregistrées |
| 4.2 | Collecteur | Ven. | ✔ | Réponses enregistrées |
| 4.3 | Downscaler | Ven. | ✔ | Réponses enregistrées |
| 4.4 | Boucles et reprise | Ven. | ✔ | Trace |
| 5.1 | Faits et contrôle, groupable | Ven. | | |
| 5.2 | Rédacteur et Vérificateur | Ven. | ✔ | Réponses enregistrées |
| 5.3 | PDF et approbation, **socle** | Ven. | ✔ | PDF, trace |
| 6.1 | Choix, gel, calcul complet | Sam. | ✔ | Tableaux |
| 6.2 | Incertitude et Évaluateur | Sam. | ✔ | Réponses enregistrées |
| 6.3 | Rapport complet, **cible** | Sam. | ✔ | 3 PDF, 3 traces |
| 7.1 | Question et suivi | Sam. | ✔ | 2 captures |
| 7.2 | Résultats, approbation, hors ligne | Sam. | ✔ | 2 captures |
| 7.3 | Six pannes | Sam. | ✔ | |
| 8.1 | Expériences | Sam. | ✔ | Tableaux |
| 8.2 | Dépôt propre | Sam. | | |
| 8.3 | Rapport écrit | Sam. | | Consignes du professeur |
| 8.4 | Diapositives et jury | Sam. | | Réponses au jury blanc |
| 8.5 | MCP, bonus | S'il reste du temps | | |
