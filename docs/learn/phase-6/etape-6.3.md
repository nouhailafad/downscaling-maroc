# Étape 6.3 : le rapport complet et sa nouvelle forme

> Phase 6 · 26 décembre 2026 · Fichiers : `src/rapport/pdf.py`, `style.py`, `cartes_du_rapport.py`, `methode.py`, `assemblage.py`, `trous.py`, `src/agents/redacteur.py`, `tests/test_rapport_complet.py`, `tests/test_corrections_texte.py`

## 1. En une minute

Le PDF ressemble maintenant à une courte note scientifique : noir, blanc et **une seule couleur**. Le texte est plus court et va droit au résultat. Les cartes montrent où les modèles ne sont pas d'accord. Avec cette étape, la partie scientifique est finie.

## 2. Où on est dans le projet

```text
faits ─► Évaluateur ─► Rédacteur ─► Vérificateur ─► PDF
                       4 sections                   + méthode, tableaux, figures, références (code)
```

## 3. Les notions à connaître

### Carte d'accord
Une couleur dit la valeur du changement. Des **hachures** disent que moins de 80 % des modèles vont dans le même sens. Une zone colorée et hachurée est donc une valeur à lire avec prudence.

### Raconter un résultat incertain
Faux : « La pluie extrême augmente. » Juste : « Le sens du changement n'est pas établi. » On donne la valeur et l'intervalle, et le lecteur voit que zéro est dedans.

### Une seule couleur
Une couleur doit avoir un sens. Ici, le bordeaux veut dire : plus chaud, ou moins de pluie. Le gris veut dire : plus de pluie.

### Tableau scientifique
Trois traits horizontaux, aucun fond, aucun trait vertical. L'œil lit les nombres, pas les cases.

### Référence bibliographique
Quand on utilise une méthode, on cite son auteur dans le texte, puis on donne la référence complète à la fin.

## 4. Le plan du PDF

| Partie | Qui l'écrit |
|---|---|
| Titre, question posée, statut | Le code |
| Résumé | L'agent ; le code à partir de quatre zones |
| 1 Données et méthode | Le code |
| 2 Température, 3 Précipitations | L'agent, avec une carte et un tableau du code |
| 4 Incertitudes | L'agent, avec le tableau des sources et la figure des intervalles |
| 5 Limites, références, annexe | Le code |

### Pourquoi la méthode est écrite par le code
Elle décrit exactement ce que le programme a fait : modèles, périodes, méthodes, seuils. Une phrase inventée ici serait grave, et ce texte change peu.

### Pourquoi un résumé par le code à partir de quatre zones
Énumérer six zones n'est pas un résumé. Le code donne la plus petite et la plus grande valeur, avec le nom des zones.

## 5. Ce qui a été corrigé

| Avant | Maintenant |
|---|---|
| Une zone à une période, l'autre zone à une autre | Toutes les zones à la même période |
| Le résumé oubliait la pluie d'une zone | Chaque zone a la chaleur et la pluie |
| L'Évaluateur pouvait écrire « augmente » pour un signe incertain | Refusé |
| « Par ailleurs », « il est important de noter », phrases vides | Retirés par le code |
| Bandeau, titres bleus, fonds gris, cinq palettes | Noir, blanc, bordeaux |
| Cinq gros fichiers relus pour chaque carte | Un petit fichier gardé |

### Corrections après la relecture des trois rapports

Aucun nombre n'était faux. C'est le texte qui était maladroit.

