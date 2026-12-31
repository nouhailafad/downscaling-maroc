# PROGRESS : où en est le projet

## Où on en est

- **Étape en cours :** 9.2, animations et transitions, à vérifier sous Windows
- **Dernière étape validée :** 9.1, quatre périodes de 2021 à 2100
- **Problèmes ouverts :** aucun. La pluie impossible est réglée à l'étape 3.1 ; la pluie passe les barrières de l'étape 3.2

## Données

| Donnée | État |
|---|---|
| ERA5 `tasmax` et `pr`, 34 années | complet, contrôlé le 24 décembre |
| CMIP6, passé des 8 modèles | complet, contrôlé le 24 décembre |
| CMIP6, 4 futurs d'IPSL-CM6A-LR | complet, contrôlé le 24 décembre |
| CMIP6, futurs des 7 autres modèles, 56 fichiers | complet, contrôlé le 24 décembre |
| CMIP6, 2021-2040, 2061-2080 et 2015-2020, 96 fichiers | complet, contrôlé le 30 décembre |

## Étapes

États : `à faire`, `livrée`, `validée`, `abandonnée`. Une étape devient `validée` après sa vérification sous Windows.

| Étape | Titre | État | Date | Tests | Remarque |
|---|---|---|---|---|---|
| 0 | Base du projet | validée | 2026-12-24 | 35 réussis | |
| 1.1 | Nettoyage et outils | validée | 2026-12-24 | 50 réussis | vérifiée sous Windows |
| 1.2 | Journal et contrats | validée | 2026-12-24 | 81 réussis | vérifiée sous Windows |
| 1.3 | Client LLM | validée | 2026-12-24 | 106 réussis | vérifiée sous Windows avec le vrai Gemini |
| 2.1 | Contrôler et préparer | validée | 2026-12-25 | 132 réussis | vérifiée sous Windows |
| 2.2 | Terre, zones, cartes | validée | 2026-12-25 | 149 réussis | vérifiée sous Windows, images comprises |
| 2.3 | Note des 8 modèles | validée | 2026-12-25 | 156 réussis | vérifiée sous Windows |
| 3.1 | Moteur rapide | validée | 2026-12-25 | 184 réussis | vérifiée sous Windows : 8 à 13 s par correction, 0,6 Go |
| 3.2 | Validation et barrières | validée | 2026-12-25 | 207 réussis | vérifiée sous Windows |
| 3.3 | BCSD | validée | 2026-12-25 | 213 réussis | vérifiée sous Windows |
| 3.4 | Indicateurs | validée | 2026-12-25 | 222 réussis | vérifiée sous Windows, cartes comprises ; 1,3 Go au plus |
| 4.1 | Graphe et Superviseur | validée | 2026-12-25 | 299 réussis | vérifiée sous Windows ; Gemini : 12 demandes sur 12 |
| 4.2 | Collecteur | validée | 2026-12-25 | 342 réussis | vérifiée sous Windows ; Gemini : sélection acceptée du premier coup |
| 4.3 | Downscaler | validée | 2026-12-25 | 372 réussis | vérifiée sous Windows ; Gemini : QDM pour les deux variables |
| 4.4 | Boucles et reprise | validée | 2026-12-25 | 398 réussis | vérifiée sous Windows : sept situations sur sept |
| 5.1 | Faits et contrôle | validée | 2026-12-25 | 492 réussis | vérifiée sous Windows : 32 faits identiques |
| 5.2 | Rédacteur et Vérificateur | validée | 2026-12-25 | 518 réussis | vérifiée sous Windows ; Gemini : deux rapports complets, sabotage vu 6 fois sur 6 |
| 5.3 | PDF et approbation, **socle** | validée | 2026-12-25 | 549 réussis | vérifiée sous Windows : 3 PDF conformes sur 3, corrections de texte comprises |
| 6.1 | Choix, gel, calcul complet | validée | 2026-12-26 | 576 réussis | vérifiée sous Windows : 4 032 valeurs identiques |
| 6.2 | Incertitude et Évaluateur | validée | 2026-12-26 | 624 réussis | vérifiée sous Windows, deuxième version |
| 6.3 | Rapport complet, **cible** | validée | 2026-12-26 | 670 réussis | vérifiée sous Windows : 3 PDF conformes sur 3 |
| 7.1 | Question et suivi | validée | 2026-12-27 | 715 réussis | vérifiée sous Windows, 2 captures relues |
| 7.2 | Résultats, approbation, hors ligne | validée | 2026-12-27 | 745 réussis | vérifiée sous Windows avec le vrai Gemini : canicules à Agadir, pluie à Marrakech |
| 7.3 | Six pannes | validée | 2026-12-27 | 761 réussis | vérifiée sous Windows : 6 pannes sur 6, vraies données intactes |
| 8.1 | Expériences | validée | 2026-12-27 | 830 réussis | vérifiée sous Windows, deux passages |
| 8.2 | Dépôt propre | validée | 2026-12-27 | 843 réussis | vérifiée sous Windows : 29 commits relus sans aucune clé, une copie neuve marche |
| 8.3 | Rapport écrit | à faire |  |  | |
| 8.4 | Diapositives et jury | à faire |  |  | |
| 8.5 | MCP, bonus | à faire |  |  | |
| 9.1 | Quatre périodes, de 2021 à 2100 | validée | 2026-12-30 | 890 réussis | vérifiée sous Windows : 8 064 valeurs identiques ; Gemini : 15 demandes sur 15, 2 rapports conformes sur 2 ; expériences refaites |
| 9.2 | Animations et transitions | livrée | 2026-12-30 | 939 réussis | essayée sous Linux dans Chrome ; à vérifier sous Windows |

