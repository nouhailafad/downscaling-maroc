# DÉPANNAGE

## Installation
| Symptôme | Cause probable | Solution |
|---|---|---|
| `python` ouvre le Microsoft Store | Alias Windows | Utilise `py -3.12`, ou active `.venv` |
| `ModuleNotFoundError: src` | Commande lancée d'un autre dossier | Va à la racine du projet |
| `ModuleNotFoundError: xarray` | `.venv` non activé | Active-le : `(.venv)` doit apparaître |
| Activation refusée dans PowerShell | Sécurité Windows | Voir `SETUP.md`, partie 3 |

## Données
| Symptôme | Cause probable | Solution |
|---|---|---|
| Températures vers 300 | Kelvins | Passer par `vers_unite_projet` |
| Pluie proche de 0 partout | Unité `kg m-2 s-1` | Idem : × 86 400 |
| Zone vide | Longitudes de 0 à 360 | `normaliser_grille` |
| Carte à l'envers | Latitudes décroissantes | `normaliser_grille` |
| « extrais-le avec une marge plus grande » | Pas assez de voisins autour du Maroc | Refaire l'extraction avec la boîte du notebook |
| Erreur en comparant des dates | Calendriers mélangés | `vers_noleap` sur tous les fichiers |
| Fichier verrouillé (Windows) | Fichier resté ouvert, ou OneDrive | `with`, et projet hors de OneDrive |
| Erreur 429 d'Earth Engine | Trop de requêtes | Attendre, relancer la même commande |

## Science
| Symptôme | Cause probable | Solution |
|---|---|---|
| Pluie corrigée avec des vides | Quantiles nuls | Le bruit de `ajouter_bruit_pluie` |
| BCSD pluie sans aucun changement | Futur prédit seul | Passé et futur ensemble |
| Moins de réchauffement après EQM | EQM comprime la distribution | Normal : la barrière du signal l'écarte |
| Scores presque parfaits | Fuite de données | Réapprendre sans les années de test |
| +12 °C en 2100 | Mauvaise période, ou passé non corrigé | Même modèle, passé et futur corrigés |
| Mémoire pleine | Plusieurs modèles chargés | Un seul à la fois, `float32` |

## Agents
| Symptôme | Cause probable | Solution |
|---|---|---|
| Boucle sans fin | Compteur hors de l'état | L'augmenter dans l'état ; limite de récursion à 25 |
| Même réponse malgré un nouveau prompt | Cache | La clé du cache doit contenir le prompt |
| Erreur 429 du LLM | Limite par minute ou par jour | `python scripts/cle.py etat` donne l'heure de retour ; avant, les réponses gardées marchent |
| Action faite deux fois après approbation | Nœud rejoué à la reprise | Écrire dans le nœud suivant |
| Streamlit relance tout | Normal : il rejoue le script à chaque clic | Déjà géré : les agents sont dans un fil séparé, l'identifiant est dans l'adresse |
| `Port 8501 is not available` | Une autre application tourne déjà | La fermer avec `Ctrl+C`, ou ajouter `--server.port 8502` |
| Pas d'Internet pendant une démonstration | Réseau absent | Choisir « Hors ligne, réponses déjà gardées » ; les exemples déjà joués marchent entièrement |
| Une carte du rapport a des axes trop petits ou décalés | Étude faite avant la correction du 27 décembre : Streamlit fermait la figure pendant le dessin | Relancer la question |
| « Fournisseur occupé, attente de 45 s » | Gemini est surchargé | Laisser faire : après 65 s, les règles du programme finissent l'étude |
| « La clé 2 sur 3 est refusée par Google » | Clé supprimée, fausse, ou sans autorisation | Rien à faire pour l'étude : une autre clé a répondu. Corriger ou effacer sa ligne dans `.env`, puis `python scripts/cle.py etat` |
| « méthode QDM refusée » dans un rapport | Les calculs gardés ont changé, ou sont abîmés | Supprimer les fichiers `validation_*_QDM_*.json` de `donnees/corrige/`, puis relancer la question : ils sont recalculés |
| `ARRÊT` pendant `experiences.py` | Limite de Gemini atteinte, ou service en panne | Relancer la même commande plus tard : les réponses déjà reçues sont relues |
| `Pas assez de place` avec `pannes.py` | La copie demande environ 3 Go libres | Libérer de la place sur le disque |
| La page dit « Étude interrompue » | Le terminal a été fermé pendant le calcul | Cliquer sur « Reprendre l'étude » |
| La page garde l'ancienne apparence, ou la Terre n'apparaît pas | L'ancienne application tourne encore, ou le navigateur a gardé l'ancienne page | `Ctrl+C`, relancer la commande, puis `Ctrl+F5` dans le navigateur |
| « Démonstration : ce calcul demande les données complètes » | Le calcul demandé n'est pas dans `donnees_demo/` | Télécharger les données, voir `DATASETS.md` |
| L'application annonce « Démonstration » alors que les données sont là | Elle a été lancée par `scripts/demo.py` | La lancer avec `python -m streamlit run app.py` |
| Un changement du code ne se voit pas | La surveillance des fichiers est coupée | Arrêter avec `Ctrl+C`, relancer la commande |
| Serveur MCP muet | Un `print` | Journal sur la sortie d'erreur |

## Vérification d'une étape
| Symptôme | Cause probable | Solution |
|---|---|---|
| `ATTENDU MAIS ABSENT` | La commande a tourné sans donner le résultat prévu | Lire la sortie juste au-dessus |
| `ARRÊTÉ : plus de ... secondes` | Ordinateur chargé ou réseau bloqué | Fermer les autres programmes, relancer |
| Accents mal affichés | Ancienne console Windows | Le fichier `sortie_X.Y.txt` est correct : l'ouvrir dans VS Code |
| `Git suit des fichiers interdits` | Une clé ou une donnée a été ajoutée | `git rm --cached fichier`, puis vérifier `.gitignore` |
| Une livraison casse le projet | | `git restore .`, voir `docs/GIT.md` |
