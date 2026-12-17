# Gestion et organisation du corpus MNEMIA

## 1. Présentation

Ce dossier contient les scripts permettant d'organiser, d'inventorier, de vérifier et d'exporter les documents constituant le corpus du projet MNEMIA.

Le corpus regroupe les documents destinés aux différentes étapes de traitement et d'analyse du système, notamment la détection et la reconnaissance optique de caractères (OCR).

L'objectif est de disposer d'un inventaire structuré et d'un manifeste unifié au format JSON.

## 2. Organisation de l'arborescence

La structure mise en place pour la gestion du corpus est la suivante :

```text
MNEMIA/
│
├── data/
│   ├── synthetic/
│   │   ├── raw/
│   │   └── processed/
│   │
│   ├── manifest.csv
│   ├── manifest_fusionne.csv
│   └── documents.json
│
├── data-contracts/
│   ├── schemas/
│   └── examples/
│
└── scripts/
    └── corpus/
        ├── inventaire.py
        ├── verifier_manifeste.py
        ├── fusionner_colonnes.py
        ├── build_documents_json.py
        └── README.md
```

### Description des dossiers et fichiers

- `data/synthetic/raw/` : emplacement des documents synthétiques avant traitement.
- `data/synthetic/processed/` : emplacement des documents synthétiques après traitement.
- `data/manifest.csv` : inventaire technique initial des documents.
- `data/manifest_fusionne.csv` : inventaire enrichi avec les métadonnées.
- `data/documents.json` : manifeste unifié exporté au format JSON.
- `data-contracts/schemas/` : emplacement prévu pour les schémas de validation des données.
- `data-contracts/examples/` : emplacement prévu pour les exemples de données conformes aux contrats.
- `scripts/corpus/` : regroupe les scripts de gestion du corpus.

**Remarque :** les documents réels contenant des informations personnelles ou confidentielles doivent être conservés dans des emplacements privés autorisés et ne doivent pas être ajoutés au dépôt Git.

## 3. Description des scripts

### 3.1. inventaire.py

Ce script parcourt récursivement un dossier afin d'identifier les fichiers pris en charge.

Il permet notamment de :
- détecter les fichiers PDF et images ;
- récupérer leur nom, leur extension et leur taille ;
- calculer leur empreinte SHA-256 ;
- identifier les fichiers vides, illisibles ou dupliqués ;
- générer un inventaire au format CSV.

**Exécution :**

```bash
python scripts/corpus/inventaire.py --entree test_corpus --sortie data/manifest.csv
```

### 3.2. verifier_manifeste.py

Ce script contrôle la cohérence de l'inventaire généré.

Il vérifie notamment :
- la présence et l'organisation des colonnes attendues ;
- la validité des métadonnées ;
- l'existence des fichiers référencés ;
- la cohérence des tailles et des empreintes SHA-256 ;
- les doublons et les anomalies détectées.

**Exécution :**

```bash
python scripts/corpus/verifier_manifeste.py --entree test_corpus --manifeste data/manifest.csv
```

### 3.3. fusionner_colonnes.py

Ce script permet de compléter un inventaire existant à partir d'un fichier CSV contenant des métadonnées supplémentaires.

Les champs enrichis sont :
- `source_kind` : origine réelle ou synthétique du document ;
- `document_type` : catégorie du document ;
- `split` : ensemble de données auquel le document appartient.

La fusion s'effectue à partir de l'identifiant `document_id`.

**Exécution :**

```bash
python scripts/corpus/fusionner_colonnes.py --manifeste data/manifest.csv --apport data/apport.csv --sortie data/manifest_fusionne.csv
```

### 3.4. build_documents_json.py

Ce script convertit l'inventaire CSV enrichi en un manifeste JSON.

Il effectue les correspondances entre les champs du CSV et ceux du format JSON attendu par le projet.

Il réalise notamment :
- la conversion des identifiants ;
- la normalisation des valeurs d'origine ;
- la conversion de `validation` en `val` ;
- la récupération du type et du chemin du document ;
- l'export du résultat dans `documents.json`.

**Exécution :**

```bash
python scripts/corpus/build_documents_json.py
```

Les chemins d'entrée et de sortie peuvent également être précisés :

```bash
python scripts/corpus/build_documents_json.py --entree data/manifest_fusionne.csv --sortie data/documents.json
```

## 4. Ordre d'exécution des scripts

Pour construire le manifeste du corpus, les scripts doivent être exécutés dans l'ordre suivant :

**Étape 1 : Inventorier les documents**

```bash
python scripts/corpus/inventaire.py --entree test_corpus --sortie data/manifest.csv
```

**Étape 2 : Compléter les métadonnées**

Préparer le fichier `data/apport.csv`, puis exécuter :

```bash
python scripts/corpus/fusionner_colonnes.py --manifeste data/manifest.csv --apport data/apport.csv --sortie data/manifest_fusionne.csv
```

**Étape 3 : Vérifier l'inventaire enrichi**

```bash
python scripts/corpus/verifier_manifeste.py --entree test_corpus --manifeste data/manifest_fusionne.csv
```

**Étape 4 : Générer le manifeste JSON**

```bash
python scripts/corpus/build_documents_json.py
```

À la fin de cette procédure, le fichier `data/documents.json` contient les informations exportées pour les documents du corpus.

## 5. Dépendances

Les scripts utilisent principalement les bibliothèques Python standard :

- `csv`
- `json`
- `hashlib`
- `argparse`
- `pathlib`

Le script d'inventaire utilise également **PyMuPDF** pour analyser les fichiers PDF et images.

Installation de la dépendance :

```bash
pip install pymupdf
```

## 6. État actuel et améliorations prévues

La chaîne d'inventaire, de fusion, de vérification et d'export JSON a été mise en place et testée sur un petit corpus de test.

Certaines correspondances du convertisseur JSON restent provisoires et devront être ajustées après validation définitive du contrat de données avec l'équipe.

Les améliorations prévues concernent notamment :
- la normalisation définitive des identifiants ;
- la gestion du chemin des images après traitement ;
- la détermination exacte du support documentaire ;
- l'intégration des métadonnées de capture photographique ;
- l'ajout de tests automatisés.

---

**Projet : MNEMIA — Gestion et structuration du corpus documentaire**