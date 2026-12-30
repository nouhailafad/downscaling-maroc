# DATASETS : télécharger les données

## 1. Ce qu'il faut

| Donnée | C'est quoi ? | Source | Fichiers | Taille chez toi |
|---|---|---|---|---|
| **ERA5** | Le climat passé, reconstitué à partir de mesures (réanalyse) | Google Earth Engine | 34 années × 2 variables = 68 | environ 400 Mo |
| **CMIP6, passé** | 8 modèles mondiaux, 1981–2014 | Pangeo, par Colab | 8 × 2 = 16 | |
| **CMIP6, futurs** | 2 scénarios × 4 périodes de 20 ans | Pangeo, par Colab | 16 par modèle | environ 0,9 Go au total |
| **CMIP6, 2015-2020** | Les années entre le passé et le premier futur. Pas une période étudiée | Pangeo, par Colab | 4 par modèle | environ 60 Mo |

**Rangement obligatoire** (les noms comptent : le code les cherche)

```text
donnees/brut/era5/era5_tasmax_1981.nc            … 2014
donnees/brut/era5/era5_pr_1981.nc                … 2014
donnees/brut/cmip6/IPSL-CM6A-LR_tasmax_historical_1981_2014.nc
donnees/brut/cmip6/IPSL-CM6A-LR_tasmax_ssp585_2081_2100.nc
donnees/brut/cmip6/manifeste_extraction.csv
```

**Les fichiers du premier notebook ne conviennent pas** : ils contiennent `tas` (température **moyenne**), de 1995 à 2014. Le projet utilise `tasmax` (température **maximale**) et la pluie, de 1981 à 2014.

---

## 2. ERA5 par Google Earth Engine

**Avant :** compte créé et `earthengine authenticate` fait (`SETUP.md`, partie 5).

**Essai, 1 minute**
```bash
python scripts/telecharger_era5_gee.py --essai
```
- [ ] La dernière ligne affiche `OK` : les valeurs de 10 lieux sont comparées à une autre copie d'ERA5. Si elle affiche `ÉCART`, arrête-toi : la grille ou les unités sont fausses.

**Téléchargement complet**
```bash
python scripts/telecharger_era5_gee.py
```
- [ ] Une ligne par année. Laisse le terminal ouvert et l'ordinateur allumé.
- [ ] Coupure ? Relance la **même** commande : elle saute ce qui est fait.
- [ ] À la fin : `python scripts/verifier_installation.py` affiche `ERA5 tasmax : 34 années sur 34`, et pareil pour `pr`.

*Ce que fait le script :* une demande par année ; Earth Engine renvoie 365 images empilées ; le script convertit les kelvins en °C et les mètres en mm, met le sud en bas, et enregistre.

### Plan de secours : Copernicus (CDS)

À utiliser si Earth Engine n'est pas validé après une demi-journée.

