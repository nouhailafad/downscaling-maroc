# GIT : l'aide-mémoire

**Git** garde l'histoire de ton projet sur ton ordinateur. **GitHub** en garde une copie en ligne.

```text
 tes fichiers ──git add──► zone de préparation ──git commit──► histoire locale ──git push──► GitHub
```

| Commande | Ce qu'elle fait | Image |
|---|---|---|
| `git status` | Montre ce qui a changé | Regarder la table avant de ranger |
| `git diff` | Montre les lignes changées | Lire les modifications |
| `git add .` | Prépare tous les changements | Mettre dans le carton |
| `git commit -m "..."` | Enregistre une version, avec un message | Fermer le carton et l'étiqueter |
| `git push` | Envoie les versions sur GitHub | Envoyer le carton |
| `git log --oneline` | Liste les versions | Lire les étiquettes |

## Après chaque étape validée

```bash
git status
git add .
git status                                # relis : pas de .env, pas de .nc
git commit -m "etape 2.1 : controle qualite et manifeste"
git push
```

Format du message : `etape X.Y : titre court`, sans accent pour éviter les soucis de terminal.

## Revenir en arrière

| Situation | Commande |
|---|---|
| Voir ce qui a changé | `git diff` |
| Annuler un fichier non commité | `git restore chemin/du/fichier` |
| Annuler **tout** ce qui n'est pas commité | `git restore .` puis `git clean -nd` pour **voir** les nouveaux fichiers, puis `git clean -fd` pour les supprimer |
| Retirer un fichier du carton | `git restore --staged fichier` |
| Annuler un commit déjà envoyé | `git revert IDENTIFIANT` |

`git restore .` et `git clean -fd` effacent pour toujours. Les fichiers ignorés (`donnees/`, `.env`) ne sont pas touchés par `git clean -fd`. **N'ajoute jamais l'option `-x`** : elle supprimerait tes données et tes clés.

## Problèmes courants

| Message | Cause | Solution |
|---|---|---|
| `nothing to commit` | Rien n'a changé, ou déjà commité | Rien à faire |
| `rejected ... fetch first` | GitHub a une version que tu n'as pas | `git pull --rebase`, puis `git push` |
| `file exceeds 100 MB` | Un gros fichier est dans un commit | Ne force pas : retire le fichier du commit avant d'envoyer |
| Une clé a été envoyée | | **Supprime la clé chez le fournisseur d'abord**, puis crée-en une autre |
