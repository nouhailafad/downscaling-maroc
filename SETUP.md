# SETUP : à faire à la main avant le premier prompt

Durée : 2 à 3 heures, dont beaucoup d'attente. Coche au fur et à mesure. **N'envoie aucun prompt à DeepAI avant la partie 8.**

Dans ce fichier, « terminal » veut dire **PowerShell** sur Windows, **Terminal** sur macOS ou Linux.

## 1. Installer les outils (20 min)

- [ ] **Python 3.12** : [python.org/downloads](https://www.python.org/downloads/). Sur Windows, coche « Add python.exe to PATH ». Prends bien une version 3.12, pas une plus récente : le projet a été testé avec elle.
- [ ] **Git** : [git-scm.com/downloads](https://git-scm.com/downloads), options par défaut.
- [ ] **Un éditeur**, par exemple VS Code.
- [ ] **DeepAI Code** : télécharge l'application sur [deepai.org](https://deepai.org), installe-la, connecte-toi.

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

- [ ] Décompresse le kit dans un dossier **simple**, sans accent ni espace, et **hors de OneDrive** : par exemple `C:\projets\downscaling-maroc`. La synchronisation OneDrive bloque les fichiers NetCDF.
- [ ] Ouvre un terminal dans ce dossier. La commande `dir` (Windows) ou `ls` doit montrer `config.yaml`.
- [ ] Garde ton ancien notebook **en dehors** de ce dossier. Sinon DeepAI risque de copier l'ancien code.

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
- [ ] Sur Mac : il faut une puce Apple (M1 ou plus récente) et macOS 15 ou plus récent pour ces versions. Avec un autre Mac, envoie l'erreur à l'assistant avant de continuer.

## 4. Tester le kit (10 min)

```bash
python -m pytest
```
- [ ] Résultat attendu : `35 passed`. Un avertissement (`warning`) n'est pas une erreur.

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
- [ ] **Gemini** : tu as déjà une clé, utilisée dans le notebook. Sinon, crée-la dans [Google AI Studio](https://aistudio.google.com). Écris-la dans `.env` après `GEMINI_API_KEY=`. Regarde aussi la page « Rate limits » d'AI Studio et note ta limite par jour dans `DECISIONS.md`.
- [ ] **Earth Engine** : va sur [earthengine.google.com](https://earthengine.google.com), crée un projet Cloud, déclare un usage **non commercial**, niveau *Community*. Écris l'identifiant du projet après `EARTHENGINE_PROJET=`.
- [ ] Connecte ton ordinateur à Earth Engine, une seule fois : `earthengine authenticate`
- [ ] **Copernicus (CDS)** : tu as déjà `CDS_KEY`. Écris-la aussi : c'est le plan de secours.

> **Règle absolue.** Une clé ne va jamais dans un prompt, dans une capture d'écran, dans un fichier autre que `.env`, ni sur GitHub. Si tu en publies une par erreur, supprime-la chez le fournisseur et crée-en une autre.

## 6. Lancer les téléchargements (30 min, puis attente)

Suis `DATASETS.md`. À la fin de cette partie :

- [ ] L'essai ERA5 affiche `OK` et le téléchargement complet tourne.
- [ ] Le notebook Colab a réussi l'essai de la cellule 4 et extrait IPSL-CM6A-LR.

Tu n'as **pas** besoin d'attendre la fin : les phases 1 et 2 se codent avec les fausses données.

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
git commit -m "etape 0 : kit de demarrage"
git remote add origin https://github.com/TON_NOM/downscaling-maroc.git
git push -u origin main
```
- [ ] Le code est visible sur GitHub. Chaque commande est expliquée dans `docs/GIT.md`.

## 8. Préparer les deux IA (15 min)

**DeepAI Code**
- [ ] Ouvre le dossier du projet (le dossier qui contient `AGENTS.md`).
- [ ] Repère le choix du modèle et le **mode Plan**. Pour les plans, prends un modèle fort si ta réserve du jour le permet ; pour coder, un modèle gratuit.
- [ ] Regarde les réglages d'autorisation : garde la validation des modifications.

**ChatGPT ou Claude** (l'assistant)
- [ ] Crée une conversation, ou mieux un **projet** nommé « Downscaling Maroc ».
- [ ] Colle le contenu du bloc de `docs/assistant/INSTRUCTIONS.md` : dans les instructions du projet, ou comme premier message.
- [ ] Ajoute ces fichiers : `PROJECT_SPEC.md`, `PHASES.md`, `RULES.md`, `DECISIONS.md`, `docs/ARCHITECTURE.md`. Si tu ne peux pas joindre de fichiers, colle `PROJECT_SPEC.md` et la partie de `PHASES.md` qui concerne la phase en cours.

## 9. Dernière vérification

```bash
python scripts/verifier_installation.py
```
- [ ] Aucune ligne `[ERREUR]`. Des lignes `[À FAIRE]` sont normales pour les données encore en téléchargement.

Tout est coché ? Ouvre `FIRST_PROMPT.md`.
