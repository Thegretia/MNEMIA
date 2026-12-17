# Archivage-Intelligent-des-m-moires-
Projet mené par les étudiants de master 1 SDIA 4 2026/2027 


## Structure du dépôt

Structure définie dans le dossier de conception, §14.1.

```
├── frontend/               # React + Vite + PWA
├── backend/
│   ├── api/                # routes FastAPI / REST, auth, rôles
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
