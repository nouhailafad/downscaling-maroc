# Étape 5.1 : les faits et le contrôle par code

> Phase 5 · 25 décembre 2026 · Fichiers : `src/rapport/faits.py`, `controle.py`, `limites.py`, `scripts/montrer_faits.py`

## 1. En une minute

Un modèle de langage écrit bien, mais il peut inventer un chiffre. Notre solution : il n'écrit **jamais** un chiffre. Il écrit une étiquette, comme `{{F020}}`, et le code la remplace par la vraie valeur. Ensuite, un **gardien** relit chaque phrase et refuse celles qui sont fausses.

## 2. Où on est dans le projet

```text
5 modèles corrigés ─► FAITS (code) ─► Rédacteur (5.2) ─► GARDIEN (code) ─► Vérificateur (5.2) ─► PDF (5.3)
```

## 3. Les notions à connaître

### Fait
Un résultat calculé, avec tout son contexte :

| Champ | Exemple |
|---|---|
| Identifiant | F020 |
| Indicateur | Pluie totale de l'année |
| Zone, période, scénario | Souss-Massa, 2081-2100, SSP5-8.5 |
| Valeur et intervalle | −41 %, entre −13 et −57 % |
| Accord | 4 modèles sur 5 |

### Étiquette
Le mot `{{F020}}` dans une phrase. Le code le remplace à la fin.

> « La pluie diminue de {{F020}}. » → « La pluie diminue de 41 % (entre 13 et 57 %). »

### Médiane et intervalle
La médiane est la valeur du milieu des cinq modèles. L'intervalle va du 10ᵉ au 90ᵉ centile. **Ce n'est pas une probabilité** : il décrit nos cinq modèles, rien de plus.

### Arrondi
La température à 0,1 °C, les jours à l'unité, la pluie à 1 %. Plus de décimales donnerait une fausse impression de précision.

### Expression régulière
Un motif pour chercher dans un texte. Par exemple `\{\{(F\d{3})\}\}` trouve toutes les étiquettes.

## 4. Les mots pour dire l'accord

| Étiquette | Condition | Ce que le texte peut dire |
|---|---|---|
| solide | 4 modèles sur 5, intervalle d'un seul signe | « Les modèles s'accordent » |
| moyen | 4 modèles sur 5, intervalle qui contient zéro | « La plupart des modèles indiquent » |
| fragile | Moins de 4 sur 5 | « Les modèles ne s'accordent pas » |

## 5. Les premiers résultats avec cinq modèles

Scénario SSP5-8.5, 2081-2100, comparé à 1981-2014, avec le groupe de la règle par défaut.

| Zone | Température maximale moyenne | Jours de plus au-dessus de 35 °C | Pluie de l'année |
|---|:-:|:-:|:-:|
| Rif et Nord | +4,5 °C | 44 | −40 % |
| Casablanca-Settat | +4,4 °C | 40 | −42 % |
| Marrakech-Haut Atlas | +5,4 °C | 56 | −37 % |
| Souss-Massa | +5,1 °C | 61 | −41 % |
| Oriental | +5,6 °C | 77 | −38 % |
| Sud saharien | +4,6 °C | 73 | −9 mm |

**Provisoire :** la liste des cinq modèles et l'incertitude sont fixées aux étapes 6.1 et 6.2.

**Le plus incertain :** la plus forte pluie en un jour. Dans quatre zones sur six, les modèles ne s'accordent même pas sur le sens du changement.

## 6. Le gardien

| Règle | Refusé | Accepté |
|---|---|---|
| Étiquette | `{{F999}}` | `{{F020}}` |
| Chiffre libre | « diminue de 30 % » | « 2081-2100 », « SSP5-8.5 » |
| Calcul en mots | « deux fois plus » | « davantage » |
| Sens | « augmente de » pour une baisse | « diminue de » |
| Contexte | Le nombre du Souss attribué à l'Oriental | La bonne zone |
| Accord | « les modèles s'accordent » pour un fait fragile | « ne s'accordent pas » |
| Certitude | « il fera plus chaud » | « les simulations indiquent » |
| Limites | Une des six manque | Les six |

**Le contexte est la règle la plus utile.** Un vrai nombre mis au mauvais endroit est une erreur grave, et facile à manquer en relisant.

## 7. Les fonctions

| Fonction | Rôle |
|---|---|
| `fabriquer_faits` | Crée les faits, toujours dans le même ordre |
| `afficher` | Écrit la valeur en français : virgule, unité, intervalle |
| `faits_de_section` | Choisit 12 faits au plus par section. L'annexe garde tout |
| `decrire_faits` | Le tableau pour le Rédacteur, **sans les valeurs** |
| `controler_texte` | Le gardien |
| `limites_absentes` | Vérifie les six phrases obligatoires |

## 8. Les tests

Seize paragraphes justes et trente-neuf phrases fausses. Un fait est aussi recalculé à la main, par un autre chemin, et donne la même valeur.

## 9. Toutes les commandes de l'étape

| Commande | Ce qu'elle fait |
|---|---|
| `python scripts/verifier_etape.py 5.1` | Tous les contrôles |
| `python scripts/montrer_faits.py` | Les faits de la dernière exécution, et le gardien |
| `python scripts/montrer_faits.py --phrase "À Agadir, la pluie augmente de {{F020}}."` | Essayer ta propre phrase |

## 10. Deux corrections de l'étape 4.4

- Le LLM se trompait sur le point faible de la méthode choisie. Le code l'écrit maintenant lui-même.
- Il expliquait un choix par la règle « un modèle par institut », alors qu'aucun institut n'est en double. Le code refuse cette raison si elle est fausse.

## 11. Ce qui n'est pas parfait

- Le gardien reconnaît des tournures, il ne comprend pas la langue. Une phrase inhabituelle peut passer, ou être refusée à tort.
- « Solide » veut dire que nos modèles s'accordent, pas que le résultat est certain. Ils peuvent se tromper ensemble.
- L'intervalle vient ici de cinq valeurs. L'étape 6.2 ajoutera les autres méthodes.

## 12. Le jury peut demander

**Comment empêchez-vous le LLM d'inventer un chiffre ?**
Il ne voit pas les valeurs, il n'a pas le droit d'écrire un chiffre, et le code vérifie chaque phrase.

**Et s'il met le bon chiffre au mauvais endroit ?**
Le gardien compare la zone, la période et le scénario de la phrase avec ceux du fait.

**Pourquoi la médiane et pas la moyenne ?**
Un modèle extrême change beaucoup la moyenne, et peu la médiane.

**Que veut dire « 4/5 » ?**
Quatre modèles sur cinq vont dans le même sens que la médiane.

## 13. Vérifie que tu as compris

1. Qui écrit les chiffres du rapport ?
2. À quoi sert une étiquette ?
3. Quand un fait est-il « fragile » ?
4. L'intervalle est-il une probabilité ?
5. Pourquoi la pluie du Sud est-elle en mm ?

---
**Réponses :** 1. Le code. 2. Elle marque la place d'un fait, que le code remplace par sa valeur. 3. Quand moins de quatre modèles sur cinq vont dans le même sens. 4. Non, il décrit seulement nos simulations. 5. Il pleut très peu : un pourcentage n'aurait pas de sens.