## Journal

Le plus récent en haut.

### Étape 9.2, animations et transitions
- Même page, mêmes couleurs, même disposition : les images avant et après sont comparées. Seule différence, 5 pixels dans l'espacement du grand nombre.
- La Terre reste dans la page : elle recule quand une étude s'ouvre et revient avec l'accueil.
- Pendant une étude, seule la nouvelle étape entre. La lumière sous l'étape en cours continue sans saut, même si la page est redessinée chaque seconde.
- Quand on change un choix dans les résultats, les chiffres roulent depuis l'ancien nombre, les barres glissent et la carte se fond dans la suivante.
- Tout s'arrête si l'ordinateur demande moins d'animations.

### Plusieurs clés Gemini, après l'étape 9.1
- `GEMINI_API_KEY`, `GEMINI_API_KEY_2`, `GEMINI_API_KEY_3`... : la suivante prend la suite dans la même demande quand une clé est pleine, épuisée ou refusée.
- Chaque clé a ses propres compteurs et son heure de retour dans `executions/limites_gemini.json`, sans la clé elle-même.
- `python scripts/cle.py ajouter` ajoute une clé au lieu de remplacer la première. `etat` montre chaque clé.
- Corrigé au passage : un fichier de limites incomplet pouvait arrêter une étude.
- Essayé avec un faux Google sur l'ordinateur, sous Linux. À vérifier sous Windows avec les vraies clés.

### Étape 9.1, quatre périodes de 2021 à 2100
- 96 fichiers de plus, extraits dans Colab : 2021-2040, 2061-2080 et 2015-2020. Empreintes, nombre de jours, grilles et raccords entre périodes contrôlés.
- 8 064 changements au lieu de 4 032. Les 4 032 anciens sont exactement les mêmes.
- « 2030 », « 2070 », « entre 2030 et 2080 » et « dans les prochaines années » sont compris. Une question sans horizon étudie les quatre périodes.
- Rapport : le texte compare la période la plus proche et la plus lointaine, les tableaux donnent les quatre. Application : le tableau des régions montre l'évolution dans le temps.
- Trouvé en relisant : en 2061-2080, le modèle (44 %) et le scénario (43 %) pèsent autant, et le texte disait « surtout du modèle ». Corrigé.
- Trouvé en relisant : les nombres sous la barre de couleurs se touchaient quand une figure n'a qu'une carte. Corrigé.
- Expériences refaites : agents 564 nombres conformes sur 567, un seul prompt avec les résultats 1344 sur 1344. Mais ce prompt affirme une hausse ou une baisse pour 25 signes incertains sur 86, les agents pour 0 sur 33.
- Trouvé en relisant : la consigne du prompt unique citait encore deux périodes. Corrigé avant la mesure finale, avec un test.

