# Étape 5.3 : le PDF, l'approbation et le registre

> Phase 5 · 25 décembre 2026 · Fichiers : `src/rapport/pdf.py`, `cartes_du_rapport.py`, `src/agents/publication.py`, `registre.py`, `scripts/controler_pdf.py`

## 1. En une minute

C'est la première version complète : une question en français donne un **PDF** avec du texte, des cartes et des tableaux. Mais il n'est pas publié tout seul. Le système fait un **brouillon**, s'arrête, et attend qu'un **humain** l'approuve.

## 2. Où on est dans le projet

```text
texte relu ─► BROUILLON PDF ─► PAUSE HUMAINE ─┬─ approuver ─► PDF VALIDÉ ─► registre
                    ▲                         ├─ corriger ─► Rédacteur, une fois
                    └─────────────────────────┘
                                              └─ refuser ─► rien n'est publié ─► registre
```

## 3. Les notions à connaître

### Humain dans la boucle
Le système travaille seul, mais une personne prend la décision finale. Elle peut voir une phrase bizarre qu'aucun programme n'a remarquée.

### Statut d'un document
Le bandeau est **orange**, « BROUILLON, NON VALIDÉ », puis **vert**, « Validé le ... par ... ». Le statut est aussi en bas de chaque page.

### Empreinte
Un code court calculé à partir du contenu, comme une signature. Si un seul mot change, l'empreinte change. Le système compare celle du brouillon et celle du PDF final : l'humain valide **exactement** ce qui est publié.

### Registre
Un tableau avec une ligne par exécution terminée, même refusée : date, demande, modèles, décision, nom du relecteur.

## 4. Ce qu'il y a dans le PDF

| Partie | Qui l'écrit |
|---|---|
| Résumé, température, pluie, incertitude, méthode | L'agent Rédacteur, sans les nombres |
| Tous les nombres | Le code |
| Cartes et tableaux par zone | Le code |
| Notes des méthodes, limites, alertes, sources | Le code |
| Annexe : tous les faits | Le code |

## 5. Les années possibles

> **Depuis l'étape 9.1**, les données vont de 2021 à 2100 sans trou : 2030 et 2070 sont acceptées. Ce qui suit décrit l'étape 5.3.

| Années | Réponse |
|---|---|
| 1981-2014 | Le passé, qui sert de comparaison |
| 2015-2040 | **Pas de données** |
| 2041-2060 | Oui |
| 2061-2080 | **Pas de données** |
| 2081-2100 | Oui |

Si tu demandes 2030, le code refuse poliment et propose les bonnes périodes, sans appeler Gemini. Si tu demandes « 2030 et 2050 », il étudie 2041-2060 et écrit que 2030 manque.

« 2050 » veut dire **la moyenne de 2041 à 2060**, pas l'année 2050 exacte.

## 6. Ce qui a été fait

| Fonction | Rôle |
|---|---|
| `mise_en_page` | Fait le brouillon, avant la pause |
| `publier` | Fait le PDF validé, après l'accord |
| `creer_pdf` | La mise en page |
| `ecarts_du_pdf` | Relit le PDF et cherche ce qui manque |
| `dessiner` | Les cartes : la médiane des modèles en chaque point |
| `noter` | Ajoute une ligne au registre |

### Pourquoi le brouillon est fait avant la pause
À la reprise, LangGraph rejoue le nœud de pause depuis son début. S'il écrivait un fichier, il l'écrirait deux fois. Ce nœud n'écrit donc rien.

## 7. Les corrections du texte

- Le résumé donnait la chaleur en 2081-2100 et la pluie en 2041-2060. Il garde maintenant **une seule période**.
- Une question sur les canicules commence par les canicules.
- Le gardien refusait « sans dire lequel arrivera ». L'agent écrivait alors une phrase vide de sens. Cette tournure est maintenant permise.
- La zone n'est plus répétée dans chaque phrase quand il n'y en a qu'une.
- Dans l'annexe, chaque nombre a son signe : « −25 % (entre −43 et −6 %) ».

**Leçon :** un contrôle trop strict peut rendre un texte pire.

## 8. Les bibliothèques

| Bibliothèque | Rôle |
|---|---|
| `reportlab` | Fabriquer le PDF |
| `pypdf` | Le relire, pour le contrôler |

## 9. Les tests

| Test | Ce qu'il empêche |
|---|---|
| Aucune publication sans accord | Un rapport publié par erreur |
| Une phrase ajoutée après la lecture | Publier autre chose que ce que l'humain a lu |
| Un nombre changé dans le PDF | Un contrôle qui dit toujours oui |
| Six zones et caractères spéciaux | Un PDF qui plante |
| Registre ouvert dans Excel | Un plantage à la fin |

## 10. Toutes les commandes de l'étape

| Commande | Ce qu'elle fait |
|---|---|
| `python -m pip install pypdf==7.4.2` | Une fois |
| `python scripts/verifier_etape.py 5.3` | Tous les contrôles |
| `python scripts/lancer.py "ta question"` | Jusqu'au brouillon |
| `python scripts/lancer.py --reprendre derniere --decision approuver --par "Ton nom"` | Publie |
| `python scripts/lancer.py --reprendre derniere --decision corriger --commentaire "Plus simple"` | Une correction |
| `python scripts/lancer.py --reprendre derniere --decision refuser` | Ne publie rien |
| `python scripts/controler_pdf.py` | Compare le PDF aux calculs |

Les fichiers sont dans `executions/`, un dossier par exécution. Le registre est `executions/registre.csv`.

## 11. Ce qui n'est pas parfait

- Le nom du relecteur est écrit par la personne elle-même : le système ne vérifie pas son identité.
- Les cartes montrent seulement les six zones.
- L'intervalle ne compte pas encore l'effet de la méthode de correction. C'est l'étape 6.2.

## 12. Questions qu'on peut te poser

**Que se passe-t-il si l'humain ne répond pas ?**
Rien n'est publié. L'état est sauvegardé, et on peut répondre demain, même après avoir éteint l'ordinateur.

**Peut-on publier un texte différent du brouillon ?**
Non. Les empreintes seraient différentes, et le système refuserait.

**Pourquoi refuser 2030 au lieu de donner 2041-2060 ?**
Le lecteur croirait que ces nombres parlent de 2030.

## 13. Vérifie que tu as compris

1. Quelles sont les trois réponses possibles de l'humain ?
2. À quoi sert l'empreinte ?
3. Pourquoi 2030 est-il refusé ?
4. Qui écrit les nombres du PDF ?
5. Un rapport refusé est-il dans le registre ?

---
**Réponses :** 1. Approuver, corriger, refuser. 2. À vérifier que le contenu publié est celui que l'humain a lu. 3. Il n'y a pas de données entre 2015 et 2040. 4. Le code. 5. Oui, avec le statut « refuse ».
