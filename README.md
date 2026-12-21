# MNEMIA : archivage intelligent des mémoires

Plateforme d'archivage et de recherche des mémoires de l'ENSPD (Master 1 SDIA, 2026/2027).
Le personnel importe les mémoires en PDF, vérifie les fiches puis les publie. Étudiants et enseignants cherchent dans le catalogue et lisent les mémoires selon leurs droits.

Les données réelles et les secrets ne doivent jamais être ajoutés au dépôt (`.env`, PDF réels, bases de données).

## Structure du dépôt

```
├── frontend/               # axe 3 : application React + TypeScript + Vite + PWA
├── backend/                # axe 2 : API FastAPI (/api/v1), voir backend/README.md
│   ├── api/                # routes REST, dépendances, droits
│   ├── core/               # configuration (.env), sécurité, jetons
│   ├── db/                 # modèles SQLAlchemy, dépôts, seeder
│   ├── alembic/            # migrations PostgreSQL
│   ├── domain/             # statuts et règles métier
│   ├── schemas/            # formats d'entrée et de sortie de l'API
│   ├── services/           # comptes, import, recherche, chatbot, e-mails
│   ├── storage/            # stockage privé des PDF
│   ├── worker.py           # worker Celery (traitement des imports)
│   └── tests/              # tests pytest de l'API
├── ai-service/             # axe 1 : classification, détection, OCR, pipeline (en cours)
├── data-contracts/         # JSON Schema, annotations, formats CSV
├── scripts/                # outils (mesure de la recherche…)
├── tests/                  # tests de recette (qa-taches-17-18)
├── docs/                   # API, architecture, contrats, journal des décisions
├── infra/                  # Docker, GitHub Actions
├── .env.example            # modèle de configuration à copier en .env
├── docker-compose.yml      # PostgreSQL, Redis, API, worker
├── render.yaml             # mise en ligne de démonstration (Render + Neon)
└── requirements.txt        # toutes les dépendances Python du dépôt
```

## Prérequis

- Docker et Docker Compose (méthode conseillée pour le backend).
- Node.js 22 (ou 20.19 et plus) pour le frontend.
- Sans Docker : Python 3.12, PostgreSQL 17 avec pgvector, Redis 7, et Tesseract avec les langues `fra` et `eng`.

## Démarrage rapide

### 1. Backend (http://localhost:8000, documentation interactive : http://localhost:8000/docs)

```bash
cp .env.example .env            # puis remplacer toutes les valeurs CHANGE_ME
docker compose up --build -d    # PostgreSQL, Redis, API et worker d'import
docker compose logs -f api      # suivre le démarrage
```

L'API applique les migrations et crée le premier super administrateur (`SEED_SUPERADMIN_*` dans `.env`).

Sans Docker, depuis la racine du dépôt :

```bash
python -m venv .venv
source .venv/bin/activate                        # Windows : .venv\Scripts\activate
pip install -r backend/requirements-dev.txt
alembic -c backend/alembic.ini upgrade head
python -m backend.db.seed
uvicorn backend.api.main:app --reload --host 127.0.0.1 --port 8000
celery -A backend.worker:celery_app worker --loglevel=INFO   # dans un 2e terminal, Redis démarré
```

Redis doit tourner aussi pour se connecter : il sert à limiter les essais de connexion, d'inscription et d'import. Sans lui, l'API répond « service de limitation indisponible ». En développement seulement, `RATE_LIMIT_ENABLED=false` dans `.env` désactive cette limite.

Détails (variables, e-mails, chatbot, Redis, mise en ligne sur Render) : [backend/README.md](backend/README.md).

### 2. Frontend (http://localhost:5173)

```bash
cd frontend
npm ci
npm run dev
```

Vite renvoie `/api` vers `http://localhost:8000`. Pour viser un autre serveur : `VITE_API_TARGET=http://127.0.0.1:8017 npm run dev`.
Détails : [frontend/README.md](frontend/README.md).

## Tests

```bash
# Frontend
cd frontend
npm test              # tests (vitest)
npm run typecheck     # types TypeScript
npm run lint          # oxlint
npm run build         # version finale dans dist/

# Backend, depuis la racine du dépôt
pytest backend/tests -q
```

Les tests propres à PostgreSQL ne tournent que si `TEST_DATABASE_URL` est défini ; sinon ils sont ignorés.

## Avancement de l'application

| Écran | Adresse | État |
|---|---|---|
| Accueil, connexion, inscription, confirmation, compte en attente ou bloqué | `/`, `/connexion`, `/inscription`, `/confirmer-email`… | branché sur l'API |
| Mot de passe oublié, réinitialisation | `/forgot-password`, `/reinitialiser-mot-de-passe` | branché sur l'API |
| Cadre de navigation (menu, mobile et ordinateur) | tous les écrans connectés | livré |
| Catalogue | `/catalogue` | sur la branche `sandra-cadre-navigation-et-catalogue`, à intégrer |
| Recherche par page | `/recherche-par-page` | branché sur l'API |
| Fiche mémoire | `/memoires/:id` | branché sur l'API |
| Lecteur PDF | `/memoires/:id/lecture` | sur la branche `wambo-boutchin-marc-wilfried`, à intégrer |
| Mon profil | `/profil` | branché sur l'API |
| Mes encadrements | `/encadrements` | branché sur l'API |
| Import des mémoires | `/import` | branché sur l'API (Redis et worker nécessaires) |
| Gestion des mémoires, revue, modification | `/memoires`, `/revue/:id`, `/memoires/:id/modification` | branché sur l'API |
| Statistiques, comptes et rôles | `/statistiques`, `/comptes` | à faire |
| Référentiels, journal | `/references`, `/journal` | branché sur l'API |
| Sauvegardes et restauration | `/sauvegardes` | écran prêt, route serveur pas encore livrée |

L'API propose aussi un chatbot (`/api/v1/chat…`) et des notifications (`/api/v1/notifications`), qui n'ont pas encore d'écran.

## Travailler sur le dépôt

- Une branche par personne : `axeN/nom` (exemple : `axe3/frontend`), puis une pull request vers la branche de l'axe.
- Le frontend est en TypeScript : les nouveaux fichiers sont en `.tsx` ou `.ts`.
- Les décisions et problèmes rencontrés vont dans [docs/journal.md](docs/journal.md). Les routes sont décrites dans [docs/api.md](docs/api.md) et sur `/docs`.
