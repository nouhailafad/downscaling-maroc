---
name: ecrire-fiche-learn
description: Écrire la fiche pédagogique docs/learn/phase-X/etape-X.Y.md qui explique toute l'étape à une débutante. À utiliser à la fin de chaque étape.
---

# Écrire la fiche d'une étape

**Lectrice :** étudiante en master, à l'aise avec Python simple. Elle ne connaît ni LangGraph, ni xarray, ni les tests, ni Git, ni le climat. Elle devra expliquer cette étape devant un jury.

1. Copie la structure de `docs/learn/_MODELE.md` dans `docs/learn/phase-X/etape-X.Y.md`. Garde toutes les parties.
2. Explique **tout ce qui a été fait** : chaque fichier, chaque bibliothèque nouvelle, chaque commande lancée, chaque test. Pour chacun : **c'est quoi, pourquoi on l'a fait, comment ça marche**.
3. Pour le code : montre les parties importantes, 5 à 20 lignes à la fois, copiées du vrai code. Explique ensuite ligne par ligne ou bloc par bloc. N'explique jamais un code qui n'est pas dans le dépôt.
4. Explique aussi les commandes Git de l'étape, même `git add` et `git push`, avec le message `etape X.Y : ...`.
5. Chaque mot technique est défini à sa première apparition, avec une image de la vie courante si elle aide.
6. Un exemple avec de **petits nombres** pour chaque calcul.
7. Phrases courtes. Pas de « il suffit de », « évidemment », « simplement ».
8. Ne mets aucun résultat que tu n'as pas mesuré. Un exemple inventé porte la mention « exemple fictif ».
9. Ajoute la fiche dans le tableau de `docs/learn/README.md`.

Longueur : ce qu'il faut pour tout expliquer, en général 150 à 400 lignes. La fiche 1.1 explique aussi tout le code du kit : elle est plus longue.
