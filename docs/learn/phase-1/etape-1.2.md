# Étape 1.2 : journal et contrats

> Phase 1 · 24 décembre 2026 · Fichiers : `src/journal.py`, `scripts/lire_trace.py`, `src/agents/contrats.py`, `tests/test_journal.py`, `tests/test_contrats.py`

## 1. En une minute

Bientôt, six agents vont travailler ensemble. Deux problèmes arrivent alors. D'abord, si le résultat est étrange, **qui a décidé quoi ?** Le **journal** répond : il note chaque action. Ensuite, un modèle de langage peut répondre n'importe quoi. Le **contrat** vérifie sa réponse avant que le programme l'utilise.

## 2. Où on est dans le projet

```text
1.1 outils de contrôle  →  1.2 journal + contrats  →  1.3 appels au LLM
                                                       (il écrit dans le journal
                                                        et valide avec les contrats)
```

## 3. Les notions à connaître

### JSON
- **C'est quoi ?** Une façon d'écrire des données en texte : `{"zone": "souss_massa", "annee": 2050}`.
- **Pourquoi ici ?** Un humain le lit, un programme aussi. Les agents répondent en JSON.

### JSON Lines (`.jsonl`)
- **C'est quoi ?** Un fichier avec **un JSON par ligne**.
- **Pourquoi ici ?** On ajoute une ligne à la fin, sans relire le reste. Si le programme s'arrête brutalement, on perd au plus la dernière ligne.

### Trace
- **C'est quoi ?** L'histoire complète d'une exécution : qui, quand, avec quelle entrée, quelle sortie, combien de temps.

### Contrat et pydantic
- **C'est quoi ?** Un contrat est la liste des champs attendus, avec leur type et leurs valeurs permises. `pydantic` est la bibliothèque qui le vérifie.
- **Exemple :** le contrat `Plan` accepte la zone `souss_massa` et refuse `paris`.

### Forme et sens
- **Forme :** le champ `score_cite` existe et contient un nombre. Le contrat le garantit.
- **Sens :** ce nombre est le **vrai** score. Le contrat ne peut pas le savoir ; l'agent le compare au vrai tableau.
- **À retenir :** « forme garantie, sens non garanti ».

### Verrou (`Lock`)
- **C'est quoi ?** Une clé que se partagent plusieurs tâches parallèles : une seule écrit à la fois.
- **Pourquoi ici ?** Sans verrou, deux lignes pourraient se mélanger.

## 4. Ce qui a été fait, fichier par fichier

### `src/journal.py`

```python
j = Journal("ma_execution")
j.ecrire("downscaler", "decision", "tasmax", "QDM retenue", duree_s=1.2)
```
Le fichier est `executions/ma_execution/trace.jsonl`.

| Type d'événement | Quand |
|---|---|
| `llm` | Un appel au modèle de langage |
| `outil` | Un calcul fait par le code |
| `decision` | Un agent choisit |
| `boucle` | On recommence une étape |
| `alerte` | Un problème à signaler au lecteur |

```python
texte = masquer(str(valeur), self._secrets)
coupe = len(texte) - LONGUEUR_MAX
```
On masque les clés **avant** de couper un texte trop long. Dans l'autre ordre, une moitié de clé pourrait rester visible.

`_reparer_fin` : après un arrêt brutal, la dernière ligne n'est pas finie. On ajoute un retour à la ligne, pour que l'événement suivant ne se colle pas à elle.

`lire_trace` : relit le fichier. Une ligne abîmée est ignorée, **avec un avertissement**.

### `scripts/lire_trace.py`
Affiche la trace en tableau, avec le nombre d'appels et de tokens à la fin.

### `src/agents/contrats.py`

| Contrat | Qui le remplit | Exemple de refus |
|---|---|---|
| `Plan` | Superviseur | Zone `paris` ; `CDD` (pluie) demandé avec la seule variable `tasmax` |
| `DecisionImprevu` | Superviseur | Continuer sans écrire d'alerte |
| `SelectionModeles` | Collecteur | Un modèle à la fois retenu et écarté |
| `ChoixMethode` | Downscaler | Réessayer sans dire quel réglage |
| `BilanIncertitude` | Évaluateur | Cinq messages solides ; « hausse de 30 % » |
| `Section` | Rédacteur | Un paragraphe vide |
| `GrilleVerification` | Vérificateur | Une note de 2 ; un critère oublié |
| `Fait` | **Le code seulement** | Borne basse plus grande que la borne haute |

```python
hors_perimetre: bool
zones: list[str]
```
Chaque ligne donne un nom de champ et son type. `bool` : vrai ou faux. `list[str]` : une liste de textes.

