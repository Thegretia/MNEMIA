# Archivage-Intelligent-des-m-moires-
Projet mené par les étudiants de master 1 SDIA 4 2026/2027 


## Structure du dépôt

Structure définie dans le dossier de conception, §14.1.

```
├── frontend/               # React + Vite + PWA
├── backend/
│   ├── api/                # routes Flask / REST, auth, rôles
│   ├── domain/             # règles métier, statuts, permissions
│   ├── db/                 # PostgreSQL, migrations, repositories
│   ├── services/           # import, recherche, export, RAG
│   └── storage/            # abstraction du stockage privé
├── ai-service/
│   ├── classification/     # MobileNetV3 + GRU + fusion
│   ├── detection/          # YOLOv8n et repli documenté
│   ├── ocr/                # Tesseract / EasyOCR et prétraitement
│   └── pipeline/           # orchestration IA
├── data-contracts/         # JSON Schema, annotations, formats CSV
├── scripts/                # préparation, évaluation, export
├── tests/                  # unit, integration, API, e2e
├── docs/                   # architecture, API, guide, décisions
├── infra/                  # Docker, GitHub Actions
├── .env.example
├── docker-compose.yml
└── README.md
```

Les données réelles et les secrets ne doivent jamais être ajoutés au dépôt.

## Axe 1 : du dossier de PDF au catalogue

Le pipeline IA est dans `ai-service/axe1/` ; sa documentation complète est dans `ai-service/axe1/README.md`.

### Installation

Python 3.12 ou plus récent, Tesseract 5 avec le français, poppler. Sous Ubuntu ou Colab :

```bash
sudo apt-get install -y tesseract-ocr tesseract-ocr-fra poppler-utils
cd ai-service/axe1
python -m venv .venv && source .venv/bin/activate
pip install torch==2.14.1 torchvision==0.29.2 --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
```

Sous Windows (Git Bash), installer Tesseract avec le paquet de langue française, l'ajouter au `PATH`, puis remplacer `source .venv/bin/activate` par `source .venv/Scripts/activate`.

### Commande

Depuis `ai-service/axe1`, sur un clone neuf, sans données privées :

```bash
python -m integration_recette.jeu_demonstration --sortie demo/pdf --nombre 8
python -m integration_recette.pipeline --entree demo/pdf --sortie demo/sorties
```

La première commande génère 8 PDF synthétiques (mémoires et autres documents, numériques et scannés). La seconde écrit dans `demo/sorties` : `catalogue.csv`, `predictions.json`, `extraction.json`, `temps.json` et `erreurs.json`. Pour un dossier réel, remplacer `demo/pdf` par le dossier de PDF. Les poids utilisés sont ceux de la version publiée dans `modeles_publies/`, contrôlés par empreinte SHA-256.

### Résultats

Mesurés sur la validation du corpus synthétique (les mesures du test scellé seront ajoutées après son ouverture unique) :

| Objectif | Cible | Mesure | Effectif |
|---|---|---|---|
| O1 rappel « mémoire » | au moins 0,85 | 1,00 hors pli | 226 mémoires, 264 autres |
| O2 mAP@0,5 des quatre zones | au moins 0,40 | 0,974 (IC 0,926 à 1,0) | 45 couvertures |
| O3 champs exacts | au moins 55 % | 95,1 % (IC 91,6 à 98,2 %) | 45 mémoires, 225 champs |
| O5 temps CPU par page | moins de 30 s | 0,30 s | 98 documents |

Décisions et mesures : `docs/journal.md` et `ai-service/axe1/docs/journal_decisions.md`.
