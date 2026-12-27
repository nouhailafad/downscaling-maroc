# Le design de la page

> Phase 7, ajout avant l'étape 8.1 · 27 décembre 2026 · Fichiers : `src/interface/`, `.streamlit/config.toml`, `static/`, `src/rapport/cartes_du_rapport.py`, `tests/test_interface.py`, `tests/test_figures_partagees.py`

## 1. En une minute

La page a une nouvelle apparence : un fond noir, la Terre vue de l'espace, une seule couleur. Les agents, les calculs et le PDF n'ont pas changé. Le rapport s'affiche sur une feuille blanche, comme le PDF, pour qu'on approuve ce qu'on voit.

## 2. Où on est dans le projet

Les étapes 7.1 et 7.2 ont construit les pages. Ici on change seulement la façon de les montrer.

```
Accueil ─► Étude en cours ─► Rapport | Résultats | Travail des agents ─► Études précédentes
```

La même barre est en haut de chaque page : « Nouvelle question » et « Études précédentes ».

## 3. Les notions à connaître

### Hiérarchie visuelle
- **C'est quoi ?** Le plus important est le plus grand. L'œil le trouve en premier.
- **Pourquoi ici ?** Dans « Résultats », la valeur choisie est énorme, l'explication est dessous, en plus petit.
- **Exemple.** « +17 jours », puis « entre +14 et +34 jours », puis « 5 modèles sur 5 ».

### Contraste
- **C'est quoi ?** Le rapport de luminosité entre le texte et le fond, de 1 à 21.
- **Pourquoi ici ?** Un vidéoprojecteur affaiblit les couleurs. Il faut au moins 4,5 ; nos textes sur noir dépassent 7.

### CSS
- **C'est quoi ?** Le langage qui décrit l'apparence d'une page web : tailles, couleurs, positions.
- **Pourquoi ici ?** Streamlit donne une apparence standard. `style.py` contient le CSS qui la remplace.

### Fichier statique
- **C'est quoi ?** Un fichier envoyé tel quel au navigateur : une image, une police.
- **Pourquoi ici ?** Ils sont dans `static/`. Rien n'est demandé à Internet pendant une démonstration.

## 4. Ce qui a été fait, fichier par fichier

### `src/interface/style.py`
Toutes les couleurs, tout le CSS et la barre du haut. Les autres fichiers n'écrivent aucune couleur.

```python
with st.container(horizontal=True, gap="medium", key="barre"):
```
Le mot `key="barre"` donne un nom au bloc. Dans la page, il devient la classe `st-key-barre`, et le CSS peut le viser.

### `src/interface/accueil.py`
La Terre, la question, trois exemples. Les six régions et les périodes viennent de `config.yaml` : si on les change, la page suit.

### `src/interface/rapport.py`
Le rapport est dans un bloc `feuille` : fond blanc, police STIX, couleur du PDF.

### `src/interface/resultats.py`
`intervalles` place les deux scénarios sur le même axe. La position se calcule en pourcentage :

```python
return f"{(v - debut) / etendue * 100:.1f}%"
```
Exemple : sur un axe de 0 à +50, la valeur +17 est à 34 % de la largeur. Le trait va du 10e au 90e centile. Si le zéro est dans le trait, les modèles ne sont pas d'accord sur le sens.

### `src/rapport/cartes_du_rapport.py`
Deux habillages pour la même carte : `PAPIER` pour le PDF, `ECRAN` pour la page. Les données et l'échelle sont les mêmes.

### `.streamlit/config.toml`
Le thème sombre et les polices.

## 5. Les bibliothèques

Aucune nouvelle.

| Nom | Rôle |
|---|---|
| `st.html` | Écrire du HTML et du CSS dans la page |
| `st.container(key=...)` | Donner un nom à un bloc, pour le viser en CSS |

## 6. Les tests

| Test | Ce qu'il empêche |
|---|---|
| Contraste de chaque couleur | Un texte illisible au vidéoprojecteur |
| Aucune adresse Internet dans le CSS, tous les fichiers présents | Une page cassée sans réseau |
| La police contient tous les accents et signes | Un caractère remplacé par un carré |
| La position de chaque point redonne la valeur du fait | Un graphique qui ne dit pas la même chose que le rapport |
| Les cartes du PDF sont identiques avant et après la carte de la page | Une carte noire dans le PDF |

## 7. Toutes les commandes

| Commande | Ce qu'elle fait |
|---|---|
| `python -m pytest` | Lance tous les tests |
| `python scripts/verifier_interface.py` | Démarre l'application et suit une vraie étude |
| `python -m streamlit run app.py` | Ouvre l'application dans le navigateur |

## 8. Les choix, et les autres possibilités

| Choix | Autre possibilité | Pourquoi |
|---|---|---|
| Garder Streamlit | Réécrire en JavaScript | Tout le reste marche et est testé |
| Rapport sur fond blanc | Rapport sur fond noir | On approuve ce qui sera publié |
| Image dans le dépôt | Image prise sur Internet | Démonstration sans réseau |

## 9. Erreurs rencontrées

| Symptôme | Cause | Solution |
|---|---|---|
| Le graphique des intervalles n'apparaissait pas | `st.html` retire les dessins SVG | Le dessiner avec des blocs HTML simples |
| Menu illisible au-dessus des glaces | Texte blanc sur une zone blanche | La Terre un peu plus bas, et un voile sombre en haut |

## 10. Ce qui n'est pas parfait

- Les classes CSS de Streamlit peuvent changer avec une nouvelle version. La version est fixée dans `requirements.txt`.
- Sur un téléphone, le nom du champ de question est coupé.

## 11. Le jury peut demander

**Pourquoi le rapport est-il en blanc dans une page noire ?** La personne approuve un document. Elle doit le voir comme il sera publié, avec la même police et les mêmes couleurs.

**La page peut-elle afficher un nombre différent du PDF ?** Non. Elle lit les mêmes faits et ne calcule rien. Un test relit les positions du graphique et retrouve les valeurs.

**Que se passe-t-il sans Internet ?** La page est identique : l'image et les polices viennent de l'ordinateur.

## 12. Vérifie que tu as compris

1. Pourquoi une seule couleur vive ?
2. Où sont les polices ?
3. Que veut dire un trait qui traverse le zéro ?
4. À quoi sert `key="barre"` ?
5. Le PDF a-t-il changé ?

---
**Réponses :** 1. Elle montre ce qui est choisi ou ce qui attend une réponse. 2. Dans `static/`. 3. Les simulations ne donnent pas toutes le même sens de changement. 4. À nommer un bloc pour changer son apparence. 5. Non, un test le vérifie.