| Vu dans un rapport | Cause | Correction |
|---|---|---|
| « Les informations concernant d'autres variables manquent. » | La consigne disait « pour chaque variable », même s'il n'y en a qu'une | Consigne changée, et phrase retirée par le code |
| « les variables tasmax et pr sont incluses » | Texte du Superviseur imprimé tel quel | Le code traduit : « la température et la pluie » (`en_clair`) |
| « la source principale qui pèse le plus » | L'agent réécrivait une phrase que le code sait déjà faire | Le code écrit cette phrase, à partir du calcul |
| « Les modèles s'accordent sur ce changement » à chaque paragraphe | Une règle par paragraphe | Une seule fois si **tous** les faits cités sont solides |
| Question sur les canicules, réponse qui commence par la température moyenne | L'indicateur demandé n'était pas nommé dans la consigne | Il est nommé ; si l'ordre est mauvais, une seconde version est demandée |
| Six zones énumérées dans un seul paragraphe | L'agent recevait les faits des six zones | Il reçoit la zone qui change le moins et celle qui change le plus ; le tableau garde les six |
| « La plupart des modèles » placé sur le mauvais scénario | Le code cherchait les mots, sans regarder sur quel nombre ils portaient | Le code vérifie le nombre visé, et demande une phrase par scénario |
| « Les modèles ne s'accordent pas » alors que l'accord est de 5/5 | Le Vérificateur avait fait une remarque fausse et le Rédacteur l'a suivie ; le code ne contrôlait que le cas inverse | Un désaccord annoncé sans résultat fragile est refusé ; le code ignore cette remarque, car il contrôle déjà l'accord |

La dernière ligne est la plus importante : un agent qui relit peut aussi se tromper. Le code garde le dernier mot sur ce qu'il peut calculer.

## 6. Les bibliothèques

| Bibliothèque | Rôle |
|---|---|
| `reportlab` | La mise en page |
| `matplotlib` | Les cartes, et la police STIX, proche de Times |

## 7. Les tests

| Test | Ce qu'il empêche |
|---|---|
| SSP5-8.5 plus chaud que SSP2-4.5 dans les six zones | Des scénarios inversés |
| Mêmes périodes pour toutes les zones | Une comparaison fausse |
| Une seule couleur dans chaque figure | Le retour de l'arc-en-ciel |
| Hachures vraiment dessinées | Une légende qui parle de hachures absentes |
| Chaque citation a sa référence | Une source manquante |
| Un nombre changé dans un tableau | Un PDF différent des calculs |
| Les phrases maladroites vues dans les rapports | Leur retour (`test_corrections_texte.py`) |

Le test des hachures a trouvé une vraie erreur : la légende les annonçait, mais elles n'étaient pas visibles.

## 8. Toutes les commandes de l'étape

| Commande | Ce qu'elle fait |
|---|---|
| `python scripts/verifier_etape.py 6.3` | Tous les contrôles et les trois rapports de référence |
| `python scripts/lancer.py "ta question"` | Un rapport |
| `python scripts/controler_pdf.py 3` | Relit les trois derniers PDF validés, et cherche les défauts de texte connus |

Les anciens PDF ne passent plus `controler_pdf.py` : leur forme est différente. C'est normal.

## 9. Ce qui n'est pas parfait

- Les cartes montrent les six zones, pas tout le pays.
- Les hachures comptent les modèles, pas les méthodes de correction.
- Le détail à 25 km vient de la correction. Les modèles ont des mailles de 80 à 250 km.

## 10. Questions qu'on peut te poser

**Comment lire une case hachurée ?**
La couleur donne la médiane, mais les modèles ne vont pas tous dans le même sens. Il ne faut pas conclure.

**Pourquoi la même échelle pour les deux cartes ?**
Sinon, deux couleurs identiques voudraient dire deux valeurs différentes.

**Pourquoi le Sud saharien est-il en mm ?**
Il y pleut très peu. Passer de 10 à 5 mm fait −50 %, un nombre impressionnant pour presque rien.

**Que veut dire la croix † ?**
Moins de 80 % des modèles ont le même signe.

## 11. Vérifie que tu as compris

1. Que veulent dire les hachures ?
2. Que veut dire le bordeaux sur la carte de la pluie ?
3. Qui écrit la section « Données et méthode » ?
4. Que contient le résumé pour six zones ?
5. Pourquoi citer Cannon et al. ?

---
**Réponses :** 1. Moins de 80 % des modèles sont d'accord sur le signe. 2. La pluie diminue. 3. Le code. 4. La plus petite et la plus grande valeur, avec les zones, et les signes incertains. 5. Ce sont les auteurs de la méthode QDM.