### Étape 8.2, un dépôt propre
- `python scripts/demo.py` : l'application avec les vrais résultats, sans clé, sans données et sans Internet. Moins de 1 Mo.
- Trouvé dans une copie neuve : trois tests utilisaient en silence nos données complètes. Ils utilisent maintenant celles de la démonstration.
- `python scripts/verifier_depot.py` : cherche une clé ou un fichier interdit dans tout l'historique, puis essaie une copie neuve.
- README réécrit : démonstration en cinq commandes, schéma, mesures, limites, licences. Plan de travail retiré.

### Étape 8.1, les expériences
- `evaluation/exactitude.py` : relit chaque nombre d'un texte fini et le compare à un calcul fait à part. Même contrôle pour tous les systèmes.
- L'instrument est essayé d'abord : 12 textes justes sont entièrement conformes, 283 petites erreurs sur 284 sont repérées.
- `scripts/experiences.py` : cinq expériences, trois demandes, trois séries. Une limite atteinte arrête tout sans rien perdre.
- Sous Windows : 3 séries, 163 requêtes, 14 minutes. Agents : 555 nombres justes sur 555. E4 : 1670 sur 1670 dans les textes, 2928 sur 2928 dans les tableaux.
- Résultat honnête : les agents choisissent comme la règle fixe, et un seul prompt qui reçoit les bons résultats les recopie bien aussi.
- Défaut trouvé : « Casablanca-Trader » dans un rapport des agents. Le gardien refuse maintenant un nom de zone abîmé.
- Contrôle des nombres corrigé après relecture des textes : il était injuste avec les prompts uniques.
- Sans Gemini : la boucle de méthode n'a jamais servi avec nos données ; la règle de diversité ne change pas le groupe choisi.
- Un groupe sans modèle très sensible donnerait un intervalle de 0,7 °C au lieu de 2,4 °C.

### Nouveau design de la page, avant l'étape 8.1
- Toute la page est refaite : fond noir, la Terre à l'accueil, une seule couleur, la même barre en haut de chaque page.
- Le rapport se lit sur une feuille blanche, avec la police du PDF : on approuve ce qu'on va publier. Le PDF n'a pas changé.
- Résultats : la valeur choisie en très grand, et les deux scénarios sur le même axe avec leur intervalle.
- Carte de la page : fond noir, noms des villes plus grands. Un test vérifie que les cartes du PDF restent identiques.
- Image et polices dans `static/` : la page marche sans Internet. 798 tests réussis sous Linux et sous Windows, 7 contrôles sur 7.
- Vu sous Windows puis corrigé : « pluie et sécheresse » s'ouvrait sur un indicateur sans carte. La page commence par un indicateur qui a une carte ; sans carte, elle passe à deux colonnes. 799 tests.

### Limites de Gemini, avant l'étape 8.1
- Les demandes sont comptées dans un fichier commun à tous les programmes, par minute et par jour.
- Limite du jour atteinte : l'heure de retour est gardée, plus aucune demande avant, et la page prévient.
- `python scripts/cle.py etat` demande à Google si la limite est atteinte : la clé peut servir ailleurs. Google ne donne pas le nombre restant.
- L'heure de Google corrige l'horloge de l'ordinateur, vue avec une heure d'écart.
- `python scripts/cle.py ajouter` : la clé est collée sans être affichée, essayée, puis gardée dans `.env`.

### Étape 7.3, les six pannes
- Six pannes réelles sur une copie des données, comparées à une étude témoin. Trois réparées, trois signalées dans le PDF, sous Linux.
- Trois défauts trouvés et corrigés : 6 min 30 s d'attente quand le service est occupé (65 s maintenant), changement de méthode silencieux, remplacement d'un modèle sans la raison.
- L'empreinte de `donnees/` est la même avant et après.

### Après l'étape 7.2, relecture du rapport sur la pluie à Marrakech
- Les 16 nombres sont justes. Une phrase donnait « la plupart des modèles » au mauvais scénario : le code vérifie maintenant sur quel nombre porte cette réserve.
- « montre que les simulations montrent » est réécrit par le code.

### Étape 7.2, corrections après la première vérification sous Windows
- Une carte du rapport était abîmée : Streamlit fermait la figure pendant que l'agent la dessinait. Les figures ne passent plus par `pyplot`.
- L'essai sans réseau s'arrêtait sous Windows : il bloquait aussi les connexions de l'ordinateur vers lui-même. Il ne bloque plus que l'extérieur.

