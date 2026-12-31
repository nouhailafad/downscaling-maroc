# DECISIONS : les choix et leurs raisons

> Une ligne par choix. On n'efface pas une décision : on en ajoute une autre qui la remplace.

| N° | Décision | Raison | Ce que ça coûte |
|---|---|---|---|
| D1 | Tout le Maroc, avec 6 sous-zones | Contrastes côte, plaine, montagne, désert | Pluie difficile dans le Sud, très sec |
| D2 | `tasmax` et `pr`, par jour | Une variable facile, une difficile | Deux traitements différents |
| D3 | SSP2-4.5 et SSP5-8.5 | Un cas moyen et un cas fort | Double le futur |
| D4 | 2041–2060 et 2081–2100 | L'incertitude change avec le temps | Double encore |
| D5 | Pangeo d'abord, ESGF en secours | Lecture directe, sans compte | Transfert lourd |
| D6 | Extraction dans Google Colab | Les blocs couvrent la planète | Une étape hors de l'ordinateur |
| D7 | ERA5 par Google Earth Engine, Copernicus en secours | Données quotidiennes prêtes | Compte à valider |
| D8 | 5 modèles choisis par l'agent parmi 8 | Vraie décision d'agent, contrôlée | 8 passés à extraire |
| D9 | Interpolation, EQM, QDM, BCSD | Une base et trois concurrentes | Temps de calcul |
| D10 | `xsdba` principal, `scikit-downscale` isolé pour BCSD | Outil du catalogue respecté, sans blocage | Deux environnements |
| D11 | Validation par années récentes et par blocs | Deux tests complémentaires | 4 apprentissages par modèle |
| D12 | 6 agents, topologie superviseur | Retours en arrière possibles, coût limité | Plus de code qu'une chaîne |
| D13 | LangGraph | Boucles, reprise, pause humaine | Notions à apprendre |
| D14 | Un seul LLM gratuit : `gemini-3.5-flash-lite` | Simple | Quota par jour |
| D15 | Aucun code écrit par un LLM n'est exécuté pendant une exécution | Résultats fiables | Pas de question libre |
| D16 | Validation humaine du rapport final seulement | Démo fluide, responsabilité gardée | Limites à écrire en code |
| D17 | NetCDF partout | Un seul format | Lecture un peu plus lente |
| D18 | Streamlit, rapport PDF en français | Démo visuelle | Mise en page |
| D19 | Fonctions d'abord, serveur MCP ensuite | Avancer vite | Dernière priorité |
| D20 | Un projet en modules testés remplace le premier notebook | Un notebook seul ne se teste pas et ne reprend pas après une panne | Récrire une partie |
| D21 | QM et QDM manuels gardés comme **témoins** | Vérifier `xsdba` par une 2ᵉ écriture indépendante | Un fichier de plus |
| D22 | Aucun mélange de membres CMIP6 | Comparer des simulations de même type | Un modèle incomplet est remplacé |
| D23 | Données synthétiques pour coder | Ne pas attendre les téléchargements | Ne jamais les mettre dans un résultat |
| D24 | Développement en 8 phases et 28 étapes, une vérification sous Windows à chaque étape | Trouver les problèmes tôt | Un aller-retour par étape |
| D25 | Une seule commande de contrôle par étape, `verifier_etape.py` | Moins d'erreurs de manipulation, une trace écrite | Un fichier à tenir à jour |
| D26 | MIROC6 refusé pour `tasmax` : 66,1 °C près de Marrakech dans le passé | Valeur physiquement impossible, dans nos zones | Un modèle de moins ; INM-CM5-0 et NorESM2-MM couvrent les sensibilités faibles |
| D27 | Pas de zone « Maroc entier » : les six zones seulement | Aucun contour imposé, et les fonds de carte diffèrent au Sud | Pas de moyenne nationale |
| D28 | Zones réduites : `sud_saharien` 23,5–27,5 N et 16,2–12,0 O ; `oriental` jusqu'à 1,8 O ; `rif_nord` jusqu'à 3,75 O | 39 % des points du Sud étaient en Mauritanie ; l'Oriental dépassait en Algérie ; le Rif recouvrait l'Oriental | La région de Smara et l'extrême Sud ne sont pas couverts |
| D29 | Trait de côte Natural Earth 1:10m dans le dépôt, sans frontière | Aucun téléchargement, aucune limite politique à choisir | Les régions officielles ne sont pas dessinées |
| D30 | Notes de 0 à 1 calculées sans les modèles refusés | L'erreur de MIROC6 rapprochait artificiellement les autres et changeait le premier du classement | Le score dépend du groupe comparé ; les mesures brutes sont toujours montrées |
| D31 | Pluie : le rapport entre le modèle et son quantile est limité à 2, puis la valeur à 2 fois le maximum local d'ERA5 | Sans regarder le futur : apprentissage 1981-1990, contrôle 1991-2000, 7 modèles. Erreur sur la pluie maximale annuelle (QDM) : 15,5 mm sans limite, 8,9 avec 5, 7,2 avec 3, **5,8 avec 2**, 4,9 avec 1,5. On garde 2 : 1,5 bloquerait des hausses réelles, car la physique prévoit environ +7 % par degré | Un quantile de pluie ne peut pas plus que doubler dans le futur |
| D32 | Moteur `numpy` pour les calculs, `xsdba` comme témoin dans les tests | Environ 6 fois plus rapide, même résultat à 0,01 °C près | Nos corrections ne sont pas mélangées entre deux mois voisins |
| D33 | Signal déformé : on garde le **pire** des quatre futurs, pas la moyenne | Une méthode ne doit tromper dans aucun scénario | Plus sévère pour EQM |
| D34 | BCSD sur des moyennes **mensuelles**, puis retour aux jours du modèle | La moyenne mobile de `scikit-downscale` compte 9 lignes : 9 ans en mensuel, mais 9 jours en quotidien. En quotidien, l'écart-type de juillet passe de 2,0 à 2,8 °C | Les extrêmes quotidiens sont moins bien corrigés |
| D35 | BCSD, pluie : passé et futur prédits ensemble, puis passé ramené à une moyenne de 1 | Futur prédit seul : une pluie divisée par deux donne un rapport de 1,0 | Le changement reste affaibli : barrière |
| D36 | Quatre quantiles très hauts ajoutés : 99 ; 99,5 ; 99,8 ; 99,95 % | Avec 50 niveaux, un tiers de la pluie du Sud disparaissait (24 mm par an au lieu de 37) et la pluie maximale annuelle était trop faible de 20 %. Défaut vu sur le passé, en comparant avec ERA5 | EQM déforme un peu plus le futur ; QDM s'améliore sur les cinq modèles essayés |
| D37 | `CDD` compté par année civile, et non de septembre à août | La saison sèche va de mai à octobre : couper au 1er septembre raccourcit la série dans les six zones, jusqu'à 29 jours | Une série à cheval sur le 31 décembre est coupée |
| D38 | Limite du graphe : 80 pas au lieu de 25 | Chaque agent rend la main au Superviseur, donc deux pas par agent. Si toutes les boucles vont au bout, il faut environ 65 pas : avec 25, l'exécution s'arrêtait sans rapport | Une vraie boucle infinie serait coupée un peu plus tard ; les compteurs l'empêchent déjà |
| D39 | Budget LLM épuisé : les règles par défaut finissent le travail, au lieu d'arrêter l'exécution | Les calculs ne dépendent pas du LLM ; un rapport avec une alerte est plus utile qu'aucun rapport | Un texte moins riche |
| D40 | Le code contrôle les villes du plan, avec la liste de `config.yaml` | Un plan de forme correcte peut oublier une ville, ou accepter Fès, qui n'est dans aucune zone | Une liste de 37 villes à tenir à jour |
| D41 | Une étape qui échoue sans règle prévue : question fermée au LLM, mais le code garde le dernier mot | Le LLM ne peut ni réessayer sans fin, ni continuer sans résultat de secours | Un prompt de plus |
| D42 | Un modèle `suspect` peut être remplaçant, jamais retenu au premier choix | Six modèles seulement sont `ok`. Le point anormal de MRI-ESM2-0 est en Algérie, hors de nos zones | S'il remplace un modèle, une alerte le dit |
| D43 | Remplacement fait par le code, avec l'ordre choisi par l'agent, sauf si la diversité se perd | Rapide, sans appel au LLM, et toujours pareil | L'agent n'explique pas ce second choix |
| D44 | Les modèles demandés avec `--modeles` ne passent pas par l'agent | L'humain a déjà décidé | Les règles de diversité ne s'appliquent pas |
| D45 | Le code refuse une méthode « dominée » : une autre est meilleure de plus de 0,03 et ne déforme pas plus le futur | Sans cette règle, un choix absurde mais accepté par les barrières passerait | L'agent n'est libre que devant un vrai compromis. Avec nos cinq modèles, QDM domine les deux fois |
| D46 | Les barrières restent sur la moyenne des modèles ; une alerte nomme chaque modèle qui échoue seul | Une seule méthode par variable garde des résultats comparables | Un modèle peut être moins bien corrigé que les autres |
| D47 | Les tournures « le seul », « le plus sensible », « le meilleur score » sont vérifiées par le code dans les raisons du Collecteur | Le 25 décembre, une raison fausse a été acceptée : elle ne citait que de vrais nombres | Seules ces tournures sont contrôlées ; une autre erreur de sens peut passer |
| D48 | Les faits sont calculés sur les points des six zones, les cartes sur toute la terre | Six fois plus rapide. Écart mesuré avec IPSL : 0 pour la température, 0,5 point au plus pour la pluie | Une valeur de pluie peut différer d'une unité entre un fait et le tableau de l'étape 3.4. Le rapport n'utilise que les faits |
| D49 | Le Rédacteur ne reçoit pas les valeurs, seulement le sens et le mode d'emploi de chaque fait | Il ne peut pas recopier un nombre qu'il n'a pas vu | Il ne peut pas comparer deux tailles ; le tableau du rapport le permet |
| D50 | Un verbe de sens est obligatoire devant un fait clair, et interdit devant un fait dont le signe est incertain | « La pluie est de 38 % » ne veut rien dire ; « diminue de » serait faux si l'intervalle contient zéro | Des phrases un peu répétitives |
| D51 | À la fin des essais, une section qui garde une erreur de nombre est remplacée par un texte écrit par le code | Un nombre faux ne doit pas arriver à l'humain, même signalé | Un style répétitif dans ce cas ; une alerte le dit |
| D52 | Le gardien passe avant le Vérificateur ; s'il trouve une erreur, le modèle de langage n'est pas appelé | Une erreur de nombre est certaine et gratuite à trouver | Les défauts de style attendent le passage suivant |
| D53 | Une année sans données (2030, 2070...) est refusée par le code, avec les périodes possibles. Si une année valable est aussi demandée, seule celle-ci est étudiée, et c'est écrit | Remplacer 2030 par 2041-2060 en silence tromperait le lecteur ; ajouter 2021-2040 demande 32 fichiers de plus | Un utilisateur intéressé par les années proches n'a pas de réponse |
| D54 | Le brouillon PDF est fait avant la pause, le PDF validé après. Leur contenu a la même empreinte | L'humain valide exactement ce qui est publié | Deux fichiers par exécution |
| D55 | Les cartes du PDF montrent les six zones seulement, avec la médiane des modèles | Les calculs des faits suffisent : aucune attente de plus | Le reste du pays est gris |
| D56 | Seuils et règles gelés le 26 décembre, sans ajustement. Une empreinte dans `config.yaml` rend tout changement visible | Ne pas choisir les règles après les résultats | Un vrai changement demande une date, une raison et un nouveau calcul complet |
| D57 | La sélection finale est enregistrée dans `evaluation/selection_finale.json` et réutilisée. `--rechoisir` redemande à l'agent | Une petite différence de réponse changerait les nombres du rapport | L'agent choisit une fois ; ensuite il répare seulement |
| D58 | Le calcul complet porte sur les six zones, pas sur tout le pays | C'est tout ce que le rapport utilise, et c'est beaucoup plus rapide | Pas de carte du pays entier pour les cinq modèles |
| D59 | Les faits sont calculés avant l'Évaluateur | Il cite des faits : ils doivent exister | Le plan avait l'ordre inverse |
| D60 | L'intervalle vient des 5 modèles × 3 méthodes, même refusées aux barrières | Plus prudent : la méthode est aussi une source de doute | Intervalle un peu plus large ; 12 faits passent de « solide » à « moyen » |
| D61 | Les parts de variance sont moyennées sur les zones et les indicateurs demandés, avec les deux scénarios même si un seul est demandé | Une part n'a pas d'unité ; sans deux scénarios, leur effet n'est pas mesurable | Les parts dépendent de la question |
| D62 | L'Évaluateur écrit sans chiffre et sans étiquette, et ne voit aucune valeur | Le code peut vérifier ses mots : sens, zone, période, source | Les nombres sont ajoutés par le Rédacteur, sous contrôle |
| D63 | Après deux refus, le code garde les parties justes du bilan de l'agent | Une seule phrase fausse faisait perdre tout le travail | L'auteur affiché est « agent et code » |
| D64 | Le PDF est une note scientifique : noir, blanc, une couleur d'accent, police STIX, tableaux à trois filets | Lisible, sobre, imprimable en noir et blanc | Les anciens PDF ne passent plus le contrôle |
| D65 | « Données et méthode » et les références sont écrites par le code | Ce texte doit décrire exactement ce qui a été fait | L'agent écrit quatre sections au lieu de cinq, et un appel de moins |
| D66 | À partir de quatre zones, le résumé est une synthèse du code : plus petite et plus grande valeur | Énumérer six zones n'est pas un résumé | L'agent garde les autres sections |
| D67 | Une section compare toutes les zones à la même période | Deux zones à deux périodes ne se comparent pas | Moins d'indicateurs dans le texte ; ils sont dans les tableaux |
| D68 | Le code écrit la source principale de l'incertitude, l'accord commun des modèles et le choix des zones citées | Ces phrases ont une seule bonne version ; l'agent les répétait ou les déformait | L'agent garde le choix des résultats et leur rédaction |
| D69 | À partir de quatre zones, une section cite la zone qui change le moins et celle qui change le plus | Six zones dans un paragraphe sont illisibles | Les autres zones sont dans le tableau |
| D70 | L'accord des modèles est contrôlé par le code dans les deux sens ; les remarques du Vérificateur sur ce point sont ignorées | Une remarque fausse a fait écrire un désaccord qui n'existait pas | Le Vérificateur juge la clarté, les certitudes et les causes |
| D71 | Les agents tournent dans un fil séparé ; la page lit l'état dans SQLite et le déroulement dans la trace | Streamlit rejoue la page à chaque clic : un calcul dans la page serait relancé ou coupé | Fermer le terminal arrête l'étude ; elle se reprend ensuite |
| D72 | Une seule étude à la fois. La même question deux fois en trois secondes est un double clic | Un ordinateur de 8 Go ne fait pas deux calculs confortablement | Une deuxième personne doit attendre |
| D73 | L'identifiant de l'étude est dans l'adresse de la page | Recharger, ou ouvrir une autre fenêtre, retrouve la même étude | L'adresse marche seulement sur cet ordinateur |
| D74 | La page a la même apparence que le rapport, avec la police STIX copiée dans `static/` | Un seul style pour tout le projet, et aucune connexion nécessaire pour la police | 860 Ko de polices dans le dépôt |
| D75 | La page « Résultats » lit les faits et les cartes déjà calculés, sans jamais calculer | Un nombre affiché ne peut pas différer du rapport | Pas de carte pour les quatre indicateurs que le rapport ne dessine pas |
| D76 | Approuver demande un nom ; la touche Entrée n'approuve pas | On sait qui a validé, et personne ne publie par accident | Un geste de plus |
| D77 | Hors ligne, une question nouvelle est traitée par les règles du programme, et la page le dit | Une réponse honnête vaut mieux qu'un refus ou qu'une réponse inventée | Texte plus simple pour une question nouvelle |
| D78 | Les figures sont créées avec `Figure(...)`, sans `pyplot`, dans tout ce que l'application utilise | Streamlit ferme les figures de `pyplot` après chaque affichage, même pendant qu'un agent dessine | Les scripts d'exploration gardent `pyplot` |
| D79 | « La plupart des modèles » doit porter sur le nombre concerné ; si une phrase mélange deux niveaux d'accord sans le dire clairement, elle est refusée | À Marrakech, la réserve était placée sur le scénario solide | L'agent écrit parfois une phrase de plus |
| D80 | Une panne est « réparée » si les nombres sont ceux d'une étude témoin, « signalée » s'ils changent et que le PDF le dit. Sinon c'est un échec | Un résultat différent et silencieux est le pire cas | Un modèle remplacé est « signalé », pas « réparé » |
| D81 | Les pannes agissent sur une vraie copie des données, choisie par la variable `COPIE_DONNEES` | Aucun risque pour les vraies données | Environ 2,5 Go pendant quelques minutes |
| D82 | Disjoncteur : après une série d'attentes sans réponse, un seul essai par demande jusqu'à la prochaine réponse | 24 demandes et 390 s perdues par étude, mesurées à l'étape 7.3 | 9 demandes et 65 s |
| D83 | Si une étude n'utilise pas la méthode du calcul complet (QDM), le rapport le dit et donne la raison | Les nombres ne sont plus comparables aux autres rapports | Une ligne de plus dans `config.yaml`, hors du protocole gelé |
| D84 | Les demandes à Gemini sont comptées dans un fichier commun, avec l'heure de retour quand la limite du jour est atteinte | L'application et les scripts partagent la même limite | Une petite écriture à chaque demande |
| D85 | Une seule clé, pas de rotation entre plusieurs clés | Les limites sont par projet, et les conditions de Google interdisent de les contourner. Le cache suffit : 3 à 8 demandes par étude nouvelle | Pour plus de demandes : activer la facturation, ou un modèle de secours dans `config.yaml` |
| D86 | La page a sa propre apparence : fond noir, une photo de la Terre, une couleur. Remplace D74 | Lisible sur un vidéoprojecteur, et la page se distingue du document publié | Deux styles à entretenir : la page et le rapport |
| D87 | Le rapport s'affiche sur une feuille blanche, avec la police du PDF | La personne qui approuve doit voir ce qui sera publié | Une grande zone blanche dans une page noire |
| D88 | L'image et les polices sont dans `static/` et servies par l'application | La démonstration doit marcher sans Internet | 400 Ko de plus dans le dépôt |
| D89 | Chaque nombre d'un texte est contrôlé par un programme à part, qui lit le texte fini et la référence, sans les étiquettes | Contrôler les agents avec leurs propres étiquettes ne prouverait rien | Une phrase ambiguë compte à part : les cas sont listés pour être relus |
| D90 | Trois séries, avec des réponses séparées | Le modèle de langage ne répond pas deux fois pareil | Environ 180 requêtes |
| D91 | E2 a deux versions : un prompt sans données, et un prompt avec les bons résultats | Comparer seulement à un prompt sans données serait trop facile pour les agents | Une expérience de plus |
| D92 | Si Gemini manque pendant une étude, elle ne compte pas comme une étude d'agents | Les règles auraient pris le relais en silence, et le résultat serait faux | Il faut relancer la commande |
| D93 | Le gardien refuse un nom de zone abîmé | « Casablanca-Trader » est passé dans un rapport : seuls les nombres étaient contrôlés | Une vraie région hors des six serait aussi refusée, ce qui est voulu |
| D94 | Le contrôle des nombres a été corrigé après la première mesure, puis appliqué à tous les textes, et les deux résultats sont gardés | Il était injuste avec les systèmes concurrents | Il faut l'expliquer |
| D95 | La démonstration contient les vrais résultats, pas des données inventées | Une personne qui découvre le projet voit les mêmes nombres que nous | Aucun nouveau calcul possible sans les données complètes |
| D96 | Les réponses de Gemini aux trois exemples sont livrées, et relues avant de demander à Gemini | La démonstration marche sans clé et sans Internet, sur tout ordinateur | Un exemple ne change plus, sauf avec `--neuf` |
| D97 | Le plan de travail et le modèle de fiche sont retirés du dépôt | Ils servaient à construire, pas à comprendre | Ils restent dans l'historique de Git |
| D98 | L'historique entier est relu avant de montrer le dépôt | Une clé effacée d'un fichier reste dans les anciens commits | Une à trois minutes |
| D99 | Quatre périodes futures de 20 ans, de 2021 à 2100. Remplace D4 et complète D53. Le protocole est gelé de nouveau, avant de voir les nouveaux résultats | « Et en 2030 ? » est une question normale, et il n'y a plus de trou entre 2060 et 2081 | 96 fichiers de plus, et un calcul complet deux fois plus long |
| D100 | Le bruit ajouté à la pluie garde le même numéro pour les anciennes périodes | Les 4 032 anciens résultats doivent rester les mêmes au chiffre près | Une petite table dans `execution.py` |
| D101 | Au-delà de deux périodes, le texte cite la plus proche et la plus lointaine ; les tableaux donnent toutes les périodes, quatre colonnes au plus | Citer les quatre ferait un texte deux fois plus long et répétitif | Un tableau de plus par variable |
| D102 | Quand deux sources d'incertitude ont moins de 10 points d'écart, le rapport cite les deux | En 2061-2080, 44 % et 43 % : écrire « surtout du modèle » serait trompeur | |
| D103 | Les années 2015-2020 sont téléchargées mais ne forment pas une période étudiée | Six ans, c'est trop court pour une moyenne de climat | Une question sur 2015 à 2020 est encore refusée |
| D104 | L'instrument de mesure n'est pas modifié après avoir vu un résultat, même quand il se trompe | Corriger l'instrument pour gagner trois nombres ferait douter de tous les autres | 564 sur 567 au lieu de 567 sur 567, avec l'explication |
| D105 | Plusieurs clés Gemini, essayées dans l'ordre de `.env`. La première libre sert ; on attend seulement si toutes sont pleines. Une limite du jour ferme la clé jusqu'à minuit en Californie, une limite par minute pour le temps donné par Google, un refus pour une heure | 500 requêtes par jour arrêtent une série d'expériences | Chaque clé doit venir d'un projet Google différent. Changer de clé ne coûte rien au budget. Rejeté : changer de clé pour une surcharge ou une coupure du réseau, car une autre clé n'y peut rien |
| D106 | Une animation montre un changement ou n'existe pas. Une entrée joue une fois, une seule boucle est permise (l'étape en cours), et tout est écrit dans `src/interface/mouvement.py`, en CSS | La page est redessinée chaque seconde pendant une étude : sans règle, tout clignote | Pas de bibliothèque d'animation, donc pas d'effet très complexe. Quand l'axe du graphique change, les barres ne glissent pas : le trajet n'aurait pas de sens |

## À décider

| Question | Avant l'étape | Réponse |
|---|---|---|
| Quel fichier de contour pour « Maroc entier », et quelle source ? | 2.2 | Aucun : zone désactivée, voir D27 |
| Limite Gemini par jour, page « Rate limits » d'AI Studio ? | 1.3 | 500 par jour, 15 par minute, 250 000 tokens par minute |
| Seuils des barrières après la validation complète ? | 6.1 | Inchangés, gelés le 26 décembre, voir D56 |
| Forme du rapport, durée de la soutenance ? Remise prévue le 26 décembre à 18 h | 8.3 | |
