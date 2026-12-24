# AUDIT du premier notebook

Le notebook `projet_v1111` montre un vrai travail : les données s'ouvrent, QM et QDM sont écrits à la main, et quatre agents appellent des outils. Ce n'est pas du temps perdu. Mais un seul notebook ne se teste pas, ne reprend pas après une panne, et plusieurs choix fausseraient les résultats. Voici ce qui a été gardé, corrigé ou abandonné.

*Cet audit vient de la lecture du code. Le notebook ne contient aucune sortie enregistrée : ses résultats n'ont pas pu être vérifiés.*

## 1. Gardé et réutilisé

| Dans le notebook | Dans le kit | Ce qui a changé |
|---|---|---|
| Cellules 4, 5, 6 et « collecte robuste » : catalogue, ouverture, découpage | `notebooks/extraction_colab.ipynb` | `tasmax` et `pr`, marge plus grande, version la plus récente, contrôle du nombre de jours, reprise, manifeste |
| Cellules 2 et 9 : ERA5 par Copernicus | `scripts/telecharger_era5_cds.py` | Maximum du jour au lieu de la moyenne, pluie ajoutée, plan de secours seulement |
| `charger_obs`, `charger_modele`, `vers_grille_era5` | `src/donnees/chargement.py`, `grilles.py` | Un seul calendrier partout, unités contrôlées, erreur si une année manque |
| `corriger_qm`, `corriger_qdm` | `src/science/qdm_manuel.py` | Presque inchangés : ils servent de **témoins** pour vérifier `xsdba` |
| `metriques` | `src/science/metriques.py` | Biais par saison et par point, surface des cases, compétence |
| Graphique des projections | `src/rapport/figures.py` | Périodes séparées, étendue entre modèles |
| `_appel_llm` : attente et modèle de secours | `src/llm/fournisseur.py` | Testé, erreurs séparées : passagère, modèle disparu, clé fausse |
| `REGLES` et la liste des limites | `src/llm/prompts/`, `PROJECT_SPEC.md` partie 7 | Rangées dans des fichiers |
| Réponse aux demandes hors sujet | Prompt du Superviseur | Limites mises à jour |
| Tests de l'orchestrateur | `evaluation/demandes_test.yaml` | En français, attentes mises à jour |
| Couleurs de l'interface Gradio | `.streamlit/config.toml` | Seulement la teinte principale |

## 2. Corrigé, parce que le résultat aurait été faux ou fragile

| Problème | Pourquoi c'est grave | Solution |
|---|---|---|
| Les **chiffres du rapport sont écrits par le LLM** | Une consigne « n'invente pas » ne garantit rien, et aucun code ne vérifiait | Étiquettes `{{F012}}` et contrôle par code |
| Le modèle est comparé à ERA5 **jour par jour** (`intersect1d`) | Le 3 mai 2010 simulé n'est pas le vrai 3 mai 2010 | Comparer des statistiques seulement |
| `biais` = moyenne avec signe | +3 °C en été et −3 °C en hiver donnent 0 : l'erreur disparaît | Valeur absolue par saison et par point |
| Moyenne simple sur le rectangle | Compte l'océan et une partie des pays voisins, et donne le même poids à toutes les cases | Masque et poids par surface |
| Changement = futur corrigé − ERA5 | L'erreur restante est comptée comme un réchauffement | Futur corrigé − passé corrigé du même modèle |
| `ACCESS-CM2` SSP5-8.5 pris avec le membre `r2i1p1f1` | On mélange deux simulations différentes | Même membre partout, sinon autre modèle |
| Années ERA5 absentes acceptées en silence | On apprend sur trop peu d'années sans le savoir | Erreur claire |
| `np.object = object` | Modifie `numpy` pour tout le programme afin de faire marcher une vieille bibliothèque | Environnement séparé (étape 6.2) |

## 3. Changé, parce que le projet demande autre chose

| Notebook | Projet |
|---|---|
| `tas`, température moyenne | `tasmax` et `pr` : canicules et sécheresse |
| Passé 1995–2014 | 1981–2014, plus long, donc plus fiable |
| Un futur, 2041–2070 | Deux futurs, pour voir l'incertitude évoluer |
| QM et QDM | Aussi BCSD, et l'interpolation comme base |
| L'ordre des agents est fixe, et le prompt dicte chaque appel d'outil | Un superviseur, des retours en arrière, de vraies décisions |
| État dans des variables globales (`ETAT`, `_CACHE`) | État LangGraph sauvegardé : reprise possible |
| Le LLM appelle un outil 12 fois pour faire une boucle | Une boucle est du code : 0 appel |
| Pas d'approbation humaine | Pause avant le PDF final |
| Gradio avec lien public | Streamlit en local |

## 4. Abandonné

Les textes en arabe dans le code, les cellules en double, les fonctions définies deux fois, la cellule qui efface les anciens rapports, et les téléchargements dans des fils cachés, où une erreur passe inaperçue.

## 5. À dire en soutenance

« J'ai commencé par un prototype dans un notebook. Il m'a montré trois limites : des chiffres écrits par le LLM sans contrôle, une comparaison jour à jour qui n'a pas de sens, et aucune reprise après une panne. J'ai donc reconstruit le projet en modules testés, et j'ai gardé ma version manuelle de QDM pour vérifier la bibliothèque. »
