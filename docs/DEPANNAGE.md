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
| Erreur 429 du LLM | Limite par minute ou par jour | Attendre ; regarder « Rate limits » dans AI Studio |
| Action faite deux fois après approbation | Nœud rejoué à la reprise | Écrire dans le nœud suivant |
| Streamlit relance tout | Normal : il rejoue le script à chaque clic | Fil séparé et identifiant en session |
| Serveur MCP muet | Un `print` | Journal sur la sortie d'erreur |

## Méthode de travail
| Symptôme | Solution |
|---|---|
| DeepAI code au lieu de planifier | Annule ses modifications, mode Plan, renvoie le prompt |
| DeepAI modifie des fichiers non prévus | `git diff --stat`, annule, rappelle les interdits de `AGENTS.md` |
| Deux corrections ratées | Message 6 de `WORKFLOW.md` |
| L'assistant oublie son format | « Réponds selon tes instructions, type A » (ou B) |
| Une demi-journée de retard | Ordre d'abandon de `PROJECT_SPEC.md`, partie 5 |
