# Étape 7.2 : explorer, répondre, travailler hors ligne

> Phase 7 · 27 décembre 2026 · Fichiers : `src/interface/resultats.py`, `rapport.py`, `historique.py`, `suivi.py`, `src/agents/lanceur.py`, `src/llm/fournisseur.py`, `src/rapport/cartes_du_rapport.py`, `scripts/verifier_interface.py`, tests

## 1. En une minute

L'application est maintenant complète. Quand les agents ont fini, la page a trois onglets : lire le **rapport**, explorer les **résultats**, voir le **travail des agents**. On approuve, on demande une correction ou on refuse avec un bouton. Une page garde toutes les études. Et si Internet tombe en panne, les questions déjà posées marchent quand même.

## 2. Où on est dans le projet

```text
question ─► agents ─► brouillon ─► TOI ─┬─ approuver ─► PDF publié, avec ton nom
                         ▲              ├─ corriger ──► une seule fois
                         └──────────────┘
                                        └─ refuser ───► gardé, jamais publié
```

Ensuite : l'étape 7.3 provoque six pannes et montre comment le système réagit.

## 3. Les notions à connaître

### L'humain dans la boucle
- **C'est quoi ?** Le programme s'arrête et attend une décision humaine avant l'action importante.
- **Pourquoi ici ?** Un rapport sur le climat peut servir à décider. Un humain en prend la responsabilité, avec son nom.

### Lire sans recalculer
- **C'est quoi ?** La page montre des nombres déjà calculés et enregistrés.
- **Pourquoi ici ?** Si la page recalculait, elle pourrait afficher un autre nombre que le rapport.
- **Exemple.** Le fait F006 vaut +24 jours. Le PDF, l'aperçu et l'onglet « Résultats » lisent tous F006.

### Le cache comme sécurité
- **C'est quoi ?** Chaque réponse du modèle de langage est gardée dans un fichier. La même question relit ce fichier.
- **Pourquoi ici ?** Pendant une démonstration, le réseau peut manquer. Les questions déjà jouées marchent sans Internet.

### Le mode hors ligne
- **C'est quoi ?** Le programme n'a pas le droit d'appeler le réseau. Il utilise seulement les réponses gardées.
- **Et pour une question nouvelle ?** Les règles du programme remplacent le modèle de langage, et la page le dit. Les nombres sont les mêmes, car ils viennent toujours des calculs.

### L'empreinte
- **C'est quoi ?** Un code court calculé à partir du contenu du rapport. Si une virgule change, le code change.
- **Pourquoi ici ?** Avant de publier, le programme vérifie que le contenu est exactement celui que l'humain a lu.

## 4. Ce qui a été fait, fichier par fichier

### `src/interface/resultats.py`
Quatre choix : indicateur, région, période, scénario. À gauche la carte, à droite la valeur, le tableau des régions et les parts d'incertitude. L'indicateur demandé dans la question est choisi au départ.

```python
ds = cartes.champs_gardes(list(modeles), variable, choix)
```
Cette fonction **lit** la carte déjà calculée. Si elle n'existe pas, elle ne la calcule pas : la page l'explique.

### `src/interface/rapport.py`
L'aperçu et la réponse. L'aperçu utilise la fonction `contenu`, la même que le PDF.

```python
with st.form(f"reponse_{i}", border=False, enter_to_submit=False):
```
`enter_to_submit=False` : appuyer sur Entrée après avoir écrit son nom ne publie pas par accident.

### `src/interface/historique.py`
La liste des études : « À finir » d'abord, puis « Terminées ». Chaque question est un lien.

### `src/llm/fournisseur.py`
```python
class FournisseurHorsLigne:
    def completer(self, ...):
        raise HorsLigne("Mode hors ligne : aucune réponse gardée pour cette question")
```
Le client cherche d'abord dans le cache. S'il arrive jusqu'ici, la réponse n'existe pas. Il n'y a aucune ligne de code réseau dans cette classe : elle ne peut pas appeler Internet.

### `src/rapport/style.py`
Deux protections pour les dessins, car la page et les agents dessinent dans le même programme.

- **Un verrou** : matplotlib a des réglages communs, comme la police. Un seul dessin à la fois peut les changer.
- **`nouvelle_figure`** : après chaque affichage, Streamlit ferme toutes les figures créées avec `plt.subplots`, même celle qu'un agent est en train de dessiner. La carte sortait alors avec des axes trop petits et décalés. Une figure créée directement avec `Figure(...)` n'est pas dans la liste de `plt`, donc Streamlit ne peut pas la fermer.

## 5. Les bibliothèques

| Nom | Rôle |
|---|---|
| `st.tabs` | Les onglets |
| `st.form` | Envoyer le nom et le commentaire en un seul clic |
| `st.cache_data` | Garder une carte déjà dessinée |

## 6. Les tests

| Test | Ce qu'il empêche |
|---|---|
| Réseau coupé, 0 connexion essayée | Un faux mode hors ligne |
| Quatre clics sur « corriger », une seule correction | Des corrections en double |
| Refuser : aucun PDF publié, étude gardée | Un rapport publié malgré le refus |
| Approuver sans nom : refusé | Une validation anonyme |
| Chaque phrase du rapport est dans l'aperçu | Approuver un texte différent de celui qu'on a lu |
| Aucun calcul lancé par la page | Un nombre différent du rapport |
| Fermer toutes les figures pendant un dessin : image identique | Une carte abîmée dans le rapport |

## 7. Toutes les commandes de l'étape

| Commande | Ce qu'elle fait |
|---|---|
| `python -m streamlit run app.py` | Ouvre l'application |
| `python scripts/verifier_interface.py` | Tout le parcours, puis la même chose sans réseau |
| `python scripts/lancer.py "question" --hors-ligne` | Le mode hors ligne dans le terminal |
| `python scripts/verifier_etape.py 7.2` | Tous les contrôles de l'étape |

## 8. Ce qui n'est pas parfait

- Une seule correction est possible. C'est un choix : au-delà, il vaut mieux poser une meilleure question.
- Quatre indicateurs n'ont pas de carte. Leurs valeurs sont dans le tableau.
- L'aperçu a le même contenu que le PDF, mais pas la même mise en page.
- N'importe qui peut écrire n'importe quel nom : il n'y a pas de compte ni de mot de passe.

## 9. Questions qu'on peut te poser

**Que se passe-t-il si Internet tombe en panne pendant la démonstration ?**
Je choisis « Hors ligne ». Les réponses déjà gardées sont relues. Tous les calculs sont sur l'ordinateur.

**Et si je pose une question nouvelle hors ligne ?**
Les règles du programme font le travail et la page le dit. Les nombres restent justes.

**Peut-on publier un rapport sans humain ?**
Non. La publication demande deux choses : une approbation, et un contenu identique à celui qui a été lu.

**La correction peut-elle changer un nombre ?**
Non. Elle renvoie seulement au Rédacteur, qui reçoit les mêmes faits. Le code vérifie encore le texte.

**Que devient un rapport refusé ?**
Il reste dans l'historique avec son brouillon. Aucun PDF validé n'est créé.

## 10. Vérifie que tu as compris

1. Pourquoi la page ne recalcule-t-elle rien ?
2. À quoi sert le nom demandé pour approuver ?
3. Hors ligne, d'où viennent les réponses ?
4. Combien de corrections sont possibles ?
5. À quoi sert l'empreinte ?

---
**Réponses :** 1. Pour montrer exactement les nombres du rapport. 2. À savoir qui a validé. 3. Du cache, des fichiers sur l'ordinateur. 4. Une. 5. À vérifier que le contenu publié est celui qui a été lu.
