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
# Backend (http://localhost:8000, doc interactive : /docs)
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m app.seed                 # comptes de démonstration (dev uniquement)
uvicorn app.main:app --reload --port 8000

# Frontend (http://localhost:5173, proxy /api vers :8000)
cd frontend
npm ci
npm run dev
```

Avancement : tâches 1 (Connexion) et 2 (Inscription, confirmation, compte en attente) livrées, ainsi que le cadre de navigation. Les autres écrans sont des emplacements réservés. Détails : [docs/livraison-taches-1-2.md](docs/livraison-taches-1-2.md) et [docs/api.md](docs/api.md).
