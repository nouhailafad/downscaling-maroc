# Étape 9.2 : animations et transitions

> Phase 9 · 30 décembre 2026 · Fichiers : `src/interface/mouvement.py`, `src/interface/`, `app.py`, `tests/test_mouvement.py`

## 1. En une minute

La page garde le même dessin. On améliore seulement la façon dont elle passe d'un état à l'autre : une étape qui arrive, un nombre qui change, une page qui s'ouvre. Chaque animation montre un changement.

## 2. Les notions à connaître

### Transition et image clé
- **Transition.** Une propriété va doucement de l'ancienne valeur à la nouvelle. Exemple : la couleur d'un bouton sous la souris.
- **Image clé (`@keyframes`).** On écrit le point de départ, et le navigateur dessine le trajet. Exemple : un bloc qui monte de 14 pixels en apparaissant.

### Page redessinée
- **C'est quoi ?** Pendant une étude, Streamlit dessine la page de nouveau chaque seconde.
- **Le problème.** Une animation simple jouerait chaque seconde, et la page clignoterait.
- **La solution.** Le programme retient le nombre d'étapes déjà à l'écran. Seules les suivantes reçoivent la classe `neuf`, qui porte l'animation.

### Mouvement réduit
- **C'est quoi ?** Un réglage de Windows pour les personnes que les animations gênent.
- **Pourquoi ici ?** Si ce réglage est actif, la page n'a plus aucune animation.

## 3. Ce qui bouge

| Moment | Ce qu'on voit | Ce que ça explique |
|---|---|---|
| Lancer une étude | La Terre recule, la page monte | On quitte l'accueil |
| Une étape finit | Sa ligne entre, en orange puis en blanc | C'est elle qui vient de changer |
| Une étape travaille | Une lumière passe sous la ligne | Le programme n'est pas bloqué |
| Changer la période ou la région | Les chiffres roulent, les barres glissent | L'ancienne valeur et la nouvelle |
| Changer la carte | L'image se fond dans la suivante | La carte a changé |

## 4. Les choix

- **Les barres glissent seulement si l'axe est le même.** Si l'axe change de 0 à 30 vers 0 à 90, une barre peut reculer alors que la valeur monte. Dans ce cas, elles sont dessinées de nouveau.
- **Le nombre reste un vrai texte.** L'animation est dessinée par-dessus. On peut copier « +17 », et un lecteur d'écran le lit.
- **Seulement du CSS.** Pas de bibliothèque, pas d'Internet.

## 5. Vérifier

```
python -m pytest tests/test_mouvement.py -o addopts="" -q
```

## 6. Ce qui n'est pas parfait

- Quand on revient sur un onglet, ses petites entrées jouent une nouvelle fois : Streamlit reconstruit l'onglet.
- Les noms internes de Streamlit peuvent changer. La version est fixée dans `requirements.txt`.

## 7. Le jury peut demander

**Une animation peut-elle montrer un faux nombre ?** Pendant une demi-seconde, on voit le trajet entre deux nombres. Le nombre final vient du même fait que le rapport, et un test vérifie que le texte n'est pas modifié.

**Est-ce que cela ralentit l'étude ?** Non. Le navigateur dessine les animations, et aucun calcul ne les attend.
