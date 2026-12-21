# Archivage-Intelligent-des-m-moires-
Projet mené par les étudiants de master 1 SDIA 4 2026/2027 


## Structure du dépôt

Structure définie dans le dossier de conception, §14.1.

```
├── frontend/               # React + Vite + PWA
├── backend/
│   ├── app/                # API FastAPI livrée (tâches 1 et 2) : routers, models, security
│   ├── tests/              # tests pytest de l'API (cd backend && pytest)
│   ├── api/                # (réservé) routes REST, auth, rôles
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

## Démarrage rapide

```bash
# Backend (http://localhost:8000, doc interactive : /docs) : voir backend/README.md
cp .env.example .env               # puis remplacer les valeurs CHANGE_ME
docker compose up --build -d       # PostgreSQL, Redis, API et worker d'import

# Frontend (http://localhost:5173, proxy /api vers :8000)
cd frontend
npm ci
npm run dev
```

Le frontend appelle les routes `/api/v1` du backend. Détails : [backend/README.md](backend/README.md), [frontend/README.md](frontend/README.md) et [docs/api.md](docs/api.md).
