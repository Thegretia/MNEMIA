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
└── ai-service/axe1/
    ├── sous_axe_1_1_corpus/manifeste/
    │   ├── inventaire.py
    │   ├── verifier_manifeste.py
    │   ├── fusionner_colonnes.py
    │   ├── construire_documents_json.py
    │   ├── enrichir_manifeste.py
    │   └── preparer_apport_labels.py
    ├── tests/fixtures/manifeste/      (documents factices et manifeste d'exemple)
    └── docs/1_1_corpus/manifeste.md   (ce document)
```

### Description des dossiers et fichiers

- `data/synthetic/raw/` : emplacement des documents synthétiques avant traitement.
- `data/synthetic/processed/` : emplacement des documents synthétiques après traitement.
- `data/manifest.csv` : inventaire technique initial des documents.
- `data/manifest_fusionne.csv` : inventaire enrichi avec les métadonnées.
- `data/documents.json` : manifeste unifié exporté au format JSON.
- `data-contracts/schemas/` : emplacement prévu pour les schémas de validation des données.
- `data-contracts/examples/` : emplacement prévu pour les exemples de données conformes aux contrats.
- `ai-service/axe1/sous_axe_1_1_corpus/manifeste/` : regroupe les scripts de gestion du corpus.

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
python ai-service/axe1/sous_axe_1_1_corpus/manifeste/inventaire.py --entree ai-service/axe1/tests/fixtures/corpus_factice --sortie data/manifest.csv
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
python ai-service/axe1/sous_axe_1_1_corpus/manifeste/verifier_manifeste.py --entree ai-service/axe1/tests/fixtures/corpus_factice --manifeste data/manifest.csv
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
python ai-service/axe1/sous_axe_1_1_corpus/manifeste/fusionner_colonnes.py --manifeste data/manifest.csv --apport data/apport.csv --sortie data/manifest_fusionne.csv
```

### 3.4. construire_documents_json.py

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
python ai-service/axe1/sous_axe_1_1_corpus/manifeste/construire_documents_json.py
```

Les chemins d'entrée et de sortie peuvent également être précisés :

```bash
python ai-service/axe1/sous_axe_1_1_corpus/manifeste/construire_documents_json.py --entree data/manifest_fusionne.csv --sortie data/documents.json
```

## 4. Ordre d'exécution des scripts

Pour construire le manifeste du corpus, les scripts doivent être exécutés dans l'ordre suivant :

**Étape 1 : Inventorier les documents**

```bash
python ai-service/axe1/sous_axe_1_1_corpus/manifeste/inventaire.py --entree ai-service/axe1/tests/fixtures/corpus_factice --sortie data/manifest.csv
```

**Étape 2 : Compléter les métadonnées**

Préparer le fichier `data/apport.csv`, puis exécuter :

```bash
python ai-service/axe1/sous_axe_1_1_corpus/manifeste/fusionner_colonnes.py --manifeste data/manifest.csv --apport data/apport.csv --sortie data/manifest_fusionne.csv
```

**Étape 3 : Vérifier l'inventaire enrichi**

```bash
python ai-service/axe1/sous_axe_1_1_corpus/manifeste/verifier_manifeste.py --entree ai-service/axe1/tests/fixtures/corpus_factice --manifeste data/manifest_fusionne.csv
```

**Étape 4 : Générer le manifeste JSON**

```bash
python ai-service/axe1/sous_axe_1_1_corpus/manifeste/construire_documents_json.py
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

**Projet : MNEMIA : Gestion et structuration du corpus documentaire**

## 7. Règles du manifeste et des identifiants

> Section reprise de l'ancien `scripts/manifeste/README.md` (fusion des deux README du manifeste).

### Installation et utilisation
    # depuis ai-service/axe1/sous_axe_1_1_corpus/manifeste
    pip install -r ../../requirements.txt
    python inventaire.py --entree ../../tests/fixtures/manifeste/donnees_test --sortie manifest.csv --registre registre_identifiants.json
    python verifier_manifeste.py --entree ../../tests/fixtures/manifeste/donnees_test --manifeste manifest.csv

Pour d'autres documents, changer --entree et --sortie.
Attention : relancer l'inventaire remplace le CSV, y compris les colonnes
remplies à la main.

### Règle du document_id
- Identifiant de la chaîne, `MNM-XXXXXX` (mise à jour du 18/12, voir `regles_identifiants.md`) :
  document synthétique : lu dans le nom du fichier ; document réel : registre privé
  (`--registre <privé>/registre_identifiants.json`), d'après le SHA-256 du contenu (`MNM-400001` et suivants).
- Le nom et le dossier d'un fichier réel ne changent pas son identifiant.
- Aucun nom de personne dans l'identifiant.

### Doublons
Des copies exactes ont le même document_id. Chaque copie garde sa ligne,
avec l'anomalie `doublon`. Rien n'est supprimé.

### Nommage
- Les scripts ne renomment pas les PDF d'origine.
- Les fichiers dérivés portent le document_id, avec `_p1`, `_p2`...
  s'il y a plusieurs pages.

### Colonnes
document_id, nom_fichier, chemin_relatif (avec `/`), taille_octets, sha256,
etat_lecture, source_kind, document_type, split, anomalie.

- etat_lecture : ok, illisible, protege, inaccessible
- source_kind : real, synthetic ou vide
- document_type : memoire, autre, incertain ou vide
- split : vide tant que l'équipe ne l'a pas décidé (valeur non contrôlée)
- anomalie (séparées par `;`) : doublon, pdf_corrompu, pdf_protege,
  pdf_repare, fichier_vide, acces_impossible

### Limites
- Un PDF modifié, réenregistré ou rescanné reçoit un nouvel identifiant.
- Deux copies exactes ne peuvent pas être distinguées par l'identifiant.
- L'identifiant est une empreinte raccourcie : une collision est très
  improbable et le script de vérification la signale.

### Confidentialité
Ne pas publier les vrais PDF ni le manifeste réel : les noms de fichiers
peuvent contenir des noms de personnes.

### Mise à jour : images et splits
- Le manifeste inventorie les PDF et les images (.jpg, .jpeg, .png).
- Nouvelle anomalie : image_corrompue.
- split : train, validation, test ou vide. Des copies exactes (même
  document_id) doivent avoir le même split : la vérification signale
  sinon une fuite possible.
- Les fichiers vides (fichier_vide) sont gardés au manifeste pour la
  traçabilité mais ne doivent pas être utilisés ni répartis dans les splits.

### Ajouter les colonnes de l'équipe
Ne pas relancer l'inventaire sur un manifeste déjà rempli : il écraserait les
valeurs. Utiliser `fusionner_colonnes.py` avec un CSV `apport.csv` (colonne
document_id et colonnes source_kind, document_type et/ou split), puis relancer
`verifier_manifeste.py`.
