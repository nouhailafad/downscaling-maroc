# SETUP : installer le projet complet

Pour voir seulement la démonstration, les cinq commandes du `README.md` suffisent. Ce fichier est pour refaire les calculs avec les vraies données.

Durée : 2 à 3 heures, dont beaucoup d'attente. Coche au fur et à mesure.

Dans ce fichier, « terminal » veut dire **PowerShell** sur Windows, **Terminal** sur macOS ou Linux.

## 1. Installer les outils (20 min)

- [ ] **Python 3.12** : [python.org/downloads](https://www.python.org/downloads/). Sur Windows, coche « Add python.exe to PATH ». Prends bien une version 3.12, pas une plus récente : le projet a été testé avec elle.
- [ ] **Git** : [git-scm.com/downloads](https://git-scm.com/downloads), options par défaut.
- [ ] **Un éditeur**, par exemple VS Code.

Vérifie, dans un terminal ouvert **après** l'installation :

```bash
py -3.12 --version        # Windows
python3.12 --version      # macOS / Linux
git --version
```

Première utilisation de Git : donne ton nom et ton e-mail (ils apparaîtront sur tes commits).

```bash
git config --global user.name "Ton Nom"
git config --global user.email "ton.email@exemple.com"
```

## 2. Placer le projet (5 min)

- [ ] Place le projet dans un dossier **simple**, sans accent ni espace, et **hors de OneDrive** : par exemple `C:\projets\downscaling-maroc`. La synchronisation OneDrive bloque les fichiers NetCDF.
- [ ] Ouvre un terminal dans ce dossier. La commande `dir` (Windows) ou `ls` doit montrer `config.yaml`.

## 3. Créer l'environnement Python (15 min)

Un environnement virtuel est une boîte qui contient les bibliothèques du projet, sans toucher au reste de l'ordinateur.

**Windows**
```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```
Si PowerShell refuse l'activation, lance une fois : `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, puis recommence la 2ᵉ ligne.

**macOS / Linux**
```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

- [ ] La ligne du terminal commence par `(.venv)`. **Réactive l'environnement à chaque nouveau terminal.**
- [ ] Sur Mac : il faut une puce Apple (M1 ou plus récente) et macOS 15 ou plus récent pour ces versions. Avec un autre Mac, il faudra adapter les versions.

## 4. Tester l'installation (10 min)

```bash
python -m pytest
```
- [ ] Résultat attendu : `passed` à la fin, et aucun `failed`. Un avertissement (`warning`) n'est pas une erreur.

Fabrique ensuite les fausses données (environ 150 Mo) et lance un essai complet :

**Windows**
```powershell
python scripts/generer_donnees_synthetiques.py
$env:MODE_DONNEES="synthetiques"
python scripts/essai_rapide.py
Remove-Item Env:MODE_DONNEES
```
**macOS / Linux**
```bash
python scripts/generer_donnees_synthetiques.py
MODE_DONNEES=synthetiques python scripts/essai_rapide.py
```
- [ ] Un tableau s'affiche. Pour QDM : compétence proche de `0.78` et écart de signal `0.00`.
- [ ] L'image `executions/essai_rapide.png` existe. Ces valeurs sont **inventées** : elles servent à vérifier le code, jamais au rapport.

## 5. Les clés (30 min)

- [ ] Copie `.env.example` sous le nom `.env`.
```bash
copy .env.example .env      # Windows
cp .env.example .env        # macOS / Linux
```
- [ ] **Gemini** : crée une clé dans [Google AI Studio](https://aistudio.google.com). Puis lance `python scripts/cle.py ajouter` et colle-la : elle est essayée, puis gardée dans `.env`. Regarde aussi la page « Rate limits » d'AI Studio et note ta limite par jour dans `DECISIONS.md`.
- [ ] **Plusieurs clés Gemini**, facultatif : relance `python scripts/cle.py ajouter` pour chaque clé. Elles sont gardées sous les noms `GEMINI_API_KEY_2`, `GEMINI_API_KEY_3`... Crée chaque clé dans un projet Google différent : deux clés du même projet partagent la même limite. `python scripts/cle.py etat` montre l'état de chacune.
- [ ] **Earth Engine** : va sur [earthengine.google.com](https://earthengine.google.com), crée un projet Cloud, déclare un usage **non commercial**, niveau *Community*. Écris l'identifiant du projet après `EARTHENGINE_PROJET=`.
- [ ] Connecte ton ordinateur à Earth Engine, une seule fois : `earthengine authenticate`
- [ ] **Copernicus (CDS)** : facultatif, c'est le plan de secours pour ERA5. La clé va après `CDS_KEY=`.

> **Règle absolue.** Une clé ne va jamais dans un message, dans une capture d'écran, dans une archive envoyée à quelqu'un, dans un fichier autre que `.env`, ni sur GitHub. Si tu en publies une par erreur, supprime-la chez le fournisseur et crée-en une autre.

## 6. Lancer les téléchargements (30 min, puis attente)

Suis `DATASETS.md`. À la fin de cette partie :

- [ ] L'essai ERA5 affiche `OK` et le téléchargement complet tourne.
- [ ] Le notebook Colab a réussi l'essai de la cellule 4 et extrait IPSL-CM6A-LR.

Il n'est pas nécessaire d'attendre la fin : les tests et la démonstration marchent sans ces données.

## 7. Créer le dépôt GitHub (10 min)

1. Sur [github.com](https://github.com), crée un dépôt **privé**, nommé `downscaling-maroc`, **sans** README, sans licence, sans .gitignore.
2. Dans le terminal, à la racine du projet :

```bash
git init -b main
git add .
git status
```
- [ ] **Arrête-toi et lis la liste.** Elle ne doit contenir ni `.env`, ni fichier `.nc`, ni `.venv`. Si l'un d'eux apparaît, ne continue pas.

```bash
git commit -m "premier commit"
git remote add origin https://github.com/TON_NOM/downscaling-maroc.git
git push -u origin main
```
- [ ] Le code est visible sur GitHub. Chaque commande est expliquée dans `docs/GIT.md`.

## 8. Dernière vérification

```bash
python scripts/verifier_installation.py
python scripts/sonder.py
```
- [ ] Aucune ligne `[ERREUR]`. Une ligne `[À FAIRE]` signale seulement une donnée pas encore téléchargée.
- [ ] La sonde dit si la mémoire suffit et si BCSD (Python 3.9) fonctionne sur cet ordinateur.