### Étape 7.2, résultats, réponse et hors ligne
- Onglet « Résultats » : indicateur, région, période, scénario ; valeur, carte, tableau, parts d'incertitude. Tout est lu, rien n'est calculé.
- Onglet « Rapport » : aperçu au contenu identique au PDF, puis approuver, corriger une fois ou refuser. Un nom est demandé pour approuver.
- Page « Études précédentes » : rouvrir, répondre, reprendre.
- Mode hors ligne : réponses déjà gardées seulement, aucun appel réseau. La page le dit quand la question est nouvelle.
- Les avertissements disent la vraie raison (« limite de requêtes du jour atteinte ») au lieu d'un nom d'erreur Python.

### Étape 7.1, l'application : question et suivi
- Une page pour poser une question, une page pour suivre les agents en direct : étapes, retours en arrière, décisions, alertes, nombre de requêtes.
- Les agents travaillent dans un fil séparé. Recharger la page ou cliquer deux fois ne relance rien.
- Une seule étude à la fois. Une étude coupée se reprend avec un bouton.
- Erreurs en français ; le détail technique va dans la trace.
- Même apparence que le rapport : noir, blanc, bordeaux, police STIX.

### Étape 6.3, corrections après relecture des trois rapports
- Texte seulement, aucun nombre changé : phrase inutile, noms techniques, répétitions, ordre des indicateurs, énumération des six zones.
- Le contrôle final des PDF cherche aussi ces défauts.
- Deuxième passage sous Windows : un désaccord annoncé à tort dans un rapport. Le code contrôle maintenant l'accord dans les deux sens.

### Étape 6.3, rapport complet et nouvelle forme
- PDF refait : note scientifique en noir, blanc et bordeaux, avec tableaux, figures et références numérotées.
- Cartes avec hachures où les modèles ne s'accordent pas ; figure des intervalles par zone et scénario.
- Toutes les zones sont comparées à la même période ; le résumé n'oublie plus une zone.
- Formules toutes faites retirées par le code. « Augmente » refusé quand le signe est incertain.
- Les cartes gardent leur résultat dans un petit fichier : mise en page plus rapide.

### Étape 6.2, incertitude et agent Évaluateur
- Parts de variance : modèle, scénario, méthode, combinaisons. Température en fin de siècle : surtout le scénario. Pluie : surtout le modèle.
- L'intervalle compte 5 modèles × 3 méthodes. L'alerte « intervalles des modèles seulement » a disparu.
- L'Évaluateur choisit les messages solides et fragiles ; le code vérifie chaque mot important.
- Rapport : tableau des sources, section « Ce qui est sûr » plus claire, définition d'une vague de chaleur.
- Premier essai sous Windows : une question sur deux refusée, car l'agent recopiait la question. Consigne corrigée, et les parties justes sont maintenant gardées.
- Petits fichiers de changements : une question ne relit plus les gros fichiers.

### Étape 6.1, choix final, gel et calcul complet
- Les règles sont gelées, sans ajustement ; une empreinte signale tout changement.
- La sélection de l'agent Collecteur est enregistrée, et toutes les questions l'utilisent.
- `calcul_complet.py` : 7 modèles, 2 variables, 3 méthodes. Il se reprend après un arrêt sans rien refaire.
- 4 032 changements comparés avec le même calcul fait sur un autre ordinateur.
- Test de fuite sur les quatre découpages, pour EQM, QDM et BCSD.

### Étape 5.3, PDF, approbation, registre
- Une question donne un PDF : résumé, cartes, tableaux, texte, limites, alertes, annexe des faits. Le bandeau dit « brouillon » ou « validé ».
- Deux verrous avant la publication : l'accord d'un humain, et un contenu identique à celui qu'il a lu.
- Le registre garde une ligne par exécution terminée, même refusée.
- Une année sans données (2015-2040, 2061-2080, avant ou après) est refusée poliment, avec les périodes possibles.
- Texte : le résumé garde une seule période et commence par ce que l'utilisateur demande ; la zone n'est plus répétée partout ; la phrase vide de sens causée par le gardien ne peut plus se produire de cette façon.

