# Backend MNEMIA — FastAPI + PostgreSQL

Ce dossier contient le socle backend de la plateforme d’archivage des mémoires. Les modèles SQLAlchemy décrivent les relations métier, Alembic conserve l’historique des changements et le seeder crée les rôles de référence ainsi que le premier super administrateur.

## Architecture et responsabilités

```text
frontend React / Vite
        │ API REST, JSON, cookie de session
        ▼
FastAPI (Uvicorn)
   ├── PostgreSQL + pgvector : comptes, rôles, catalogue, états, audit
   ├── stockage privé       : PDF et images, référencés par storage_key
   └── Redis → worker Celery : transport asynchrone, tâches IA à raccorder
```

Le worker Celery est un processus distinct de l’API. Le socle fournit l’application Celery, Redis et une tâche de diagnostic. Les traitements d’import/OCR/IA et la mise à jour de `ProcessingJob` restent à raccorder par leurs lots respectifs : publier une tâche ne crée ni ne publie un mémoire. PostgreSQL conserve l’état métier durable ; les résultats Celery sont temporaires. Les embeddings sont séparés des passages et stockent leur nom de modèle et leur dimension. L’index vectoriel spécialisé sera ajouté après le choix du modèle d’embedding.

## Organisation des dossiers : où travailler

Voici la carte du code backend. Les modules Python sont rangés dans le paquet `backend/`. Les fichiers de configuration propres au backend (Dockerfile, Alembic et dépendances) sont à la racine de ce dossier; `docker-compose.yml` et `.env.example` se trouvent à la racine du dépôt.

```text
backend/
├── alembic/                 # Historique des migrations de base de données
│   └── versions/            # Une migration versionnée par changement de schéma
├── api/                     # Application HTTP FastAPI
│   └── routers/             # Routes regroupées par domaine/fonctionnalité
├── core/                    # Configuration, sécurité et éléments transversaux
├── db/                      # Connexion SQLAlchemy, modèles, seeder, export SQL
│   └── models/              # Tables et relations ORM
├── domain/                  # Vocabulaire métier partagé (énumérations, règles pures)
├── schemas/                 # Contrats JSON d’entrée et de sortie (Pydantic)
├── services/                # Cas d’usage et règles métier réutilisables
├── storage/                 # Adaptateurs de stockage de fichiers à implémenter
├── tasks/                   # Points d'entrée des tâches Celery
├── celery_app.py            # Application partagée producteurs / worker
├── worker_check.py          # Diagnostic réel via Redis et le worker
└── tests/                   # Tests du backend et de ses migrations
```

### Contenu des dossiers

| Dossier | Ce qu’on y met | Fichiers déjà présents / consigne |
|---|---|---|
| `api/` | Adaptation HTTP : paramètres, dépendances, codes de réponse et liaison des routes. | `main.py` crée l’application, installe les middlewares et enregistre les routeurs. `dependencies.py` contient la résolution de l’utilisateur connecté et les contrôles de rôle; la session SQLAlchemy est fournie par `db/session.py`. |
| `api/routers/` | Endpoints regroupés par fonctionnalité; un fichier par domaine lorsque le nombre de routes augmente. | `auth.py`, `admin.py` et `health.py`. Les routes devraient rester courtes et déléguer les règles métier aux services. Enregistrer tout nouveau routeur dans `api/main.py`. |
| `core/` | Configuration globale et mécanismes transversaux qui ne dépendent pas d’un domaine particulier. | `config.py` lit `.env` et les variables d’environnement; `security.py` gère le hachage des mots de passe et les jetons. N’y placer ni routes ni modèles métier. |
| `db/` | Tout ce qui concerne la persistance et les outils de base de données. | `base.py` définit la base ORM, les UUID et les horodatages; `session.py` crée les moteurs et sessions; `seed.py` initialise les rôles et le super administrateur; `export_schema.py` génère le snapshot SQL; `schema.sql` est le résultat généré, à ne pas modifier à la main. |
| `db/models/` | Classes SQLAlchemy, colonnes, contraintes et relations persistées en base. | `identity.py` pour comptes/rôles, `catalog.py` pour mémoires/personnes/passages, `ingestion.py` pour documents/imports/traitements, `assistant.py` pour conversations, `audit.py` pour audit/notifications. Enregistrer chaque nouveau module modèle dans `models/__init__.py`. |
| `domain/` | Types et règles métier indépendants de FastAPI et de SQLAlchemy. | `enums.py` définit les statuts et catégories partagés. Ajouter ici les règles pures qui n’ont pas besoin d’accéder à la base ou au réseau. |
| `schemas/` | Modèles Pydantic utilisés pour valider les requêtes et façonner les réponses JSON. | `auth.py` contient les contrats d’authentification et de lecture utilisateur. Créer ou compléter un schéma plutôt que de renvoyer directement un objet SQLAlchemy. |
| `services/` | Cas d’usage : orchestration des règles, contrôles métier et opérations réutilisables par plusieurs routes. | `roles.py` calcule les rôles effectifs par héritage. Les opérations catalogue, import et traitement IA pourront être ajoutées dans des modules dédiés ici. |
| `storage/` | Code d’accès aux fichiers : interface de stockage et implémentations locale ou distante. | Le dossier est actuellement un emplacement réservé. Les fichiers PDF ne doivent pas être ajoutés au dépôt : le chemin de données est piloté par `STORAGE_ROOT` (par défaut `backend/var/documents`, volume Docker `document-files`). |
| `alembic/` | Outil et historique des évolutions du schéma PostgreSQL. | `env.py` configure Alembic; `versions/` contient les migrations appliquées et à appliquer. Ne pas réécrire une migration déjà partagée. |
| `tests/` | Tests unitaires et d’intégration du backend. | `conftest.py` prépare la base temporaire et le client API; les fichiers `test_*.py` couvrent une fonctionnalité. Ajouter les tests près du sujet testé. |

