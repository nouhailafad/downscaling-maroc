# Étape 1.1 : nettoyage et outils

> Phase 1 · 24 décembre 2026 · Fichiers : `scripts/verifier_etape.py`, `scripts/etapes.yaml`, `scripts/sonder.py`, `tests/test_outils.py`, `PLAN.md`
>
> C'est la première fiche : elle explique aussi **tout le code de base**. Elle est donc plus longue que les suivantes.

## 1. En une minute

Le projet va grandir pendant 28 étapes. À chaque étape, il faut savoir si tout marche encore. Au lieu de taper cinq commandes et de copier cinq textes, on lance **une seule commande**, `verifier_etape.py`. Elle fait tous les contrôles et écrit un seul fichier de résultat.

On répond aussi tôt à trois questions risquées : l'ordinateur a-t-il assez de mémoire ? À quelle vitesse calcule-t-il ? Une vieille bibliothèque, `scikit-downscale`, marche-t-elle sous Windows ? Si la réponse est non, on veut le savoir aujourd'hui, pas la veille de la remise.

## 2. Où on est dans le projet

```text
AVANT                      ÉTAPE 1.1                     ENSUITE
lire les données     →     une commande de contrôle  →   1.2 journal et contrats
corriger un modèle         trois sondes                  1.3 appels au LLM
données téléchargées       documents à jour              2.x préparation des données
```

## 3. Les notions à connaître

### Downscaling
- **C'est quoi ?** Passer d'une grille grossière à une grille fine. Une case d'un modèle mondial mesure 100 à 250 km ; une case d'ERA5 mesure 25 km.
- **Pourquoi ici ?** Avec une seule case pour Agadir et l'Atlas, on ne peut rien dire d'utile sur Agadir.

### Biais
- **C'est quoi ?** L'erreur habituelle d'un modèle. S'il donne 28 °C en moyenne quand ERA5 donne 25 °C, son biais est de +3 °C.
- **Mesuré chez nous :** IPSL est trop froid de 3,0 °C en moyenne, MIROC6 trop chaud de 7,4 °C.

### Quantile
- **C'est quoi ?** La valeur sous laquelle se trouve une part donnée des jours. Quantile 90 % = 38 °C veut dire : 90 jours sur 100 sont sous 38 °C.
- **Pourquoi ici ?** On ne compare jamais le 3 juillet 1995 du modèle au vrai 3 juillet 1995 : un modèle climatique ne suit pas le vrai calendrier. On compare les **quantiles**.

### Environnement virtuel (`.venv`)
- **C'est quoi ?** Un dossier avec un Python et des bibliothèques réservés à ce projet.
- **Pourquoi ici ?** Nos bibliothèques demandent Python 3.12, `scikit-downscale` demande Python 3.9. Avec deux environnements séparés, elles ne se gênent pas.

### Test automatique
- **C'est quoi ?** Une petite fonction qui vérifie qu'un calcul donne une valeur connue. Exemple : 300 K doit donner 26,85 °C.
- **Pourquoi ici ?** Quand on modifie un fichier, les tests disent tout de suite si autre chose est cassé.

### Git : dépôt, commit, push
- **Dépôt :** le dossier du projet, avec son historique.
- **Commit :** une photo du projet, avec un message. On peut toujours y revenir.
- **Push :** envoyer ces photos sur GitHub.
- **`.gitignore` :** la liste de ce que Git doit ignorer : les données (trop grosses) et `.env` (les clés).

### Code de sortie d'un programme
- **C'est quoi ?** Un nombre rendu à la fin : `0` = tout va bien, autre chose = problème.
- **Pourquoi ici ?** C'est ainsi que `verifier_etape.py` sait si une commande a réussi.

## 4. Le dépôt, dossier par dossier

| Endroit | Ce qu'il contient | Quand on l'ouvre |
|---|---|---|
| `config.yaml` | Tous les réglages : zones, périodes, modèles, seuils | Pour changer un choix, sans toucher au code |
| `.env` | Les clés secrètes. **Jamais sur GitHub** | Une fois, à l'installation |
| `src/` | Le vrai code du projet | Tout le temps |
| `scripts/` | Des petits programmes à lancer à la main | Pour télécharger, contrôler, essayer |
| `tests/` | Les vérifications automatiques | À chaque étape |
| `donnees/` | ERA5 et CMIP6. Ignoré par Git | Jamais à la main |
| `executions/` | Les résultats des calculs. Ignoré par Git | Pour lire une sortie |
| `docs/` | Architecture, aide-mémoire, fiches | Pour comprendre |

## 5. Le code de base, fichier par fichier

### Le chemin d'une donnée

```text
fichier .nc → unites.py → grilles.py → chargement.py → methodes.py → metriques.py
 (K, 0-360°)   (°C)       (-180..180)   (tout propre)   (corrigé)     (est-ce mieux ?)
```