```python
@model_validator(mode="after")
```
Cette fonction est lancée après le contrôle des types. Elle vérifie ce qui concerne **plusieurs champs** à la fois.

`chiffres_libres` : trouve les nombres écrits par le modèle de langage. « augmente de 30 % » est refusé. « 2081-2100 », « SSP5-8.5 » et `{{F012}}` sont permis. C'est la règle centrale du projet : **aucun nombre ne vient du LLM**.

Le message d'erreur est précis, car il est renvoyé au modèle de langage pour qu'il se corrige :
```text
zones : valeurs inconnues ['paris']. Valeurs permises : ['rif_nord', 'casablanca_settat', ...].
```

## 5. Les bibliothèques et fonctions nouvelles

| Nom | C'est quoi | Pourquoi celle-ci |
|---|---|---|
| `pydantic` | Vérifie la forme des données | Messages d'erreur précis, très utilisée avec les LLM |
| `json` | Lit et écrit du JSON | Fournie avec Python |
| `threading.Lock` | Un verrou | Fourni avec Python |

## 6. Les tests

| Test | Ce qu'il empêche |
|---|---|
| 200 écritures en parallèle | Des lignes perdues ou mélangées |
| Clé masquée, même à cheval sur la coupure | Une clé visible dans une trace |
| Ligne coupée, puis reprise | Une trace illisible après un arrêt |
| Un cas valide et au moins trois refus par contrat | Un contrat trop souple ou trop strict |
| Prompt et contrat identiques | On demande un champ au LLM, et le code en attend un autre |

Le dernier est le plus utile : le schéma est écrit **deux fois**, dans le prompt et dans le contrat. Le test les compare champ par champ.

## 7. Toutes les commandes de l'étape

| Commande | Ce qu'elle fait |
|---|---|
| `python scripts/verifier_etape.py 1.2` | Tous les contrôles de l'étape |
| `python scripts/lire_trace.py --essai` | Fabrique une petite trace et l'affiche |
| `python scripts/lire_trace.py` | Affiche la dernière exécution |
| `python scripts/lire_trace.py ID --type alerte` | Seulement les alertes de l'exécution `ID` |
| `python scripts/lire_trace.py ID --complet` | Les textes entiers |

## 8. Les choix, et les autres possibilités

- **Un fichier texte** plutôt qu'une base de données : on l'ouvre dans n'importe quel éditeur.
- **Un champ en trop est ignoré, un champ absent est refusé.** Refuser un champ en trop coûterait un appel au LLM pour rien.
- **Le nombre de modèles n'est pas dans le contrat.** Le socle utilise un modèle, la cible cinq : c'est une règle du Collecteur.

## 9. Erreurs rencontrées

Une ligne coupée au milieu d'un accent n'est même plus du texte valide. La lecture se fait donc ligne par ligne, en octets.

## 10. Ce qui n'est pas parfait

- Le contrat ne voit pas les nombres écrits en lettres (« trente »). Le contrôle de l'étape 5.1 s'en charge.
- Les textes de plus de 20 000 caractères sont coupés dans la trace.

## 11. Le jury peut demander

**Pourquoi des contrats, si le modèle de langage est bon ?**
Il est bon souvent, pas toujours. Un champ oublié ferait planter le programme plus loin, à un endroit difficile à comprendre. Ici, l'erreur est vue tout de suite et le modèle peut se corriger.

**Un contrat valide veut-il dire une réponse juste ?**
Non. Il garantit la forme. Le sens est contrôlé par chaque agent, par exemple en comparant le score cité au vrai score.

**Comment prouver ce que les agents ont fait ?**
Avec la trace : chaque appel, décision, retour en arrière et alerte y est daté.

## 12. Vérifie que tu as compris

1. Pourquoi un JSON par ligne plutôt qu'un seul grand JSON ?
2. Quel type d'événement note-t-on quand le Vérificateur renvoie le texte au Rédacteur ?
3. Le contrat `Plan` reçoit `variables: ["tasmax"]` et `indicateurs: ["PRtot"]`. Que se passe-t-il ?
4. Qui a le droit de créer un `Fait` ?
5. Le LLM écrit un score de 0,95 alors que le vrai est 0,88. Le contrat le voit-il ?

---
**Réponses :** 1. On ajoute sans relire, et un arrêt n'abîme que la dernière ligne. 2. `boucle`. 3. Refus : `PRtot` demande la variable `pr`. 4. Le code seulement. 5. Non : la forme est bonne. C'est l'agent qui compare au vrai tableau.