### Étape 5.2, Rédacteur et Vérificateur
- Cinq sections, écrites par le modèle de langage sans voir aucune valeur, contrôlées par le gardien, relues par un second agent.
- Un texte à trous, écrit par le code, remplace une section qui garde une erreur de nombre. Il passe toujours le gardien : vérifié sur 60 rapports au hasard.
- Une remarque du Vérificateur qui cite une phrase inexistante est ignorée.
- `montrer_rapport.py` affiche le rapport complet, avec la note de chaque méthode, les limites et l'annexe.

### Étape 5.1, faits et contrôle
- 192 faits pour tout le Maroc : 163 solides, 9 moyens, 20 fragiles. Premiers résultats avec cinq modèles.
- SSP5-8.5, 2081-2100 : température maximale moyenne de +4,4 à +5,6 °C selon la zone ; pluie de −37 à −42 % hors du Sud, −9 mm dans le Sud.
- La plus forte pluie en un jour est le point le plus incertain : les modèles ne s'accordent pas dans quatre zones sur six.
- Le gardien refuse chiffres libres, calculs en mots, mauvais sens, mauvais contexte, faux accord et certitudes.
- Le code écrit lui-même le point faible de la méthode choisie : le modèle de langage s'y était trompé.

### Étape 4.4, situations difficiles
- Sept scénarios sur les vraies données : tous se terminent, avec les bonnes alertes, sans rien recalculer.
- Collecteur : une affirmation fausse du modèle de langage (« le seul modèle peu sensible ») est maintenant détectée et renvoyée.
- Downscaler : noms de colonnes plus clairs. Le modèle de langage prenait une compétence de 0,67 pour un biais.
- Un test de l'étape 4.3 échouait après l'enregistrement des réponses de Gemini, car l'une d'elles était refusée par le contrat. Corrigé.
- `lire_trace.py` affiche le coût par agent.

### Étape 4.3, Downscaler
- Une méthode par variable, choisie sur les scores de cinq modèles. Le code refuse une méthode sous une barrière, un score faux, ou une méthode nettement dominée.
- Cinq modèles : QDM, 0,70 pour `tasmax` et 0,53 pour `pr`. EQM déforme le réchauffement de 1,28 °C avec NorESM2-MM.
- Aucune méthode acceptée : un réglage à la fois, deux essais, puis l'interpolation avec une alerte.
- Un modèle qui empêche le calcul est identifié, et le Collecteur le remplace.
- Collecteur : ses explications disent maintenant ce que chaque modèle apporte au groupe.

### Étape 4.2, Collecteur
- Le modèle de langage propose 5 modèles et 2 remplaçants ; le code vérifie les règles et chaque nombre cité.
- Six groupes seulement respectent toutes les règles, sur 56 possibles. MIROC6 est écarté pour ses 66,1 °C.
- Un modèle cassé est remplacé sans nouvel appel. Le remplaçant garde la diversité des sensibilités quand c'est possible.
- EC-Earth3 et IPSL cassés ensemble : aucun autre candidat n'est très sensible. Le système le dit dans une alerte.

### Étape 4.1, graphe et Superviseur
- Le circuit complet tourne : demande, plan, modèle, méthode, pause humaine, approbation, reprise dans un autre programme.
- Les faits, le texte et la vérification sont encore **provisoires** : vides, avec une alerte. Ils arrivent aux étapes 5.1 et 5.2.
- La limite de 25 pas du graphe aurait arrêté une exécution difficile : le pire cas demande environ 65 pas. Elle passe à 80.
- Les règles par mots-clés, sans modèle de langage, comprennent 9 demandes sur 12 et acceptent un hors-sujet.

### Étape 3.4, indicateurs et changements
- Huit indicateurs, comparés à `xclim`. Six zones, quatre futurs, trois cartes.
- Défaut du moteur corrigé : la pluie des jours les plus forts était perdue dans le Sud. Les scores des étapes 3.1 à 3.3 ont été refaits.
- IPSL, SSP5-8.5, 2081-2100 : de +4,6 à +7,4 °C selon la zone ; de −56 à −71 % de pluie hors du Sud.

### Étape 3.3, BCSD
- `scikit-downscale` tourne dans Python 3.9, sur des moyennes mensuelles, puis on retrouve les jours.
- IPSL, `tasmax` : 0,77, accepté, derrière QDM (0,84). IPSL, `pr` : 0,55, refusé, le changement est affaibli de 19 points.
- Deux pièges de la bibliothèque mesurés : données quotidiennes, futur prédit seul.