### Fichiers de lancement et de configuration

- `requirements.txt` : dépendances d’exécution de l’API; `requirements-dev.txt` ajoute les dépendances de test.
- `Dockerfile` et `entrypoint.sh` : construction et démarrage du conteneur API; l’entrypoint applique les migrations puis lance le seeder avant Uvicorn.
- `alembic.ini` : configuration Alembic utilisée par les commandes de migration.
- `.dockerignore` et `.gitignore` : fichiers exclus de l’image Docker et du contrôle de version.
- `README.md` : guide de travail et de lancement.
- `__init__.py` : marque `backend` comme paquet Python importable.

Les dossiers `.venv/`, `__pycache__/` et `.pytest_cache/` peuvent apparaître après l’installation ou l’exécution locale; ils sont générés automatiquement et ne contiennent pas le code métier.

### Parcours conseillé pour une nouvelle fonctionnalité

| Travail | Dossiers à modifier dans l’ordre |
|---|---|
| Ajouter un endpoint | `schemas/` pour valider l’entrée et la sortie → `services/` pour le cas d’usage → `api/routers/` pour l’endpoint → `tests/` pour ses scénarios. |
| Ajouter ou modifier des données persistées | `db/models/` et `db/models/__init__.py` → nouvelle migration dans `alembic/versions/` → tests → régénération de `db/schema.sql`. |
| Modifier un rôle ou un contrôle d’accès | `domain/` si un nouveau type métier est requis → `services/roles.py` ou `api/dependencies.py` → route concernée → tests. |
| Ajouter le stockage ou le traitement d’un document | Modèle d’état dans `db/models/ingestion.py` → adaptateur de fichier dans `storage/` → orchestration dans `services/` → endpoints et schémas → tests. Le traitement OCR/IA reste un worker séparé à raccorder via Redis/Celery. |

Pour un changement de base, les modèles décrivent l’état courant, mais **la migration Alembic est le mécanisme qui applique ce changement**. Il faut générer et relire une nouvelle migration; ne pas utiliser `Base.metadata.create_all()` dans l’application ni modifier `schema.sql` manuellement.

## Modèle de données

| Classes / tables | Utilité et relations principales |
|---|---|
| `User`, `Role`, `UserRole` | Comptes et attribution plusieurs-à-plusieurs; `Role.parent_role` représente l’héritage. |
| `Program` | Filières/référentiels; relié aux mémoires. |
| `Person`, `Memory`, `MemoryParticipant` | Mémoires et plusieurs auteurs/encadrants ordonnés, sans les confondre avec les comptes applicatifs. |
| `DocumentSource`, `ImportBatch` | PDF/images en stockage privé; empreinte SHA-256, taille, type, mémoire liée ou fichier temporaire; suivi d’un import unitaire ou par lot. |
| `ProcessingJob`, `ExtractionResult` | État Celery/idempotence et propositions d’extraction brutes et normalisées. |
| `IndexedPassage`, `PassageEmbedding` | Passage textuel et page source; plusieurs versions de vecteurs peuvent coexister par modèle. |
| `ChatSession`, `ChatMessage` | Historique de conversation lié à l’utilisateur et au mémoire; pages sources et note de réponse. |
| `AuditLog`, `Notification` | Journal d’actions sensibles et notifications par utilisateur. |

