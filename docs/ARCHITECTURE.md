# ARCHITECTURE : agents, contrats, graphe, dépôt

## 1. Vue d'ensemble

```text
 demande ─► SUPERVISEUR ─► Collecteur ─► Downscaler ─► faits (code) ─► Évaluateur ─► Rédacteur ─► Vérificateur ─► HUMAIN ─► PDF
                              ▲  │            ▲  │                                       ▲               │
                              └──┘ modèle     └──┘ score trop                            └───────────────┘
                                   cassé           faible                                    erreur dans le texte
```
Dans le code, chaque agent rend la main au Superviseur, qui choisit la suite. Les agents ne se parlent pas : ils lisent et écrivent un **état partagé**.

**Deux temps séparés.** Les téléchargements durent des heures : ils sont faits une fois, avant. Une exécution des agents lit des données déjà préparées.

## 2. L'état (`src/agents/etat.py`)

Petit : des chemins et des résumés, jamais des tableaux de données.

| Champ | Type | Écrit par |
|---|---|---|
| `id_execution`, `demande` | texte | Départ |
| `plan` | `Plan` | Superviseur |
| `selection` | `SelectionModeles` | Collecteur |
| `choix_methodes` | variable → `ChoixMethode` | Downscaler |
| `chemins` | nom → chemin | Tous |
| `bilan` | `BilanIncertitude` | Évaluateur |
| `faits` | liste de `Fait` | Code |
| `brouillon` | section → texte avec étiquettes | Rédacteur |
| `verification` | `GrilleVerification` | Vérificateur |
| `essais` | boucle → nombre : `modele`, `methode`, `redaction`, `imprevu`, `humain` | Code |
| `modeles_casses` | liste, on ajoute sans effacer | Collecteur, Downscaler |
| `reglages_essayes` | variable → réglages, le dernier est à calculer | Downscaler |
| `a_corriger` | erreurs que le Rédacteur doit traiter | Superviseur |
| `pdf`, `valide_par` | brouillon, cartes, empreinte ; nom du relecteur | Mise en page ; humain |
| `erreur` | étape, type, message | Code, quand un nœud échoue |
| `statut`, `message`, `options` | textes | Code |
| `appels_llm` | entier | Client LLM |
| `alertes` | liste, on ajoute sans effacer | Tous |
| `decision_humaine` | `approuver`, `corriger`, `refuser` | Humain |

## 3. Les contrats (`src/agents/contrats.py`)

Les champs exacts sont dans la ligne « Schéma » de chaque prompt de `src/llm/prompts/`. Le contrat ajoute les contrôles.

| Contrat | Contrôles en plus de la forme |
|---|---|
| `Plan` | Valeurs prises dans `config.yaml` ; les cinq étapes, dans l'ordre ; indicateurs cohérents avec les variables ; si `hors_perimetre`, une raison et des listes vidées |
| `DecisionImprevu` | Action parmi trois ; une alerte si on continue |
| `SelectionModeles` | Noms connus, sans doublon entre les listes. Le nombre (1 pour le socle, 5 pour la cible) est contrôlé par le Collecteur |
| `ChoixMethode` | Méthode connue ; réglage dans la liste autorisée, obligatoire pour réessayer |
| `BilanIncertitude` | Au plus 4 messages solides et 3 fragiles ; aucun chiffre libre |
| `Section` | Titre et paragraphes non vides |
| `Fait` | Créé **par le code** : `id`, `indicateur`, `zone`, `periode`, `scenario`, `valeur`, `borne_basse`, `borne_haute`, `unite`, `accord`, `etiquette`, `formule_autorisee`. Avec un seul modèle : ni bornes ni accord |
| `GrilleVerification` | Sept critères notés 0 ou 1 par section ; une erreur a une section, un critère, une phrase et une correction |

**Forme et sens sont deux contrôles différents.** Un JSON valide peut citer un score faux. Le code compare donc `score_cite` et `scores_cites` au vrai tableau.

## 4. Règles métier vérifiées par du code

**Collecteur :** statut `ok`, `suspect` permis pour un remplaçant ; un seul modèle par institut ; au moins un modèle de sensibilité < 2,7 et un > 4 ; jamais un modèle dernier sur les deux variables. Chaque nombre écrit dans une raison doit exister dans le tableau des candidats. *Un seul modèle est possible avec `--modeles`, ou si les autres manquent : une alerte le dit.*

**Downscaler :** la méthode choisie passe toutes les barrières ; aucune autre méthode acceptée n'est nettement meilleure sans déformer plus le futur ; scores cités exacts à 0,01 près ; l'interpolation n'est choisie qu'en dernier recours.

