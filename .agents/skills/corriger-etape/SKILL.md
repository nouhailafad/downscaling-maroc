---
name: corriger-etape
description: Corriger un bug ou un test en échec dans une étape déjà codée. À utiliser quand l'assistant ou l'étudiante envoie une correction.
---

# Corriger

1. Reproduis le problème avec la commande donnée. Si tu n'y arrives pas, dis-le et arrête-toi.
2. Trouve la **cause**, pas seulement la ligne qui échoue. Écris-la en une phrase.
3. Ajoute un test qui échoue à cause du bug.
4. Corrige avec le plus petit changement possible. Ne change ni contrat, ni seuil, ni autre module.
5. Lance `python -m pytest` en entier.
6. Mets à jour la fiche `docs/learn` si l'explication a changé. Ajoute le problème dans sa partie « Erreurs rencontrées ».
7. Réponds : cause, changement, test ajouté, sortie de pytest, ce qui reste incertain.