### `src/config.py`
- **Rôle :** lire `config.yaml` et construire les chemins des fichiers.
- **Idée importante :** `MODE_DONNEES=synthetiques` fait lire un autre dossier, avec de fausses données. On peut tester sans les gros téléchargements.
- `@lru_cache` : le fichier est lu une seule fois, puis gardé en mémoire.

### `src/donnees/unites.py`
- **Rôle :** tout convertir en °C et en mm/jour.
- `da - 273.15` : de kelvin à °C.
- `da * 86400.0` : un modèle donne la pluie en kg par m² **par seconde**. 1 kg d'eau sur 1 m² fait 1 mm, et un jour a 86 400 secondes.
- `da * 1000.0` : ERA5 donne la pluie en **mètres**.
- Unité inconnue : une erreur. On ne devine jamais.

### `src/donnees/grilles.py`
- `normaliser_grille` : certains fichiers comptent les longitudes de 0 à 360. Agadir y est à 350,4 ; nous voulons −9,6. La formule `((lon + 180) % 360) - 180` fait la conversion.
- `vers_noleap` : enlève les 29 février, car plusieurs modèles n'en ont pas.
- `interpoler` : estime la valeur entre les points grossiers. Elle refuse de sortir de la zone couverte.
- `moyenne_zone` : moyenne **pondérée**. Vers le nord les cases sont plus petites, donc elles comptent moins : c'est le cosinus de la latitude.

### `src/donnees/chargement.py`
- `charger_gcm` et `charger_era5` appliquent tout ce qui précède. Le reste du projet reçoit toujours des données propres, de même forme : `(time, lat, lon)`.
- Une année d'ERA5 absente lève une erreur, avec la liste des années : jamais de trou silencieux.

### `src/science/methodes.py`
Une seule porte d'entrée : `corriger(methode, ref, passe, futur, variable)`.

| Méthode | Idée | Exemple avec de petits nombres |
|---|---|---|
| `interpolation` | Aucune correction, sert de comparaison | 41 °C reste 41 °C |
| `EQM` | Le quantile 90 % du modèle (35) devient celui d'ERA5 (38) | 35 → 38 |
| `QDM` | Comme EQM, mais on garde l'évolution prévue par le modèle à ce quantile | futur 39 = 35 + 4, donc 38 + 4 = 42 |
| `BCSD` | Corrige à grande échelle, puis ajoute le détail fin | ajouté à l'étape 3.3 |

- Température : correction par **addition**. Pluie : par **multiplication**, pour ne jamais obtenir de pluie négative.
- `ajouter_bruit_pluie` : au Maroc, beaucoup de jours ont 0 mm. Diviser par 0 est impossible, donc on remplace les zéros par une valeur minuscule, puis on les remet.

### `src/science/qdm_manuel.py`
- **Rôle :** la même méthode, écrite à la main en quelques lignes. C'est un **témoin** : un test vérifie que la bibliothèque donne le même résultat. C'est aussi le meilleur fichier pour expliquer QDM.

### `src/science/metriques.py`
- `biais_saisonnier` : la valeur absolue est prise **par saison et par point**. Sinon +3 en été et −3 en hiver donnent 0, et le modèle semble parfait.
- `competence` : `1 - erreur de la méthode / erreur de l'interpolation`. 1 = parfait, 0 = inutile, négatif = pire.
- `ecart_signal` : la correction a-t-elle déformé le changement climatique ? 0 = non.

### `src/llm/fournisseur.py`
- **Rôle :** le seul fichier qui parle à Gemini.
- Erreur passagère (429 = trop de demandes, 500 = serveur en panne) : on attend 5, 15, puis 45 secondes. Modèle qui n'existe plus (404) : on passe au suivant. Clé fausse : on arrête tout de suite.
- `src/llm/prompts/` : un fichier par consigne envoyée au modèle de langage.

## 6. Les fichiers de cette étape

### `scripts/etapes.yaml`
La **liste** des contrôles. Pour une nouvelle étape, on ajoute quelques lignes ici, sans toucher au programme :

```yaml
    - nom: Tests automatiques
      commande: [python, -m, pytest]
      attendu: "[0-9]+ passed"
```
`attendu` : ce texte doit apparaître dans la sortie. `[0-9]+` veut dire « un nombre ».

### `scripts/verifier_etape.py`
1. Il lit la liste de l'étape demandée.
2. Il note la date, la version de Python, le dernier commit, les fichiers modifiés.
3. Il demande à Git quels fichiers il suit. S'il trouve `.env` ou une donnée `.nc`, c'est un échec.
4. Il lance chaque contrôle et le chronomètre. Un échec n'arrête pas les suivants.
5. Il écrit `executions/sorties/sortie_1.1.txt`.

```python
if commande[0] == "python":
    commande[0] = sys.executable
```
`sys.executable` est le Python de `.venv`. Sans cette ligne, Windows pourrait lancer un autre Python, sans nos bibliothèques.

```python
texte = texte.replace(s, "[MASQUÉ]")
```
Chaque valeur de `.env` est remplacée avant l'affichage et avant l'écriture. Le fichier peut donc être partagé.

