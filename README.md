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
├── ai-service/             # axe 1 : classification, détection, OCR, pipeline (voir ai-service/axe1/README.md)
├── data-contracts/         # JSON Schema, annotations, formats CSV
├── scripts/                # outils (mesure de la recherche…)
├── tests/                  # tests de recette (qa-taches-17-18, seul dossier QA conservé)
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

La première commande génère 8 PDF synthétiques (mémoires et autres documents, numériques et scannés). La seconde écrit dans `demo/sorties` : `catalogue.csv`, `predictions.json`, `extraction.json`, `temps.json` et `erreurs.json`. Pour un dossier réel, remplacer `demo/pdf` par le dossier de PDF. Les poids utilisés sont ceux de la version publiée dans `modeles_publies/`, contrôlés par empreinte SHA-256. Ces poids (17 Mo pour MobileNetV3) sont les derniers gros binaires du dépôt : tout nouveau fichier de plus de 2 Mo doit passer par une Release GitHub (empreinte SHA-256 versionnée) ou Git LFS, et les notebooks se commitent sans sorties. La CI `repo-hygiene` le vérifie (`scripts/check_repo_hygiene.py`).

### Résultats

Mesurés sur la validation du corpus synthétique (les mesures du test scellé seront ajoutées après son ouverture unique) :

| Objectif | Cible | Mesure | Effectif |
|---|---|---|---|
| O1 rappel « mémoire » | au moins 0,85 | 1,00 hors pli | 226 mémoires, 264 autres |
| O2 mAP@0,5 des quatre zones | au moins 0,40 | 0,974 (IC 0,926 à 1,0) | 45 couvertures |
| O3 champs exacts | au moins 55 % | 95,1 % (IC 91,6 à 98,2 %) | 45 mémoires, 225 champs |
| O5 temps CPU par page | moins de 30 s | 0,38 s | 98 documents |

Ces mesures sont celles de la version par défaut, v1.0.0, sur du synthétique. Pour de vrais mémoires, `--version v1.1.0` active les règles des vraies couvertures ; sa performance réelle reste à mesurer (`ai-service/axe1/docs/pipeline_vrais_memoires.md`). Tâches faites et restantes : `ai-service/axe1/docs/recensement_taches.md`.

Décisions et mesures : `docs/journal.md` et `ai-service/axe1/docs/journal_decisions.md`.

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
| Catalogue (recherche par mots et par page) | `/catalogue`, `/catalogue?mode=page` | branché sur l'API (la recherche par mots demande PostgreSQL) |
| Recherche par page | `/recherche-par-page` (renvoie vers le catalogue) | branché sur l'API |
| Fiche mémoire | `/memoires/:id` | branché sur l'API |
| Lecteur PDF | `/memoires/:id/lecture` | branché sur l'API |
| Mon profil | `/profil` | branché sur l'API |
| Mes encadrements | `/encadrements` | branché sur l'API |
| Import des mémoires | `/import` | branché sur l'API (Redis et worker nécessaires) |
| Gestion des mémoires, revue, modification | `/memoires`, `/revue/:id`, `/memoires/:id/modification` | branché sur l'API |
| Statistiques | `/statistiques` | branché sur l'API (`/stats/overview`) |
| Comptes et rôles | `/comptes` | liste et filtres branchés sur l'API (`/admin/users`) ; validation, refus et changement de rôle pas encore reliés à l'écran |
| Assistant IA | `/assistant` | écran prêt, pas encore relié au chatbot de l'API |
| Référentiels, journal | `/references`, `/journal` | branché sur l'API |
| Sauvegardes et restauration | `/sauvegardes` | écran prêt, route serveur pas encore livrée |

Les notifications de l'API (`/api/v1/notifications`) n'ont pas encore d'écran. `npm run dev:demo` (dans `frontend/`) parcourt toute l'application sans backend, avec des données fictives.

## Travailler sur le dépôt

- Une branche par personne : `axeN/nom` (exemple : `axe3/frontend`), puis une pull request vers la branche de l'axe.
- Le frontend est en TypeScript : les nouveaux fichiers sont en `.tsx` ou `.ts`.
- Les décisions et problèmes rencontrés vont dans [docs/journal.md](docs/journal.md). Les routes sont décrites dans [docs/api.md](docs/api.md) et sur `/docs`.