Les états de traitement, de revue, de publication et de confidentialité sont séparés. Une extraction ne peut donc pas rendre un mémoire visible à elle seule. Des contraintes protègent aussi les règles de publication, la date d’embargo, la taille maximale de 50 MiB et les valeurs de notation.

### Rôles initiaux et héritage

- `student` et `teacher` : rôles de consultation propres à chaque profil.
- `admin_staff` : import, revue, publication et archivage.
- `administrator` hérite de `admin_staff`.
- `super_admin` hérite de `administrator`.

Un utilisateur peut cumuler plusieurs rôles. L’héritage est parcouru par le service d’autorisations; chaque route protégée le vérifie côté serveur. Le seeder ne remet pas à zéro le mot de passe ou l’état d’un compte existant.

## Prérequis

- Python 3.12 (ou une version compatible avec les dépendances épinglées).
- PostgreSQL 16 ou 17 avec l’extension serveur **pgvector** installée.
- Docker Compose v2 pour le lancement conteneurisé.
- Redis 7 pour le broker Celery et les résultats temporaires; le service et le worker sont fournis dans Compose.

Le dépôt fournit deux modes de lancement. Docker Compose est le moyen le plus reproductible, notamment parce que son image PostgreSQL contient pgvector. Le mode local peut utiliser ton serveur PostgreSQL Desktop sur Ubuntu.

## Configuration locale avec PostgreSQL Desktop

Depuis la racine du dépôt :

```bash
cp .env.example .env
```

Modifie `.env` : choisis un mot de passe PostgreSQL, un mot de passe super admin unique d’au moins 16 caractères et une clé JWT aléatoire. Pour générer cette clé :

```bash
python3 -c 'import secrets; print(secrets.token_urlsafe(48))'
```

Dans `.env`, définis l’URL du serveur Desktop, par exemple :

```dotenv
DATABASE_URL=postgresql+psycopg://mnemia:TON_MOT_DE_PASSE@127.0.0.1:5432/mnemia
```

Si ton mot de passe contient des caractères réservés dans une URL (`@`, `/`, `:` ou `%`), encode-les au format URL. Docker Compose transmet les paramètres PostgreSQL séparément et construit l’URL de connexion sans cette contrainte.

Démarre l’instance dans ton application PostgreSQL Desktop. Si tu utilises le service PostgreSQL installé avec Ubuntu, tu peux le démarrer ainsi. Vérifie ensuite le port :

```bash
sudo systemctl start postgresql
pg_isready -h 127.0.0.1 -p 5432
```

Crée le rôle et la base (adapte la version du serveur si besoin) :

```bash
sudo -u postgres psql
```

Puis dans `psql` :

```sql
CREATE ROLE mnemia LOGIN PASSWORD 'TON_MOT_DE_PASSE';
CREATE DATABASE mnemia OWNER mnemia;
\connect mnemia
CREATE EXTENSION IF NOT EXISTS vector;
\q
```

Si `CREATE EXTENSION vector` échoue, installe le paquet pgvector correspondant à la version majeure de PostgreSQL installée, puis relance cette commande. Les migrations créent les tables, mais l’extension doit exister côté serveur.

Installe les dépendances backend et prépare la base :

```bash
python3.12 -m venv backend/.venv
source backend/.venv/bin/activate
python -m pip install --upgrade pip
pip install -r backend/requirements-dev.txt
alembic -c backend/alembic.ini upgrade head
python -m backend.db.seed
```

Lance l’API :

```bash
uvicorn backend.api.main:app --reload --host 127.0.0.1 --port 8000
```

- Swagger : <http://127.0.0.1:8000/docs>
- OpenAPI JSON : <http://127.0.0.1:8000/openapi.json>
- Santé API/base : <http://127.0.0.1:8000/health/ready>

## Lancement avec Docker Compose

Le Compose racine lance PostgreSQL/pgvector, Redis, l’API et le worker Celery. L’API applique les migrations et le seeder. Le worker attend que l’API et Redis soient prêts, puis démarre directement Celery avec le Dockerfile du backend ; il ne relance ni les migrations ni le seeder.

```bash
cp .env.example .env
# Édite .env : remplace les valeurs CHANGE_ME et choisis les mots de passe.
docker compose up --build -d
docker compose logs -f api
```

Swagger reste disponible sur <http://127.0.0.1:8000/docs>. Si PostgreSQL Desktop utilise déjà le port hôte 5432, définis `POSTGRES_PORT=5433` dans `.env`. L’API dans Docker continuera à joindre le service `db` sur son port interne 5432.