1. Connecte-toi sur [cds.climate.copernicus.eu](https://cds.climate.copernicus.eu) et accepte les licences des deux jeux : *ERA5 post-processed daily statistics on single levels* et *ERA5 hourly data on single levels*.
2. Mets ta clé dans `.env`, après `CDS_KEY=`.
3. Essaie une année, puis tout, **le soir** :
```bash
python scripts/telecharger_era5_cds.py --variable tasmax --annee 2014
python scripts/telecharger_era5_cds.py --variable tasmax
python scripts/telecharger_era5_cds.py --variable pr
```
La file d'attente peut être longue. **Ne mélange pas les deux sources pour une même variable.** Si tu changes de source, vide d'abord les fichiers de cette variable et note-le dans `DECISIONS.md`.

---

## 3. CMIP6 par Google Colab

**Pourquoi Colab ?** Les fichiers Pangeo sont découpés en blocs qui couvrent toute la planète. Pour lire le Maroc, il faut lire des blocs entiers : 60 à 90 Go au total. Dans Colab, ce transfert reste dans le cloud.

### 3.1 Préparer
- [ ] Dans Google Drive, crée le dossier `downscaling_maroc`.
- [ ] Mets dedans `notebooks/demande_extraction.json`.
- [ ] Ouvre [colab.research.google.com](https://colab.research.google.com), puis *Importer* → `notebooks/extraction_colab.ipynb`.

### 3.2 Essayer
- [ ] Lance les cellules des parties 1 à 4, dans l'ordre. Accepte l'accès à Drive.
- [ ] La partie 4 affiche 365 jours, une carte, et des températures de juillet raisonnables (environ 20 à 45 °C).

### 3.3 Extraire
- [ ] Lance la partie 5. L'ordre est : IPSL complet (10 fichiers), puis le passé des 7 autres (14 fichiers).
- [ ] Laisse l'onglet ouvert. Session coupée ? Relance toutes les cellules : la reprise est automatique.
- [ ] Un fichier en erreur n'arrête pas les autres. Relance la partie 5 pour réessayer.

### 3.4 Rapporter les fichiers
- [ ] Dès qu'IPSL est fini, télécharge le dossier Drive `cmip6` et copie son contenu (les `.nc` **et** `manifeste_extraction.csv`) dans `donnees/brut/cmip6/`.
- [ ] `python scripts/verifier_installation.py` → `CMIP6 IPSL-CM6A-LR : passé 2/2, futurs 8/16`. Les 8 autres viennent à la partie 3.6.
- [ ] Recommence quand les autres sont finis.

### 3.5 Les futurs des 7 autres modèles
Remplace dans Drive `demande_extraction.json` par `notebooks/demande_futurs.json`, **renommé** `demande_extraction.json` (56 fichiers), puis relance les cellules. Plus tard, l'agent Collecteur saura écrire lui-même cette demande.

### 3.6 Les périodes 2021-2040, 2061-2080 et 2015-2020
Les deux premiers carnets donnent 2041-2060 et 2081-2100. Un troisième donne le reste : 96 fichiers, environ 480 Mo.

- [ ] Ouvre `notebooks/periodes_colab.ipynb` dans Colab et lance les parties 1 à 6, dans l'ordre. Session coupée ? Relance tout : les fichiers déjà faits sont sautés.
- [ ] La dernière ligne affiche `PÉRIODES COMPLÈTES`. Télécharge `periodes_tasmax.zip` et `periodes_pr.zip`.
- [ ] Extrais les deux archives dans `donnees/brut/cmip6/`. Accepte de remplacer `manifeste_extraction.csv` : le nouveau contient aussi les anciennes lignes.
- [ ] `python scripts/verifier_installation.py` affiche `futurs 16/16` pour chaque modèle.

### Plan de secours : ESGF
Un fichier Pangeo manque ? Cherche-le dans l'archive officielle ESGF par `source_id`, `experiment_id`, `variable_id`, et `table_id = day`. Plus de 30 minutes sur un modèle ? **Change de modèle.**

---

## 4. En attendant : les données synthétiques

```bash
python scripts/generer_donnees_synthetiques.py
```
Elles ont les mêmes noms, unités et calendriers que les vraies, sur une petite zone (30,75 à 33,75° N, 9 à 6° O). Pour les utiliser dans un terminal :

```bash
$env:MODE_DONNEES="synthetiques"      # Windows PowerShell
export MODE_DONNEES=synthetiques      # macOS / Linux
```
Ferme le terminal pour revenir aux vraies données. **Ces valeurs sont inventées.** Seules les zones Casablanca-Settat et Marrakech-Haut Atlas y ont des points.

---

## 5. Contrôles avant de croire une donnée

| Contrôle | Attendu |
|---|---|
| Unité | Fichiers CMIP6 : `K` et `kg m-2 s-1`. Fichiers ERA5 du projet : `degC` et `mm/d` |
| Jours par an | 365 ou 366 ; toujours 365 pour INM-CM5-0, GFDL-ESM4 et NorESM2-MM |
| Juillet et janvier | Juillet plus chaud |
| Carte | Océan plus doux que l'intérieur en été |

## 6. Les 8 modèles candidats

| Modèle | Sensibilité climatique approx. | Remarque |
|---|---|---|
| IPSL-CM6A-LR | 4,6 °C, forte | Le plus léger : modèle du socle |
| INM-CM5-0 | 1,9 °C, faible | Calendrier sans 29 février |
| MIROC6 | 2,6 °C | |
| MRI-ESM2-0 | 3,1 °C | |
| GFDL-ESM4 | 2,7 °C | Calendrier sans 29 février |
| NorESM2-MM | 2,5 °C | Calendrier sans 29 février |
| MPI-ESM1-2-HR | 3,0 °C | L'institut change entre passé et futur : chercher par modèle |
| EC-Earth3 | 4,3 °C, forte | Le plus lourd |

**Citations obligatoires dans le rapport :** la mention Copernicus du `README.md`, et le programme CMIP6 avec le nom de chaque modèle utilisé.