### `scripts/sonder.py`
| Sonde | Ce qu'elle fait | Si la réponse est non |
|---|---|---|
| Mémoire et disque | Lit la mémoire libre et la place sur le disque | Fermer le navigateur pendant les calculs |
| Vitesse | Corrige 100 points d'IPSL avec QDM sur les vraies données | Réduire la grille |
| BCSD | Installe Python 3.9 à part avec `uv`, puis corrige un biais fabriqué de 3 °C | Écrire BCSD avec notre moteur, étape 3.3 |

Le biais « après » de la deuxième sonde est presque nul. **Ce n'est pas un résultat à montrer :** il est mesuré sur les années qui ont servi à apprendre. La vraie validation, sur d'autres années, arrive à l'étape 3.2.

## 7. Les bibliothèques

| Nom | C'est quoi | Pourquoi celle-ci |
|---|---|---|
| `xarray` | Des tableaux avec des noms : `time`, `lat`, `lon` | Le standard pour les données climatiques |
| `xsdba` | EQM et QDM déjà écrits et testés | Moins d'erreurs que tout écrire soi-même |
| `pytest` | Lance les tests | Simple et très répandu |
| `subprocess` | Lance un autre programme depuis Python | Fourni avec Python |
| `psutil` | Lit la mémoire de l'ordinateur | Marche sous Windows, Mac et Linux |
| `uv` | Installe un autre Python, à part | Ne touche pas au Python 3.12 |

## 8. Les tests de l'étape (`tests/test_outils.py`)

| Test | Ce qu'il empêche |
|---|---|
| Les clés sont masquées | Une clé visible dans un fichier partagé |
| Les fichiers interdits sont repérés | `.env` ou des données envoyés sur GitHub |
| Une sortie longue est raccourcie | Un compte rendu illisible |
| Compte rendu avec accents et échecs | Un échec qui passe inaperçu |
| Étape inconnue | Un message d'erreur incompréhensible |
| Les étapes existent dans le plan | Un numéro faux dans `etapes.yaml` |
| Les documents cités existent | Un `README` qui renvoie vers un fichier supprimé |

## 9. Les commandes

| Commande | Ce qu'elle fait |
|---|---|
| `.venv\Scripts\Activate.ps1` | Active l'environnement du projet. `(.venv)` apparaît à gauche |
| `Expand-Archive -Path A -DestinationPath . -Force` | Décompresse A ici (`.`) et remplace les anciens fichiers (`-Force`) |
| `git rm -r dossier` | Supprime un dossier du disque **et** de Git. `-r` : avec tout son contenu |
| `python scripts/verifier_etape.py 1.1` | Lance tous les contrôles de l'étape 1.1 |
| `git status` | Montre ce qui a changé |
| `git add .` | Prépare tous les changements. Le point veut dire « ici » |
| `git commit -m "message"` | Prend la photo. `-m` : le message |
| `git push` | Envoie sur GitHub |

## 10. Les choix

- **Une liste dans un fichier YAML**, au lieu d'un programme par étape : on ajoute une étape sans risquer de casser l'outil.
- **`uv` pour Python 3.9**, au lieu d'une installation à la main : une seule commande, aucun changement dans Windows.

## 11. Ce qui n'est pas parfait

- Le masquage reconnaît les valeurs de `.env` et les formes de clés courantes, pas toutes les clés du monde.
- La sonde de vitesse mesure 100 points ; la grille complète en a 3 965.

## 12. Le jury peut demander

**Pourquoi ne pas comparer le modèle et ERA5 jour par jour ?**
Un modèle climatique invente sa propre météo. Il est juste en moyenne et dans la répartition des valeurs, pas à une date précise. On compare donc des quantiles.

**Quelle différence entre EQM et QDM ?**
EQM applique au futur la correction apprise dans le passé, et peut modifier le changement prévu. QDM garde ce changement, quantile par quantile.

**Pourquoi des tests automatiques ?**
Un calcul climatique faux ne plante pas : il donne un nombre faux. Les tests comparent à des valeurs connues, comme 300 K = 26,85 °C.

**Pourquoi deux versions de Python ?**
`scikit-downscale` n'est plus mis à jour et ne marche pas avec Python 3.12. On l'isole, et les deux programmes échangent des fichiers.

## 13. Vérifie que tu as compris

1. Pourquoi multiplie-t-on la pluie des modèles par 86 400 ?
2. Un modèle a +3 °C en été et −3 °C en hiver. Quel est son biais saisonnier avec notre mesure ?
3. Le quantile 90 % vaut 35 °C (modèle, passé), 38 °C (ERA5) et 39 °C (modèle, futur). Que donne QDM ?
4. Pourquoi `.env` est-il dans `.gitignore` ?
5. Que veut dire une compétence de 0 ?

---
**Réponses :** 1. Pour passer de « par seconde » à « par jour ». 2. 3 °C, car on prend la valeur absolue par saison. 3. 38 + (39 − 35) = 42 °C. 4. Il contient les clés secrètes. 5. La méthode ne fait pas mieux qu'une simple interpolation.
