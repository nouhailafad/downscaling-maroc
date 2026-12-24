# WORKFLOW : la méthode, à répéter pour chaque étape

## Les rôles

| Qui | Fait | Ne fait pas |
|---|---|---|
| **Toi** | Copies les messages, lances les tests, regardes les résultats, fais les commits, décides | Accepter un code que tu ne sais pas expliquer |
| **L'assistant** (ChatGPT ou Claude) | Écrit les prompts, corrige les plans, définit les tests, donne le verdict | Écrire le code complet |
| **DeepAI Code** | Propose un plan, code, teste, écrit la fiche `docs/learn` | Faire un commit, changer `config.yaml`, l'architecture ou les seuils |

## Le cycle

```text
   ASSISTANT                    TOI                      DEEPAI
 1 prompt de plan      ──────►  copie      ──────►   propose un plan
 2 relit le plan       ◄──────  copie      ◄──────   (aucun fichier modifié)
   → prompt de code    ──────►  copie      ──────►   code + tests + fiche learn
   → tes tests manuels ──────►  gardes
 3                              lances tes tests ◄── compte rendu
 4 verdict             ◄──────  envoies compte rendu + sorties des tests
   VALIDÉ : commandes Git + prompt de plan de l'étape suivante  → retour en 1
   À CORRIGER : prompt de correction                            → retour en 3
```

**Une étape = une session DeepAI neuve.** Une session longue oublie et mélange. `AGENTS.md` lui redonne le contexte.
**Une phase = une conversation neuve avec l'assistant.** Elle commence par le message 0.

---

## Message 0 : ouvrir une nouvelle conversation avec l'assistant (début de phase)

Colle d'abord le bloc de `docs/assistant/INSTRUCTIONS.md` (sauf s'il est déjà dans les instructions du projet), puis :

```text
Voici l'état du projet :
[COLLE PROGRESS.md]

Phase à faire :
[COLLE LA PARTIE DE PHASES.md DE CETTE PHASE]

Écris le prompt de plan de la première étape de cette phase, dans un seul bloc à copier.
```

## Message 1 : demander le plan à DeepAI

Il vient de l'assistant. Passe DeepAI en **mode Plan** avant de le coller. Pour l'étape 1.1, il est dans `FIRST_PROMPT.md`.

## Message 2 : faire relire le plan par l'assistant

```text
Étape [X.Y]. Voici le plan de DeepAI :

[COLLE LE PLAN COMPLET]

Relis-le selon tes instructions (réponse de type A).
```

Tu reçois le verdict, le **prompt de code**, tes **tests manuels** et ce qu'il faut renvoyer. Garde les tests de côté.

## Message 3 : lancer le code

Quitte le mode Plan. Copie le prompt de code de l'assistant dans la **même** session DeepAI. Attends la fin et son compte rendu.

Avant tes tests, regarde ce qui a changé :

```bash
git status
git diff --stat
```
Un fichier inattendu, par exemple `config.yaml` ? Signale-le à l'assistant dans le message 4.

## Message 4 : rendre compte à l'assistant

Lance **toi-même** chaque test manuel. « Tous les tests passent » écrit par une IA n'est pas une preuve.

```text
Étape [X.Y]. Compte rendu de DeepAI :
[COLLE]

Résultats de MES tests, lancés par moi :
Test 1 : [commande]
[COLLE LA SORTIE, 30 DERNIÈRES LIGNES AU PLUS]
Test 2 : ...

git status :
[COLLE]

Ce que j'ai vu (carte, valeur, durée, chose étrange) : [...]

Donne le verdict (réponse de type B).
```

## Message 5 : si c'est à corriger

Copie le prompt de correction dans la même session DeepAI, relance **tous** les tests, renvoie le message 4. Après **deux** corrections ratées, utilise le message 6.

## Si c'est validé

1. Lis la fiche `docs/learn/phase-X/etape-X.Y.md`.
2. Explique l'étape à voix haute en une minute, sans regarder. Tu bloques ? Utilise le message 8. Le jury te posera la question.
3. Fais le commit avec les commandes données par l'assistant. Elles ressemblent toujours à ceci :

```bash
git status
git add .
git commit -m "etape X.Y : titre court"
git push
```
4. Ouvre une session DeepAI neuve et colle le prompt de plan de l'étape suivante.

---

## Message 6 : débloquer un bug

```text
Bug dans [fichier, fonction].
Attendu : [...]
Obtenu : [...]
Commande qui le reproduit : [...]
Erreur (30 dernières lignes) : [...]
Déjà essayé : [...]

Donne 3 causes possibles, de la plus à la moins probable, et pour chacune un test d'une ligne qui la confirme ou l'écarte. Pas encore de correction.
```

## Message 7 : fermer une conversation avant la limite

```text
Ma session va se terminer. Résume en 15 lignes maximum, pour reprendre avec une autre IA : étape en cours, ce qui est validé, ce qui ne marche pas, décisions prises aujourd'hui, prochaine action exacte.
```
Colle la réponse dans la partie « Notes de reprise » de `PROGRESS.md`. Pour reprendre ailleurs, même avec l'autre IA, utilise le message 0.

## Message 8 : comprendre mieux

À DeepAI, pour une version arabe d'une fiche :
```text
Traduis docs/learn/phase-X/etape-X.Y.md en arabe standard simple dans docs/learn/ar/phase-X/etape-X.Y.md. Garde les mots techniques en français ou en anglais, avec une explication arabe à la première apparition. Ne traduis ni le code ni les commandes. Ne modifie aucun autre fichier.
```
À l'assistant, pour une question :
```text
Explique-moi [notion] comme à une débutante, en arabe simple, avec un exemple du projet. Garde les termes techniques en français. Puis pose-moi 2 questions pour vérifier que j'ai compris.
```

---

## Les règles qui évitent les catastrophes

- **Un commit par étape validée**, jamais deux étapes dans un commit.
- **Jamais de commit si un test échoue.**
- **Ne modifie pas `config.yaml` sans une ligne dans `DECISIONS.md`.** Toi seule le modifies.
- **Regarde toujours une carte.** Les tests peuvent passer et la carte être fausse.
- **Annule sans hésiter** : tout ce qui n'est pas dans un commit peut être jeté avec les commandes de `docs/GIT.md`, partie « Revenir en arrière ».
- **Aucune clé** dans un message ou un fichier suivi par Git.
- **Pendant une limite de session**, avance sur ce qui n'a pas besoin d'IA : téléchargements, lecture des fiches, rédaction du rapport.
- **Vérifie ce que le professeur autorise** pour l'aide au codage, et décris cette méthode dans le rapport.
