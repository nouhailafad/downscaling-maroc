---
name: planifier-etape
description: Préparer le plan d'une étape X.Y de PHASES.md sans modifier aucun fichier. À utiliser quand on demande un plan.
---

# Planifier une étape

**Aucun fichier n'est modifié pendant cette procédure.**

1. Lis `PROGRESS.md`, puis la fiche de l'étape dans `PHASES.md`, puis `RULES.md`. Pour un agent, lis aussi `docs/ARCHITECTURE.md` et ses prompts dans `src/llm/prompts/`.
2. Lis le code qui sera réutilisé. Cherche les fonctions existantes avant d'en proposer de nouvelles.
3. Si une étape précédente nécessaire n'est pas `validée` dans `PROGRESS.md`, dis-le et arrête-toi.
4. Réponds avec ces parties, en 60 lignes au plus :
   - **Compris** : le but, en 3 lignes.
   - **Fichiers** : créés, modifiés, et pourquoi.
   - **Fonctions** : signatures complètes, types, unités, erreurs levées.
   - **Déroulé** : l'algorithme en phrases courtes ou en pseudocode.
   - **Cas limites**.
   - **Tests** : nom, donnée, valeur attendue.
   - **Critères** : chaque critère de la fiche, et comment il sera vérifié.
   - **Fiche learn** : la liste des notions à expliquer.
   - **Doutes** : questions, et ta recommandation pour chacune.
5. Termine par : « J'attends ton accord avant de coder. »
