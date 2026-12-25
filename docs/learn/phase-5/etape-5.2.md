# Étape 5.2 : le Rédacteur et le Vérificateur

> Phase 5 · 25 décembre 2026 · Fichiers : `src/agents/redacteur.py`, `verificateur.py`, `src/rapport/trous.py`, `assemblage.py`, `scripts/montrer_rapport.py`, `tester_redaction.py`

## 1. En une minute

Les calculs sont prêts. Il faut maintenant un texte clair. Le **Rédacteur** l'écrit, sans jamais voir ni écrire un nombre. Le **gardien** contrôle les nombres. Le **Vérificateur**, un autre agent, relit le sens. S'il y a une erreur, seule la section fausse est réécrite.

## 2. Où on est dans le projet

```text
faits ─► RÉDACTEUR ─► gardien (code) ─► VÉRIFICATEUR ─► humain (5.3)
             ▲                               │
             └──── sections en erreur ◄──────┘   2 fois au plus
```

## 3. Les notions à connaître

### Séparation des rôles
Celui qui écrit ne se note pas lui-même. Un second agent, avec d'autres consignes, voit mieux les défauts. C'est comme faire relire son mémoire par quelqu'un d'autre.

### Réflexion et critique
Le cycle « écrire, critiquer, corriger » améliore un texte. Il faut une limite, sinon il tourne sans fin : ici, deux corrections.

### Texte à trous
Un texte écrit par le code avec des phrases toutes faites. Il est répétitif, mais **toujours juste**. Il sert de secours.

## 4. Les cinq sections

| Section | Mots | Faits au plus |
|---|:-:|:-:|
| Température et canicules | 200 | 8, ou 12 pour plus de quatre zones |
| Pluie et sécheresse | 200 | 8, ou 12 |
| Ce qui est sûr, ce qui l'est moins | 150 | 6 |
| Méthode | 150 | aucun |
| Résumé | 120 | 6 ou 8 |

Le résumé est écrit **en dernier**, avec les faits déjà utilisés, mais il est affiché en premier.

## 5. Qui contrôle quoi

| Erreur | Trouvée par |
|---|---|
| Un chiffre inventé, une mauvaise zone, un mauvais sens | Le gardien (code) |
| « deux fois plus », « il fera », « parfaitement » | Le gardien (code) |
| Une cause inventée : « à cause de l'anticyclone » | Le Vérificateur (LLM) |
| Une phrase confuse, un terme non expliqué | Le Vérificateur (LLM) |
| Tout le reste | L'humain |

### Le code contrôle aussi le contrôleur
Le Vérificateur peut inventer une remarque. S'il cite une phrase qui n'existe pas dans le rapport, le code l'ignore.

### Deux garanties du code
1. Une section juste n'est **jamais** remplacée par une section fausse.
2. Après deux corrections, une section qui garde une erreur de nombre devient un texte à trous.

## 6. Ce que le code ajoute lui-même

Le modèle de langage ne peut pas les oublier : la note de chaque méthode (par exemple 0,53 pour la pluie), les six limites, les hypothèses, les alertes et l'annexe de tous les faits.

## 7. Les tests

| Test | Ce qu'il empêche |
|---|---|
| 60 rapports à trous au hasard | Un texte de secours faux |
| Une erreur répétée jusqu'au dernier passage | Un nombre faux devant l'humain |
| Une phrase inventée par le Vérificateur | Corriger un défaut qui n'existe pas |
| Gemini muet | Pas de rapport du tout |
| Une correction demandée par l'humain | Un commentaire perdu |

## 8. Toutes les commandes de l'étape

| Commande | Ce qu'elle fait |
|---|---|
| `python scripts/verifier_etape.py 5.2` | Tous les contrôles |
| `python scripts/montrer_rapport.py` | Le rapport de la dernière exécution |
| `python scripts/montrer_rapport.py --etiquettes` | Le texte avant le remplacement des étiquettes |
| `python scripts/tester_redaction.py` | Sabote un rapport et regarde qui le voit |

## 9. Ce qui n'est pas parfait

- Une phrase fausse, sans nombre et bien écrite, peut passer les deux contrôles. C'est pour cela qu'un humain relit.
- Le Rédacteur et le Vérificateur utilisent le même modèle de langage : ils peuvent avoir les mêmes défauts.
- Le gardien est strict. Il peut refuser une phrase correcte mais inhabituelle.

## 10. Le jury peut demander

**Pourquoi deux agents et pas un seul ?**
Un auteur voit mal ses propres erreurs. Le second a une autre consigne : chercher les défauts.

**Pourquoi ne pas tout faire vérifier par le LLM ?**
Pour un nombre, le code est exact, gratuit et toujours pareil. Le LLM sert au sens, que le code ne comprend pas.

**Que se passe-t-il si le texte reste mauvais ?**
Un nombre faux est remplacé par le texte à trous. Un défaut de style est affiché à l'humain, qui décide.

**Le Rédacteur connaît-il les résultats ?**
Il sait si un fait monte ou descend et si les modèles s'accordent. Il ne connaît pas la valeur.

## 11. Vérifie que tu as compris

1. Qui trouve un chiffre inventé ?
2. Qui trouve une cause inventée ?
3. Pourquoi le résumé est-il écrit en dernier ?
4. Que devient une remarque sur une phrase qui n'existe pas ?
5. À quoi sert le texte à trous ?

---
**Réponses :** 1. Le gardien, du code. 2. Le Vérificateur, un modèle de langage. 3. Pour utiliser seulement les faits déjà cités. 4. Le code l'ignore. 5. À donner un texte juste quand le modèle de langage ne répond pas ou se trompe.