Les données persistent dans les volumes Docker `db-data`, `document-files` et `redis-data`. Redis utilise AOF pour conserver les messages lors des redémarrages habituels. Le mot de passe du super admin vient de `SEED_SUPERADMIN_PASSWORD`; remplace la valeur exemple avant le premier lancement. Aucun identifiant de connexion par défaut n’est inscrit dans le code.

## Celery / Redis — lot FOSSOUO WATO Martial

Depuis la racine du dépôt, avec `.env` configuré :

```bash
docker compose up --build -d --wait
docker compose ps
docker compose exec -T api python -m backend.worker_check
docker compose logs --tail=100 worker
```

Le diagnostic publie `mnemia.ping` dans `mnemia.backend` et attend au plus 20 secondes sa réponse `pong`. Il échoue si le broker, le worker ou le backend de résultats ne permettent pas cet aller-retour. Le healthcheck du conteneur vérifie séparément que le worker nommé répond au contrôle Celery.

| Paramètre | Exécution locale | Docker Compose |
|---|---|---|
| Broker | `REDIS_URL=redis://localhost:6379/0` | `REDIS_CONTAINER_URL`, défaut `redis://redis:6379/0` |
| Résultats temporaires | `CELERY_RESULT_BACKEND=redis://localhost:6379/1` | `CELERY_RESULT_BACKEND_CONTAINER_URL`, défaut `redis://redis:6379/1` |
| Processus worker | argument CLI `--concurrency` | `CELERY_WORKER_CONCURRENCY`, défaut `2` |

Si le port hôte `REDIS_PORT` change, adapter les URL locales ; les conteneurs continuent d'utiliser le port interne 6379. Les bases Redis 0 et 1 séparent les usages, sans constituer une frontière d'autorisation.

Pour travailler sans conteneur API, activer l'environnement Python du backend, démarrer Redis puis lancer dans deux terminaux :

```bash
celery --app=backend.celery_app:celery_app worker --loglevel=INFO --concurrency=2
```

```bash
python -m backend.worker_check
```

### Contrat pour les futurs traitements backend

- Déclarer les tâches dans `backend/tasks/` et ajouter leurs modules à `include` dans `celery_app.py`.
- Publier avec l'application commune : `celery_app.send_task("nom.enregistre", args=[identifiant])`. Transmettre des identifiants JSON, pas des sessions SQLAlchemy, PDF, images ou secrets.
- Confirmer d'abord la transaction PostgreSQL qui crée le traitement avant de publier son identifiant. La publication et cette transaction ne sont pas atomiques : la reprise des traitements doit être traitée par le lot métier.
- Chaque tâche ouvre ses propres ressources et applique les règles métier existantes. Concevoir les traitements idempotents avant d'activer des accusés tardifs ou des reprises automatiques.
- Le code HTTP ne doit pas attendre `.get()` : cette attente est réservée ici au programme de diagnostic.

### Sécurité et limites du socle

Le worker s'exécute avec l'utilisateur non privilégié du Dockerfile, n'expose aucun port et ne reçoit ni clé JWT, ni identifiants du super administrateur, ni configuration SMTP. `CelerySettings` charge uniquement les deux URL de transport. Les messages et résultats sont limités à JSON : pickle est refusé. Les résultats sont ignorés par défaut, sauf opt-in explicite comme le diagnostic, et expirent après une heure.

Les ports Redis et PostgreSQL du Compose de développement restent liés à `127.0.0.1`. Redis local n'est pas authentifié : ce Compose n'est pas une configuration de production validée. Pour un déploiement distant, utiliser un Redis privé avec authentification et TLS, par des URL `rediss://` adaptées dans les variables de transport. La configuration réseau et les certificats doivent être vérifiés dans l'environnement de déploiement. La persistance AOF ne garantit ni absence de perte lors d'une panne brutale ni exécution unique d'une tâche.

Ce lot se limite à Celery, au broker Redis et au worker Compose, avec leurs tests et leur documentation. Il ne modifie ni l'authentification HTTP, ni les droits métier, ni les migrations de base de données.

Les URL de transport vides, mal formées ou utilisant un autre protocole sont refusées au chargement de la configuration. Les URL `redis://` et `rediss://` sont acceptées ; les identifiants sont masqués dans la représentation de la configuration et dans les messages de validation.