**Rapport (avant le LLM Vérificateur) :**
| Contrôle | Exemple refusé |
|---|---|
| Étiquette connue | `{{F999}}` |
| Aucun chiffre libre, sauf années des périodes et noms de scénarios | « augmente de 30 % » |
| Aucun calcul en mots | « deux fois plus », « la moitié » |
| Sens du verbe conforme au signe | « augmente de {{F021}} » si F021 est négatif |
| Formule d'accord présente pour un fait incertain | |
| Toutes les limites de `PROJECT_SPEC.md` présentes | |

## 5. Routage du Superviseur (`src/agents/superviseur.py`)

```text
si un nœud a échoué                        → IMPRÉVU : réessayer, secours avec alerte, ou FIN
si pas de plan                             → plan par LLM, contrôlé ; sinon plan par mots-clés, avec alerte
si plan hors périmètre                     → FIN avec une réponse polie
si pas de sélection                        → COLLECTEUR
si un modèle retenu est cassé
    et essais.modele < 2                   → COLLECTEUR (remplaçant), la suite est refaite
    sinon, 3 modèles valides ou plus       → continuer, alerte « ensemble réduit »
    sinon                                  → FIN avec un message clair
si aucune méthode choisie                  → DOWNSCALER
si une variable reste sans méthode
    et essais.methode < 2                  → DOWNSCALER
    sinon                                  → méthode de repli, alerte
si pas de faits                            → FAITS (code), avec les sources d'incertitude
si pas de bilan                            → EVALUATEUR
si pas de brouillon                        → REDACTEUR
si brouillon non vérifié                   → VERIFICATEUR
si erreurs et essais.redaction < 2         → REDACTEUR
si pas de brouillon PDF                    → MISE EN PAGE (code)
sinon                                      → APPROBATION (pause humaine)
    approuver → PUBLICATION   corriger → REDACTEUR, une fois   refuser → FIN
```
Chaque branche se termine. Les compteurs augmentent **dans l'état**, jamais dans une variable du module.
Le premier passage dans un agent n'est pas un « essai » : on compte seulement les nouveaux.
Budget LLM épuisé : l'exécution continue avec les règles par défaut et une alerte (D39).

## 6. LangGraph : ce qui a été testé
- `langgraph` 1.3.5, `langgraph-checkpoint-sqlite` 3.2.0.
- `StateGraph`, `Command(goto=..., update=...)`, `interrupt(...)`, `Command(resume=...)`, `SqliteSaver(sqlite3.connect(chemin, check_same_thread=False))`.
- L'identifiant d'exécution est le `thread_id`. La reprise marche depuis un autre programme.
- **Piège :** à la reprise après `interrupt`, le nœud est rejoué **depuis son début**. Les écritures vont dans le nœud suivant.
- `durability="sync"` : l'état est sur le disque avant que le nœud suivant démarre. Testé en tuant le programme.

### L'application
`app.py` ne garde rien : `src/agents/lanceur.py` fait tourner les agents dans un fil séparé, et la page relit l'état (SQLite) et la trace chaque seconde.

```text
clic ─► lanceur.demarrer ─► fil séparé ─► graphe ─► SQLite + trace.jsonl
                 │                                        ▲
                 └─► identifiant dans l'adresse ─► page ──┘ lit seulement
```

## 7. Cache des calculs
Avant un calcul, le code fabrique une empreinte : modèle, variable, scénario, période, méthode, réglages, version du code, mode de données. Même empreinte : résultat réutilisé. Les résultats synthétiques et réels ne se mélangent jamais.

**Démonstration.** Avec `MODE_DONNEES=demo`, les séries quotidiennes sont absentes : l'empreinte ne dépend plus que de la configuration et des versions, donc elle est la même sur tous les ordinateurs. L'application lit les résultats livrés dans `donnees_demo/` et refuse tout nouveau calcul.

## 8. Dépôt

```text
src/
  config.py  journal.py
  donnees/   unites  grilles  chargement  qualite  manifeste  masques  preparation  notation
  science/   methodes  qdm_manuel  metriques  execution  validation  bcsd  indices  gel  incertitude
  llm/       fournisseur  client  compteur  enregistrement  prompts/
  agents/    contrats  controles  etat  demandes  regles  graphe  lancement  lanceur  superviseur  collecteur  downscaler  evaluateur  redacteur  verificateur  publication  registre
  rapport/   faits  controle  trous  limites  methode  assemblage  style  cartes_du_rapport  pdf  cartes  figures
  interface/ accueil  suivi  resultats  rapport  historique  recit  style
static/                   polices et photo de la page, lues sans Internet
app.py                    interface Streamlit
scripts/  tests/  evaluation/  notebooks/  bcsd_env/
donnees_demo/             vrais résultats et réponses gardées, moins de 1 Mo
donnees/  executions/     ignorés par Git
```
