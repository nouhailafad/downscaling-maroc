# FIRST_PROMPT : le tout premier message à DeepAI

**Avant :** `SETUP.md` est entièrement coché, et DeepAI Code est ouvert sur le dossier du projet.

## Message 1 : à copier dans DeepAI Code, en mode Plan

```text
Lis d'abord, dans cet ordre : AGENTS.md, RULES.md, PROJECT_SPEC.md, docs/ARCHITECTURE.md, PHASES.md (phase 1 seulement), PROGRESS.md.
Lis ensuite le code existant : config.yaml, src/, scripts/, tests/.

Contexte : ce dépôt contient un kit de démarrage déjà testé. Tu es le développeur. Je suis l'étudiante qui dirige le projet. Un autre assistant relit tes plans et tes résultats. On avance étape par étape.

Étape à préparer : 1.1, « Prise en main du kit et journal des traces ».

Ne modifie AUCUN fichier. Propose seulement un plan, avec :
1. Ce que tu as compris du projet, en 5 lignes maximum.
2. Les fichiers que tu créerais ou modifierais, et pourquoi.
3. Les fonctions publiques avec leurs signatures complètes (types, unités).
4. Les cas limites.
5. Les tests que tu écrirais.
6. Le plan de la fiche docs/learn/phase-1/etape-1.1.md.
7. Les incohérences que tu as trouvées entre les documents et le code, s'il y en a.
8. Tes questions ou tes hésitations.

Attends mon accord avant de coder.
```

## Message 2 : à envoyer ensuite à ChatGPT ou Claude

L'assistant a déjà reçu ses instructions (partie 8 de `SETUP.md`). Copie ce message et colle le plan à l'intérieur.

```text
Nous commençons le projet : phase 1, étape 1.1.
Voici le plan de DeepAI :

[COLLE ICI LE PLAN COMPLET DE DEEPAI]

Relis-le selon tes instructions (réponse de type A).
```

L'assistant doit te répondre avec **quatre parties** :
1. le verdict sur le plan ;
2. le message à copier dans DeepAI, qui contient les corrections et l'ordre de coder ;
3. les tests que **tu** lanceras quand DeepAI aura fini ;
4. ce que tu devras lui renvoyer.

S'il en manque une, écris-lui : « Il manque la partie [numéro] de la réponse de type A. »

## Ensuite

La suite du cycle est dans `WORKFLOW.md`, à partir du message 3.

**Si DeepAI commence à coder tout de suite**, annule ses modifications dans l'application et écris : « Stop. Aucun fichier ne doit être modifié. Je veux seulement le plan. »