Références : [Redis avec Celery](https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/redis.html), [configuration Celery](https://docs.celeryq.dev/en/stable/userguide/configuration.html).

## Seeder du super administrateur

Variables requises dans `.env` :

```dotenv
SEED_SUPERADMIN_EMAIL=admin@mnemia.org
SEED_SUPERADMIN_PASSWORD=UN_MOT_DE_PASSE_UNIQUE_DE_16_CARACTERES_MINIMUM
SEED_SUPERADMIN_NAME=MNEMIA Super Administrateur
```

Commande locale, à exécuter après les migrations :

```bash
python -m backend.db.seed
```

Le seeder est idempotent : il crée les cinq rôles, puis le compte initial et son attribution `super_admin`. Le rôle hérite de `administrator`, lui-même héritant de `admin_staff`. Une nouvelle exécution ne crée pas de doublon et ne remplace pas le mot de passe d’un compte déjà créé. Le mot de passe doit faire au moins 16 caractères; les valeurs `CHANGE_ME` sont refusées.

## Tester la connexion dans Swagger

1. Ouvre `/docs` sur le même hôte et le même port que l’API.
2. Exécute `POST /api/v1/auth/login` avec les valeurs de `SEED_SUPERADMIN_EMAIL` et `SEED_SUPERADMIN_PASSWORD` :

   ```json
   {
     "email": "admin@mnemia.org",
     "password": "remplacer-par-le-mot-de-passe-de-.env"
   }
   ```

3. La réponse pose un cookie de session `HttpOnly`; le navigateur le conserve pour les appels suivants dans Swagger.
4. Exécute `GET /api/v1/auth/me` pour voir le compte et ses rôles effectifs.
5. Exécute `GET /api/v1/admin/roles` pour vérifier les rôles et l’autorisation administrateur.

Les routes d’écriture authentifiées requièrent également `X-CSRF-Token`, comparé au cookie CSRF et au claim signé de la session. Le cookie de session est `HttpOnly`; en production, HTTPS et `AUTH_COOKIE_SECURE=true` sont obligatoires.

### Routes disponibles dans ce socle

| Méthode et route | Accès | Rôle |
|---|---|---|
| `GET /health/live` | Public | Vérifie que le processus API répond. |
| `GET /health/ready` | Public | Vérifie la connexion PostgreSQL. |
| `POST /api/v1/auth/login` | Public | Authentifie le compte et pose les cookies. |
| `GET /api/v1/auth/me` | Session | Retourne le compte et ses rôles hérités. |
| `POST /api/v1/auth/logout` | Session + CSRF | Révoque les sessions et efface les cookies. |
| `GET /api/v1/admin/roles` | Administrateur | Liste les rôles de référence. |

Les routes catalogue/import seront ajoutées par les prochains chantiers à partir des mêmes modèles et contrats.

## Migrations et ajout de modèles

Les modèles SQLAlchemy et les migrations Alembic sont la source de vérité. N’édite pas une ancienne migration après qu’elle a été appliquée à une base partagée.

1. Ajoute le modèle et la relation dans `backend/db/models/`.
2. Enregistre le modèle dans `backend/db/models/__init__.py`.
3. Génère une migration :

   ```bash
   alembic -c backend/alembic.ini revision --autogenerate -m "description_du_changement"
   ```

4. Relis la migration générée, puis applique-la :

   ```bash
   alembic -c backend/alembic.ini upgrade head
   ```

5. Mets à jour le snapshot `backend/db/schema.sql` :

   ```bash
   python -m backend.db.export_schema
   ```

Le snapshot SQL est généré depuis les modèles et ne contient aucune donnée. Pour exporter le schéma réellement installé dans PostgreSQL, sans comptes ni données :

```bash
pg_dump --schema-only --no-owner --no-privileges \
  "postgresql://mnemia:TON_MOT_DE_PASSE@127.0.0.1:5432/mnemia" \
  > backend/db/schema.sql
```

## Tests et qualité

```bash
pytest backend/tests -q
python -m compileall -q backend
```

Les tests Celery démarrent un véritable worker avec un transport mémoire, sans mode eager, et vérifient aussi le refus d'un message pickle. Pour vérifier le transport Redis réel sur une instance de test :

```bash
TEST_REDIS_URL=redis://localhost:6379/15 pytest backend/tests/test_celery_worker.py -q
```

Sans `TEST_REDIS_URL`, le test Redis est explicitement ignoré : le transport réel n'est alors pas validé. Les tests utilisent une file unique et ne purgent aucune base Redis.

Les tests utilisent un fichier SQLite temporaire pour tester rapidement le seeder, les relations, le login, l’héritage des rôles, le verrouillage après cinq échecs et la protection CSRF. PostgreSQL avec pgvector reste la base d’exécution réelle; les migrations doivent aussi être appliquées et vérifiées sur une base PostgreSQL de développement avant partage.