### Étape 3.2, validation et barrières
- IPSL, `tasmax` : EQM et QDM ont le même score, 0,84. EQM est refusé car il déforme le réchauffement de 0,75 °C, pour une limite de 0,30.
- IPSL, `pr` : QDM 0,58 et EQM 0,51, tous deux acceptés.
- Les seuils sont ceux écrits avant les calculs. Ils n'ont pas été modifiés.
- Un test prouve que les années de test n'influencent pas ce qui est appris.

### Étape 3.1, moteur de correction rapide
- `src/science/moteur.py` : EQM et QDM pour tous les points à la fois, environ 3 secondes par correction (Linux, 436 points).
- Accord avec `xsdba` : moins de 0,01 °C d'écart moyen avec les facteurs au plus proche.
- Pluie impossible réglée : maximum futur d'IPSL de 144 mm au lieu de 1 625. 1,8 % des jours de pluie sont plafonnés.
- `tasmax`, SSP5-8.5, fin de siècle : QDM garde +5,74 °C ; EQM le transforme en +6,49 °C.

### Étape 2.3, noter les modèles
- EC-Earth3 (0,88) puis GFDL-ESM4 (0,84). MIROC6 est dernier pour `tasmax`. IPSL-CM6A-LR est sixième.
- 7 modèles utilisables sur 8 : 5 retenus et 2 remplaçants possibles, sans marge.
- Les modèles refusés ne fixent pas l'échelle des notes.
- EC-Earth3 est premier, mais son réchauffement passé est presque deux fois celui d'ERA5 : 0,66 contre 0,35 °C par décennie.

### Étape 2.2, terre, zones et cartes
- Cinq images dans `docs/rendu/figures/`. Les quatre repères de géographie sont justes.
- Zones corrigées : 39 % des points de « Sud saharien » étaient en Mauritanie. 436 points de terre utiles.
- Trait de côte dans le dépôt, sans aucune frontière.
- IPSL : cases d'environ 140 × 240 km. MIROC6 dépasse 48 °C en moyenne de juillet sur presque tout l'intérieur.

### Étape 2.1, contrôler et préparer
- 148 fichiers contrôlés : 142 `ok`, 1 `suspect` (MRI-ESM2-0), 5 `casse` (MIROC6, `tasmax`).
- MIROC6 atteint 66,1 °C près de Marrakech dans le passé, contre 50,1 °C au plus dans ERA5. Il est refusé pour `tasmax`.
- Données préparées : 1,5 Go. Un second lancement ne refait rien.

### Étape 1.3, client LLM
- `src/llm/client.py` : cache, budget, contrat, une seule correction.
- `src/llm/fournisseur.py` : 15 requêtes par minute au plus, limite du jour reconnue, clé refusée reconnue.
- `src/llm/enregistrement.py` : réponses enregistrées puis rejouées.
- Premier essai réel : les 3 plans de Gemini sont corrects. 10 requêtes sur 13 ont échoué à cause d'une connexion instable. Le client fait maintenant plus d'essais, et une coupure ne compte plus dans le budget.
- Données : les 80 fichiers CMIP6 sont valides. Les 8 modèles prévoient tous un climat plus chaud et plus sec.

### Étape 1.2, journal et contrats
- `src/journal.py` : une ligne JSON par événement, clés masquées, reprise propre après un arrêt.
- `src/agents/contrats.py` : huit contrats. Un test compare chaque prompt à son contrat.
- `config.yaml` : les indicateurs sont maintenant rangés par variable.

### Étape 1.1, nettoyage et outils
- Dépôt nettoyé, documents réécrits, plan ajouté.
- `verifier_etape.py` : une commande par étape, un seul fichier de sortie, clés masquées.
- `sonder.py` : mémoire, vitesse, environnement BCSD.
- Mesuré sous Windows (8 processeurs) : `scikit-downscale` fonctionne avec Python 3.9 ; QDM sur 100 points en 51 s ; 1,3 Go de mémoire libre seulement, à surveiller.

### Étape 0, base du projet
- Réglages, lecture des données, interpolation, EQM et QDM, métriques, appels au LLM, 14 prompts, téléchargements.
