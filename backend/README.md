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
   └── Redis → worker Celery dédié : validation, classification Axe 1 et extraction des couvertures
```

Celery et Redis traitent en arrière-plan les imports de PDF, JPG et PNG. Les images sont décodées puis normalisées en PDF d’une page; le PDF final, lisible par le lecteur de mémoires, est conservé dans le stockage privé. Pour chaque document, le backend garde le nom, le format, la taille et l’empreinte de la source envoyée, attribue un identifiant `MNM-…` stable, puis le worker appelle le pipeline Axe 1. Classification, zones, champs extraits et version du pipeline sont persistés dans PostgreSQL. Les fiches restent à vérifier avant publication. L’axe 1 ne fournit pas le rapprochement BF09 de la recherche par couverture ni l’OCR complet de toutes les pages. L’indexation actuelle du chatbot reste exécutée par l’API. Les embeddings sont séparés des passages et stockent leur nom de modèle et leur dimension; la recherche pgvector utilise une comparaison exacte adaptée aux cinq mémoires du pilote.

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
│   ├── models/              # Tables et relations ORM
│   └── repositories/        # Accès aux données du catalogue
├── domain/                  # Vocabulaire métier partagé (énumérations, règles pures)
├── schemas/                 # Contrats JSON d’entrée et de sortie (Pydantic)
├── services/                # Cas d’usage et règles métier réutilisables
├── storage/                 # Adaptateurs de stockage privé des fichiers
└── tests/                   # Tests du backend et de ses migrations
```

### Contenu des dossiers

| Dossier | Ce qu’on y met | Fichiers déjà présents / consigne |
|---|---|---|
| `api/` | Adaptation HTTP : paramètres, dépendances, codes de réponse et liaison des routes. | `main.py` crée l’application, installe les middlewares et enregistre les routeurs. `dependencies.py` contient la résolution de l’utilisateur connecté et les contrôles de rôle; la session SQLAlchemy est fournie par `db/session.py`. |
| `api/routers/` | Endpoints regroupés par fonctionnalité; un fichier par domaine lorsque le nombre de routes augmente. | `auth.py` (connexion), `registration.py` (inscription, confirmation, mot de passe oublié), `profile.py` (profil), `imports.py` (import unitaire/lot, état, reprise, CSV), `admin.py`, `health.py` et `chatbot.py` (indexation, conversation, historique, évaluation). Les routes devraient rester courtes et déléguer les règles métier aux services. Enregistrer tout nouveau routeur dans `api/main.py`. |
| `core/` | Configuration globale et mécanismes transversaux qui ne dépendent pas d’un domaine particulier. | `config.py` lit `.env` et les variables d’environnement; `security.py` gère le hachage des mots de passe et les jetons. N’y placer ni routes ni modèles métier. |
| `db/` | Tout ce qui concerne la persistance et les outils de base de données. | `base.py` définit la base ORM, les UUID et les horodatages; `session.py` crée les moteurs et sessions; `seed.py` initialise les rôles et le super administrateur; `export_schema.py` génère le snapshot SQL; `schema.sql` est le résultat généré, à ne pas modifier à la main. |
| `db/models/` | Classes SQLAlchemy, colonnes, contraintes et relations persistées en base. | `identity.py` pour comptes/rôles, `catalog.py` pour mémoires/personnes/passages, `ingestion.py` pour documents/imports/traitements, `assistant.py` pour conversations, `audit.py` pour audit/notifications. Enregistrer chaque nouveau module modèle dans `models/__init__.py`. |
| `db/repositories/` | Lecture et écriture des données, sans HTTP, sans droits et sans `commit`. | `memories.py`, `people.py` et `programs.py` pour le catalogue. Contrat et exemple d’import : `docs/contrat-donnees.md`. |
| `domain/` | Types et règles métier indépendants de FastAPI et de SQLAlchemy. | `enums.py` définit les statuts et catégories partagés. Ajouter ici les règles pures qui n’ont pas besoin d’accéder à la base ou au réseau. |
| `schemas/` | Modèles Pydantic utilisés pour valider les requêtes et façonner les réponses JSON. | `auth.py` contient les contrats d’authentification et de lecture utilisateur. Créer ou compléter un schéma plutôt que de renvoyer directement un objet SQLAlchemy. |
| `services/` | Cas d’usage : orchestration des règles, contrôles métier et opérations réutilisables par plusieurs routes. | `roles.py` calcule les rôles effectifs par héritage; `accounts.py` porte les règles des comptes; `email.py` envoie les e-mails; `audit.py` écrit le journal des actions sensibles; `imports/` gère le stockage, les états, la validation PDF et les tâches Celery. |
| `storage/` | Adaptateurs d’accès aux fichiers privés. | `filesystem.py` sécurise les chemins locaux; `private.py` choisit le disque local ou un bucket S3 privé Neon, y compris les lectures partielles du lecteur PDF. Les PDF ne sont jamais publiés directement. |
| `alembic/` | Outil et historique des évolutions du schéma PostgreSQL. | `env.py` configure Alembic; `versions/` contient les migrations appliquées et à appliquer. Ne pas réécrire une migration déjà partagée. |
| `tests/` | Tests unitaires et d’intégration du backend. | `conftest.py` prépare la base temporaire et le client API; les fichiers `test_*.py` couvrent une fonctionnalité. Ajouter les tests près du sujet testé. |

### Fichiers de lancement et de configuration

- `requirements.txt` : dépendances d’exécution de l’API; `requirements-dev.txt` ajoute les dépendances de test.
- `Dockerfile` et `entrypoint.sh` : image de l’API; elle applique les migrations et le seeder avant Uvicorn.
- `Worker.Dockerfile` et `worker-requirements.txt` : image CPU distincte contenant le code et les modèles publiés Axe 1, Tesseract et les dépendances d’inférence.
- `worker.py` : configuration Celery commune au worker, avec Redis comme broker.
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
| Ajouter le stockage ou le traitement d’un document | Modèle d’état dans `db/models/ingestion.py` → adaptateur de fichier dans `storage/` → orchestration dans `services/imports/` → adaptateur Axe 1 dans `services/imports/axe1_pipeline.py` → tâches dans `services/imports/tasks.py` → endpoints et schémas. |

Pour un changement de base, les modèles décrivent l’état courant, mais **la migration Alembic est le mécanisme qui applique ce changement**. Il faut générer et relire une nouvelle migration; ne pas utiliser `Base.metadata.create_all()` dans l’application ni modifier `schema.sql` manuellement.

## Modèle de données

| Classes / tables | Utilité et relations principales |
|---|---|
| `User`, `Role`, `UserRole` | Comptes et attribution plusieurs-à-plusieurs; `Role.parent_role` représente l’héritage. |
| `Program` | Filières/référentiels; relié aux mémoires. |
| `Person`, `Memory`, `MemoryParticipant` | Mémoires et plusieurs auteurs/encadrants ordonnés, sans les confondre avec les comptes applicatifs. |
| `DocumentSource`, `ImportBatch` | PDF normalisé en stockage privé, métadonnées et empreinte SHA-256 de la source PDF/JPG/PNG, mémoire liée ou fichier temporaire; suivi d’un import unitaire ou par lot. |
| `Axis1DocumentIdentifier`, `ProcessingJob`, `ExtractionResult` | Identifiant Axe 1 stable pour chaque PDF, état Celery/idempotence, scores et zones détectées, valeurs extraites brutes et normalisées. |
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
- Redis 7 est utilisé comme broker Celery; le worker et l’API partagent le volume privé des PDF.
- Les versions Python sont épinglées dans `requirements.txt` : Pillow 13.0.0, pypdf 7.4.2 et pytesseract 0.3.13. `pytesseract` est un adaptateur Python : il faut aussi installer l’exécutable système Tesseract et ses données françaises/anglaises. Docker les installe déjà (`tesseract-ocr`, `tesseract-ocr-fra`, `tesseract-ocr-eng`). Sur Ubuntu hors Docker : `sudo apt install tesseract-ocr tesseract-ocr-fra tesseract-ocr-eng`, puis vérifie avec `tesseract --list-langs`.

Le dépôt fournit deux modes de lancement. Docker Compose est le moyen le plus reproductible, notamment parce que son image PostgreSQL contient pgvector. Le mode local peut utiliser ton serveur PostgreSQL Desktop sur Ubuntu.

## Jeu de démonstration ENSPD

Le site de l’ENSPD documente les départements et les filières, mais ne publie pas un annuaire nominatif de 50 enseignants. Le script ne fabrique donc pas de vraies identités : ses 50 enseignants, 50 étudiants et 4 comptes de personnel sont marqués « démo », utilisent le domaine réservé `demo.example.com` et ne peuvent recevoir aucun e-mail. Les 29 filières viennent du livret officiel de l’étudiant. Aucun mémoire ni PDF fictif n’est ajouté au catalogue.

Après le démarrage local et l’application des migrations, exécute depuis la racine :

```bash
docker compose exec api python -m backend.db.seed_demo --confirm-demo-data
```

Les comptes nouvellement créés ont le mot de passe commun `123456`, sont actifs et leurs adresses sont déjà confirmées. Exemples d’identifiants : `enseignant.demo01@demo.example.com`, `etudiant.demo01@demo.example.com`, `personnel.demo01@demo.example.com`, `administrateur.demo@demo.example.com`. Les identités sont fictives et aucun courriel n’est envoyé. Une exécution répétée n’écrase plus les mots de passe, l’état des comptes ou les rôles que tu as ensuite modifiés.

Pour remplir **une seule fois la branche Neon indiquée par les URL du `.env`**, garde `APP_ENV=development` sur ta machine et lance les commandes séparément depuis la racine. Elles n’affectent pas la base Docker locale et ne changent pas le comportement de Render au démarrage :

```bash
docker compose build api
docker compose run --rm --no-deps -e MNEMIA_SKIP_STARTUP_INIT=true api alembic -c /app/backend/alembic.ini upgrade head
docker compose run --rm --no-deps -e MNEMIA_SKIP_STARTUP_INIT=true api python -m backend.db.seed_demo --target-neon-production --confirm-demo-data
```

Le mode distant refuse toute cible dont `DATABASE_URL` et `MIGRATION_DATABASE_URL` ne sont pas des URL Neon. Vérifie avant de lancer que les deux URL du `.env` désignent bien la même branche `production`. Les migrations créent le schéma; le seeder ajoute les rôles, 50 enseignants, 50 étudiants, 3 comptes de personnel, 1 administrateur démo, les 29 filières et les 4 années. Les commandes n’importent aucun PDF ni mémoire.

Pour vérifier le nombre d’utilisateurs et les listes sur Neon :

```bash
docker compose run --rm --no-deps -e MNEMIA_SKIP_STARTUP_INIT=true api python -c 'from sqlalchemy import func, select; from backend.db.session import get_session_factory; from backend.db.models.identity import User; from backend.db.models.catalog import Program; from backend.db.models.reference import AcademicYear; s=get_session_factory()(); print("users", s.scalar(select(func.count()).select_from(User))); print("programs", s.scalar(select(func.count()).select_from(Program))); print("years", s.scalar(select(func.count()).select_from(AcademicYear))); s.close()'
```

Le mot de passe partagé ne convient qu’à ces essais. Remplace-le ensuite par des mots de passe uniques; une nouvelle exécution du seeder ne les réinitialisera pas. Ne publie pas ces identifiants dans un frontend ou un dépôt public.

## Neon Postgres et Object Storage

Le backend garde PostgreSQL pour les comptes, les métadonnées, les droits, les passages et les états de traitement. Les PDF sont stockés dans un bucket Neon Object Storage privé, via boto3 et des clés d’objet enregistrées dans `document_sources`. L’API vérifie toujours les droits avant de lire un PDF; le navigateur ne reçoit ni clé S3 ni URL publique. Les requêtes `Range` du lecteur sont relayées vers S3.

1. Dans Neon, crée un projet/une branche en région Frankfurt (`eu-central-1`) pour rapprocher Postgres et Object Storage du service Render choisi ici. Dans `Connect`, copie deux URL PostgreSQL : l’URL **pooled** dans `DATABASE_URL` pour l’application et l’URL **directe** dans `MIGRATION_DATABASE_URL` pour Alembic. Le code normalise les préfixes `postgres://` et `postgresql://` vers psycopg 3. Conserve les paramètres SSL fournis par Neon.
2. Dans l’onglet **Storage**, crée un bucket **private** (par exemple `mnemia-documents`). Ne choisis pas `public_read`.
3. Crée une credential Neon limitée à `storage:read` et `storage:write`. Dans `Connect > Storage > S3 client`, copie les valeurs `AWS_ENDPOINT_URL_S3`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` et `AWS_REGION`. La clé secrète est affichée lors de sa création; conserve-la dans un gestionnaire de secrets.
4. Pour utiliser Neon depuis Docker Compose, ajoute à `.env` les URL `DATABASE_URL` (pooled) et `MIGRATION_DATABASE_URL` (directe) de cette même branche; Compose les transmet à l’API et au worker. Ajoute aussi `STORAGE_BACKEND=s3`, `S3_BUCKET=<nom exact du bucket>` et les quatre variables `AWS_*`, puis redémarre `api` **et** `worker`. Pour revenir à PostgreSQL et au volume Docker locaux, retire les deux URL Neon et remets `STORAGE_BACKEND=filesystem`.
5. Avant de migrer les fichiers déjà stockés sur `document-files`, copie-les vers Neon en conservant exactement leurs `storage_key`. Le backend ne migre pas automatiquement un volume local vers un bucket. Fais cette copie une seule fois avant de basculer l’environnement.

Neon Object Storage annonce 5 Go sur le plan gratuit, mais reste une surface à vérifier dans la Console et les limites peuvent évoluer. Le stockage est branché aux branches Neon; vérifie la branche sélectionnée avant de créer le bucket et la credential. Le bucket privé est obligatoire pour conserver le contrôle d’accès applicatif.

## Déploiement de démonstration sur Render

Le fichier racine `render.yaml` décrit uniquement le backend et son Key Value Redis, tous deux sur Frankfurt. Il ne crée ni ne déploie le frontend. Il utilise l’image `backend/Dockerfile`, applique les migrations et le seeder normal au démarrage, puis démarre FastAPI et un worker Celery de concurrence 1 dans le même service web.

Cette cohabitation est un compromis de démonstration : Render ne propose pas de worker de fond gratuit séparé. Le service gratuit est limité à 512 Mo de mémoire, s’endort après 15 minutes sans trafic et redémarre avec un système de fichiers éphémère. Les PDF et la base restent donc sur Neon. Render Key Value gratuit n’a pas de persistance; si Redis redémarre, Celery peut perdre des messages. Le worker republie au démarrage les tâches qui sont toujours marquées `queued` dans PostgreSQL, ce qui permet une reprise, mais n’offre pas les garanties d’un déploiement en production. Pour une charge réelle, sépare l’API et le worker sur des services payants et utilise un Key Value persistant. Les offres gratuites Render sont destinées aux essais et ne sont pas recommandées pour une application de production.

### Paramètres à saisir dans le Dashboard Render

1. Pousse la branche qui contient `render.yaml` sur GitHub, puis choisis **New > Blueprint**, connecte `Thegretia/MNEMIA` et examine le plan avant de lancer le déploiement.
2. Lors de la création du Blueprint, renseigne les variables marquées `sync: false` :
   - `DATABASE_URL` : URL pooled de Neon; `MIGRATION_DATABASE_URL` : URL directe de la même base.
   - `S3_BUCKET`, `AWS_ENDPOINT_URL_S3`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`; le Blueprint fixe déjà `AWS_REGION=eu-central-1`.
   - `AXE1_SERVICE_URL` et `AXE1_SERVICE_TOKEN` : URL HTTPS et secret partagé avec le deuxième service Axe 1 décrit ci-dessous. Le Blueprint échoue volontairement au démarrage si l’URL ou le jeton manque en production.
   - `FRONTEND_BASE_URL` : URL HTTPS finale du frontend Vercel, sans chemin; `CORS_ORIGINS` : cette origine seule, par exemple `https://mon-frontend.vercel.app`.
   - `MAIL_FROM` : nom et adresse d’expéditeur vérifiée dans Brevo; `BREVO_API_KEY` : clé API REST Brevo.
   - `SEED_SUPERADMIN_EMAIL` et un `SEED_SUPERADMIN_PASSWORD` unique d’au moins 16 caractères. Le seeder de démonstration refuse la production.
   - `CLOUDFLARE_ACCOUNT_ID` et `CLOUDFLARE_API_TOKEN` pour le chatbot hébergé. Le jeton Workers AI reste uniquement dans Render, jamais dans Vercel.
3. `JWT_SECRET_KEY` est générée par Render. Le cookie `AUTH_COOKIE_SECURE=true`, l’origine CORS HTTPS et les restrictions de production sont déjà définis dans le Blueprint.
4. Brevo REST utilise HTTPS. Render bloque les ports SMTP 465/587 pour les services web gratuits; ne configure donc pas le backend en SMTP sur ce plan.
   Si la sécurité Brevo limite les adresses IP, ouvre dans Render `Connect > Outbound` et ajoute à la liste d’autorisation Brevo les plages sortantes Frankfurt du service. Render utilise des plages partagées et une requête depuis la machine locale ne valide pas l’accès depuis Render.
5. Après le déploiement, vérifie `https://<nom-du-service>.onrender.com/health/ready`, puis `https://<nom-du-service>.onrender.com/docs`. L’URL `/docs` est le lien de test API à transmettre à l’équipe frontend, avec l’URL racine comme `VITE_API_BASE_URL`.

Ne copie pas `.env` dans GitHub ou Render. Les valeurs demandées par `sync: false` se saisissent dans le formulaire Render ou dans l’onglet **Environment**. Je n’ai pas accès à ta session Neon/Render et n’ai créé aucun service ni ressource externe.

Les scripts `backend/scripts/backup_compose.sh` et `restore_compose.sh` couvrent la base et le volume de fichiers du lancement Docker local. Ils ne sauvegardent pas un bucket S3 Neon. Avant d’y placer les vrais mémoires, définis une sauvegarde distincte des objets Neon et des données PostgreSQL; le plan gratuit ne fournit pas de garantie de conservation ou de reprise de production.

### Frontend Vercel et traitement Axe 1

Le frontend reste un déploiement séparé sur Vercel. Quand Vercel donne son URL, ajoute-la aux deux variables frontend/CORS de Render, puis déclenche un redeploy. L’équipe frontend reçoit l’URL d’API `https://<service>.onrender.com`, le Swagger `/docs` et les contrats API du dépôt; elle ne reçoit aucune clé de modèle ou de stockage.

Le Blueprint Render ne charge pas PyTorch ni les modèles Axe 1. Pour que les imports fonctionnent sur Render, le worker léger appelle le service autonome `ai-service/axe1/service_http.py` par HTTPS; il lui envoie le PDF temporairement et reçoit le résultat du même point d’entrée Python `integration_recette.pipeline.traiter_document`. Le service ne se connecte ni à Neon ni à Redis et ne conserve pas le PDF après la réponse. Il protège l’inférence avec un jeton service-à-service, vérifie le PDF et sa taille, fixe la version de modèle et n’exécute qu’une inférence à la fois.

Pour préparer ce service dans Render, crée un deuxième **Web Service** depuis le même dépôt, laisse le **Root Directory** à la racine du dépôt, choisis Docker et indique `ai-service/axe1/Dockerfile` comme chemin du Dockerfile; configure `/health/ready` comme health-check. Le service doit avoir assez de mémoire pour PyTorch et l’OCR; le plan gratuit Render (512 Mio) est insuffisant, donc ce service distant nécessite un plan payant ou un autre hébergeur adéquat. Le health-check charge les modèles au démarrage et peut être lent pendant le premier démarrage. Crée un secret aléatoire d’au moins 32 caractères, configure-le dans `AXE1_SERVICE_TOKEN` sur ce service et dans la variable de même nom sur le service API. Mets `AXE1_MODEL_VERSION=v1.2.0` des deux côtés. Après création, copie l’URL HTTPS de ce service (sans `/v1/analyze`) dans `AXE1_SERVICE_URL` du service API. Le Blueprint principal demande maintenant ces deux variables avant le déploiement.

Le contrat HTTP est interne au backend : `POST /v1/analyze` reçoit `doc_id`, `model_version`, les filières actives et un PDF multipart. Il retourne le contrat Axe 1 version `1.0` : statut (`succeeded`, `not_recognized` ou `failed`), champs de mémoire proposés, scores de classification, zones, valeurs brutes et normalisées, provenance, versions des modèles et durées. Il n’est pas exposé dans le Swagger public de l’API MNEMIA. `GET /health/ready` sert à Render à vérifier la disponibilité réelle des modèles. Un PDF importé transite donc du stockage privé vers le worker Render, puis vers le service Axe 1 configuré; les fichiers temporaires sont supprimés à la fin de chaque analyse. Choisis un hébergeur autorisé pour les mémoires de l’école et conserve l’URL en HTTPS.

En local, laisse `AXE1_SERVICE_URL` vide : le worker Docker garde son exécution directe du pipeline, ce qui évite un aller-retour HTTP pendant le développement. Tu peux construire le service autonome depuis la racine du dépôt avec `docker build -f ai-service/axe1/Dockerfile -t mnemia-axe1-service .`. Pour le lancer en local, passe le même `AXE1_SERVICE_TOKEN` que celui prévu côté backend et `AXE1_MODEL_VERSION=v1.2.0` au conteneur. Génère un jeton sans le mettre dans Git avec `python3 -c 'import secrets; print(secrets.token_urlsafe(48))'`.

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

Dans un second terminal, à la racine du dépôt avec le même environnement virtuel, lance le worker :

```bash
# Dépendances du pipeline Axe 1, avec les wheels PyTorch CPU.
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.14.1 torchvision==0.29.2
python -m pip install -r backend/worker-requirements.txt
celery -A backend.worker:celery_app worker --loglevel=INFO --concurrency=1 --prefetch-multiplier=1
```

Le worker a aussi besoin de Tesseract et des langues française/anglaise : sur Ubuntu, installe-les avec `sudo apt install tesseract-ocr tesseract-ocr-fra tesseract-ocr-eng`. Pour le lancement local, Redis doit être joignable par `REDIS_URL` (par défaut `redis://localhost:6379/0`). Tu peux démarrer le Redis du Compose depuis la racine avec `docker compose up -d redis`. `CELERY_BROKER_URL` peut rester vide : Celery reprend `REDIS_URL`.

- Swagger : <http://127.0.0.1:8000/docs>
- OpenAPI JSON : <http://127.0.0.1:8000/openapi.json>
- Santé API/base : <http://127.0.0.1:8000/health/ready>

## Lancement avec Docker Compose

Le Compose racine lance PostgreSQL/pgvector, Redis, l’API et le worker Celery. L’API applique les migrations et lance le seeder; le worker attend que l’API soit prête et partage le volume privé des documents.

```bash
cp .env.example .env
# Édite .env : remplace les valeurs CHANGE_ME et choisis les mots de passe.
docker compose up --build -d
docker compose logs -f api
# Dans un autre terminal, observe les traitements asynchrones :
docker compose logs -f worker
```

Swagger reste disponible sur <http://127.0.0.1:8000/docs>. Si PostgreSQL Desktop utilise déjà le port hôte 5432, définis `POSTGRES_PORT=5433` dans `.env`. L’API dans Docker continuera à joindre le service `db` sur son port interne 5432.

Les données persistent dans `db-data` (PostgreSQL), `redis-data` (file Celery et AOF) et `document-files` (PDF privés). Le mot de passe du super admin vient de `SEED_SUPERADMIN_PASSWORD`; remplace la valeur exemple avant le premier lancement. Aucun identifiant de connexion par défaut n’est inscrit dans le code.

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

Les routes d’écriture authentifiées requièrent `X-CSRF-Token`, que l’API compare au cookie CSRF et au claim signé de la session. Après connexion, `GET /api/v1/auth/csrf` renvoie le jeton courant pour faciliter Swagger; le cookie de session, lui, reste `HttpOnly`. En production, HTTPS et `AUTH_COOKIE_SECURE=true` sont obligatoires.

### Routes disponibles dans ce socle

| Méthode et route | Accès | Rôle |
|---|---|---|
| `GET /health/live` | Public | Vérifie que le processus API répond. |
| `GET /health/ready` | Public | Vérifie PostgreSQL et Redis. |
| `POST /api/v1/auth/login` | Public | Authentifie le compte et pose les cookies. |
| `GET /api/v1/auth/me` | Session | Retourne le compte et ses rôles hérités. |
| `GET /api/v1/auth/csrf` | Session | Renvoie le jeton CSRF courant pour l’utiliser dans Swagger. |
| `POST /api/v1/auth/logout` | Session + CSRF | Révoque les sessions et efface les cookies. |
| `GET /api/v1/admin/roles` | Administrateur | Liste les rôles de référence. |
| `POST /api/v1/auth/register` | Public | BF01 : inscription étudiant (matricule) ou enseignant (grade); compte `pending`. |
| `POST /api/v1/auth/email/confirm` | Public (jeton e-mail) | BF02 : confirme l’adresse; le compte reste `pending` jusqu’à validation. |
| `POST /api/v1/auth/email/resend-confirmation` | Public | Renvoie le lien de confirmation (réponse identique si l’adresse est inconnue). |
| `POST /api/v1/auth/password/forgot` | Public | BF03 : envoie un lien de réinitialisation (réponse identique si l’adresse est inconnue). |
| `POST /api/v1/auth/password/reset` | Public (jeton e-mail) | BF03 : nouveau mot de passe, sessions fermées, blocage levé. |
| `GET /api/v1/profile` | Session | BF05 : consulter son profil (matricule, grade, rôles, confirmation). |
| `PATCH /api/v1/profile` | Session + CSRF | BF05 : modifier nom, matricule ou grade. |
| `POST /api/v1/profile/password` | Session + CSRF | BF05 : changer son mot de passe; les autres sessions sont fermées. |
| `POST /api/v1/staff/imports/single` | Personnel + CSRF + `Idempotency-Key` | Contrôle et stocke un PDF/JPG/PNG, puis lance la classification et l’extraction Axe 1 en arrière-plan. Les images sont converties en PDF privé. |
| `POST /api/v1/staff/imports/batch` | Personnel + CSRF + `Idempotency-Key` | Lance indépendamment les mêmes contrôles et traitements pour chaque PDF/JPG/PNG du lot. |
| `GET /api/v1/staff/imports/{batch_id}` | Personnel, créateur du lot | Consulte l’avancement et l’état de chaque fichier. |
| `POST /api/v1/staff/imports/{batch_id}/catalogue` | Personnel, créateur du lot + CSRF | Applique le CSV de métadonnées reçu aux fiches de documents réussis en faisant correspondre le nom source ou le nom PDF normalisé. |
| `POST /api/v1/staff/imports/jobs/{job_id}/retry` | Personnel, créateur du lot + CSRF | Relance un échec temporaire de worker ou de file Redis. |
| `GET /api/v1/staff/imports/{batch_id}/catalogue.csv` | Personnel, créateur du lot | Génère `catalogue.csv` depuis les fiches disponibles du lot. |
| `GET /api/v1/notifications` | Session | Liste ses notifications; filtre `unread_only=true`, `page`, `page_size`. |
| `PATCH /api/v1/notifications/{notification_id}/read` | Session + CSRF | Marque sa notification comme lue. |
| `PATCH /api/v1/notifications/read-all` | Session + CSRF | Marque toutes ses notifications comme lues. |
| `POST /api/v1/admin/users/{user_id}/validate` | Administrateur + CSRF | Active un compte en attente et crée une notification interne. |
| `POST /api/v1/admin/users/{user_id}/reject` | Administrateur + CSRF | Refuse une inscription en attente et notifie le demandeur. |
| `GET /api/v1/memoires` | Session | Recherche filtrée; applique les droits de visibilité avant le comptage et la pagination. |
| `GET /api/v1/memoires/{memory_id}` | Session + droits de lecture | Renvoie la fiche détaillée; une fiche invisible répond comme une fiche inexistante. |
| `GET /api/v1/enseignants/me/memoires-encadres` | Enseignant connecté | Liste les mémoires où le profil enseignant actif lié au compte est encadrant. |
| `GET /api/v1/memoires/export.csv` | Session | Exporte tous les résultats correspondant aux filtres de recherche, avec les mêmes droits. |
| `GET /api/v1/memoires/{memory_id}/pdf` | Session + droits de lecture | Sert le PDF privé; accepte les plages `Range` du lecteur PDF. |
| `PUT /api/v1/staff/memories/{memory_id}/pdf` | Personnel + CSRF | Remplace le PDF, supprime ses anciennes références et stocke le nouveau fichier privé. |
| `DELETE /api/v1/staff/memories/{memory_id}/pdf` | Personnel + CSRF | Supprime le PDF privé et ses passages, vecteurs et traitements associés. |

Les routes du catalogue, de vérification et d’import sont regroupées dans `api/routers/`; les règles d’import et les tâches Celery vivent dans `services/imports/`.

### Imports de mémoires PDF/JPG/PNG avec Celery

Les endpoints d’import sont réservés au personnel et exigent la session, `X-CSRF-Token` et une clé `Idempotency-Key`. Réutilise cette clé uniquement si tu renvoies exactement le même fichier ou lot après une coupure; le même contenu renvoie le lot existant, tandis qu’un contenu différent renvoie `409`. Chaque requête accepte jusqu’à 20 fichiers et 200 Mio cumulés; chaque PDF/JPG/PNG source est limité à 50 Mio. Les fichiers sont contrôlés par extension, type MIME et signature réelle. Les images doivent être lisibles, simples (pas animées ou multipages) et ne pas dépasser 25 mégapixels. Une image acceptée est convertie en PDF d’une page; le PDF normalisé ne peut pas dépasser 50 Mio. Les informations sur le fichier source restent disponibles dans l’état du lot et les résultats d’extraction.

L’API vérifie le type déclaré, l’extension, la taille et la signature réelle PDF/JPEG/PNG. Pillow décode les images et vérifie leurs dimensions; les images acceptées sont normalisées en PDF d’une page. Le worker Celery vérifie ensuite la lecture du PDF avec pypdf, attribue un identifiant Axe 1 persistant (`MNM-4xxxxx`), puis appelle le pipeline par document. En local, il le charge directement depuis `ai-service/axe1`; en production, il transmet le PDF temporaire au service Axe 1 HTTPS configuré. Le résultat retourné est enregistré dans PostgreSQL : classification, zones détectées, valeurs brutes, confiances disponibles et version du modèle dans `ExtractionResult`; les champs proposés sont copiés dans la fiche et celle-ci reste `needs_review` / `not_reviewed`. Le `memory_id` et le `axis1_doc_id` sont retournés dans l’état du lot. Un document classé `autre` termine avec `not_recognized` et ne crée pas de fiche mémoire.

Les erreurs de validation ou de modèle sont isolées par fichier et n’annulent pas les autres imports. Les erreurs techniques du worker ou du service Axe 1 sont réessayées automatiquement jusqu’à cinq fois; après épuisement, `POST /api/v1/staff/imports/jobs/{job_id}/retry` relance les seuls échecs techniques dont le PDF reste stocké. Un fichier rejeté doit être corrigé puis envoyé de nouveau. Le job expose la version Axe 1 et le nombre de pages dans son état.

Le worker local utilise une image dédiée, `backend/Worker.Dockerfile`, qui inclut les poids publiés et les dépendances CPU d’Axe 1. La version par défaut est `v1.2.0`; cette version est encore indiquée comme candidate dans le dépôt de l’axe 1. Elle utilise ses poids de classification publiés et retombe sur le détecteur heuristique si les poids YOLO privés ne sont pas disponibles. La version peut être choisie avec `AXE1_MODEL_VERSION`. Ne change pas cette valeur vers un modèle candidat différent sans validation de l’équipe Axe 1.

`GET /api/v1/staff/imports/{batch_id}/catalogue.csv` génère à la demande un CSV UTF-8 avec BOM et séparateur `;`, contenant les fiches créées par les documents lisibles ainsi que les métadonnées saisies depuis. Le fichier n’est pas conservé sur disque; il reflète les données au moment du téléchargement.

Le CSV reçu par WhatsApp est une variante qui contient `filename` en plus des champs du catalogue. Il se trouve localement dans `backend/var/catalogue/axe1_catalogue.csv`; ce dossier est ignoré par Git car le fichier contient des noms réels. Pour l’appliquer, importe d’abord les PDF correspondants avec `/staff/imports/batch` et attends la fin du traitement Axe 1. Envoie ensuite le CSV à `POST /api/v1/staff/imports/{batch_id}/catalogue`. Si plusieurs fichiers partagent un nom, ajoute une colonne facultative `sha256` avec l’empreinte complète du PDF pour lever l’ambiguïté. Les champs du CSV remplacent les propositions de la fiche encore à vérifier; le résultat Axe 1, ses scores et ses zones restent conservés, et le `doc_id` de la ligne est enregistré comme provenance sans remplacer l’identifiant stable attribué par le backend.

Ce fichier fourni n’est pas le contrat CSV officiel du pipeline Axe 1 : celui-ci ne contient pas `filename`. La route CSV applique les lignes fournies aux PDF du lot et ne lance pas elle-même le pipeline. Les imports automatiques sont rattachés par `axis1_doc_id` conservé en base; pour le CSV reçu, `filename` sert à retrouver le document et le `doc_id` externe est conservé comme provenance. Le CSV WhatsApp actuel ne contient pas de hash : ses lignes aux 44 noms répétés restent ambiguës jusqu’à ce qu’une empreinte SHA-256 soit fournie pour chacune.

Les résultats de recherche et la fiche `GET /api/v1/memoires/{memory_id}` exposent `pdf_filename` pour afficher le nom d’origine, et `pdf_url` pour ouvrir le document. Le navigateur doit utiliser `pdf_url`; le backend retrouve la clé de stockage privée en base et revérifie les droits à chaque lecture. La clé S3/Neon n’est jamais envoyée au frontend.

Le CSV reçu ne transporte ni les scores et zones de `predictions.json`, ni l’OCR complet de toutes les pages, ni les pages sources et confiances des champs. Il ne suffit donc pas pour indexer les PDF scannés dans le RAG. Le backend stocke le PDF original dans son espace privé; `filename` ne sert ici qu’à faire la correspondance du CSV reçu.

Dans Swagger, connecte-toi avec un compte du personnel, récupère le jeton CSRF comme pour les autres routes protégées, puis exécute `POST /api/v1/staff/imports/single` ou `/batch` avec un `Idempotency-Key` unique (par exemple `import-test-001`). La réponse fournit le `batch_id` et le `job_id`; consulte ensuite `GET /api/v1/staff/imports/{batch_id}` jusqu’à `completed`, `completed_with_errors` ou `failed`. La réponse du lot montre le nom et le type du fichier envoyé, le nom PDF stocké et l’identifiant Axe 1. À la fin du lot, une notification interne est créée pour son auteur. Pour un document classé comme mémoire, récupère le `memory_id`, vérifie/corrige les champs extraits avec `PATCH /api/v1/staff/memories/{memory_id}`, puis approuve et publie la fiche par les routes de revue. Tu peux télécharger le CSV du lot après la vérification. Si un envoi échoue techniquement, relance son `job_id` avec `/jobs/{job_id}/retry`.

### Recherche par page de garde

`POST /api/v1/recherche/page` accepte un fichier `fichier` (PNG, JPG ou PDF), le traite temporairement et ne l’ajoute pas au catalogue. Pour un PDF numérique, la route lit d’abord sa couche texte; pour une image ou une couverture scannée, elle utilise Tesseract. Elle compare le texte lu aux thèmes, auteurs, encadrants et années déjà enregistrés par le pipeline Axe 1, puis renvoie au plus cinq résultats accessibles avec `pdf_filename` et `pdf_url`. Le pipeline Axe 1 ne définit pas lui-même l’appariement BF09 : cette route le fait dans le backend et applique les droits avant de retourner un résultat. L’image Docker de l’API installe Tesseract et ses données `fra`/`eng`; en lancement local Ubuntu, installe-les avec `sudo apt install tesseract-ocr tesseract-ocr-fra tesseract-ocr-eng`.

La date de fin d’embargo est incluse dans la période de restriction : un mémoire devient visible le lendemain de `embargo_until`, selon la date locale `Africa/Douala`. Les fichiers refusés ou illisibles renvoient `422` (format non accepté : `415`); si Tesseract ou ses données de langue sont indisponibles, la route renvoie `503`.

### PDF privé

La recherche du catalogue renvoie `pdf_url` lorsqu’un PDF est stocké. Le lecteur appelle cette URL avec la session courante; chaque requête, y compris une requête `Range`, vérifie à nouveau la publication, la confidentialité, l’embargo et le rôle du compte. Le navigateur peut donc demander des morceaux du PDF sans qu’un lien public ou une clé de stockage soit exposé.

La fiche détaillée se consulte avec `GET /api/v1/memoires/{memory_id}`. `GET /api/v1/enseignants/me/memoires-encadres` utilise le profil `Teacher` actif lié au compte enseignant; si aucun profil n’est lié, la liste est vide. Les deux routes appliquent les mêmes droits de visibilité que la recherche. `GET /api/v1/memoires/export.csv` reprend ses filtres (`q`, `theme`, `auteur`, `encadrant`, `annee` et `filiere`, ainsi que `statut`/`acces` pour le personnel) et ses autorisations, puis exporte tous les résultats, sans limiter le fichier à la page affichée. Le fichier est en UTF-8 avec BOM et séparateur point-virgule; `page` et `page_size` sont validés mais ignorés pour l’export.

Le personnel remplace le fichier avec `PUT /api/v1/staff/memories/{memory_id}/pdf` (champ multipart `file`) ou le retire avec `DELETE /api/v1/staff/memories/{memory_id}/pdf`. Une nouvelle version efface les documents précédents, leurs passages/embeddings et leurs traitements. Après remplacement, l’indexation RAG se relance via `POST /api/v1/staff/memories/{memory_id}/chat/index-pdf`.

## Comptes : inscription, confirmation, mot de passe et profil

Parcours d’un nouveau compte (BF01 à BF03, BF05) :

1. `POST /auth/register` crée le compte **en attente** (`pending`) avec le rôle `student` ou `teacher`, jamais un rôle d’administration, puis envoie un lien de confirmation.
2. Le lien ouvre la page frontend `FRONTEND_BASE_URL/confirmer-email?token=…`, qui appelle `POST /auth/email/confirm` avec `{"token": "…"}`. L’adresse est marquée confirmée (`email_verified_at`). Le compte reste `pending`.
3. Un administrateur valide le compte (`pending` → `active`, route d’administration des comptes). La connexion n’est possible qu’ensuite.

Mot de passe oublié : `POST /auth/password/forgot` envoie un lien vers `FRONTEND_BASE_URL/reinitialiser-mot-de-passe?token=…`. Cette page appelle `POST /auth/password/reset` avec `{"token": "…", "new_password": "…"}`. Pour ne pas révéler quels comptes existent, la demande de lien répond toujours `202` avec le même message.

Règles de sécurité appliquées :

- **Jetons sans table** : les liens contiennent un JWT signé avec un type dédié (`email_confirmation` ou `password_reset`). Ces jetons ne sont jamais acceptés comme session. Chaque jeton porte une empreinte de l’état du compte : un lien de réinitialisation devient inutilisable dès que le mot de passe change, donc il ne sert qu’une fois. Durées : 48 h pour la confirmation et 30 min pour la réinitialisation (`EMAIL_CONFIRMATION_TOKEN_HOURS`, `PASSWORD_RESET_TOKEN_MINUTES`).
- **Mot de passe** : 10 à 128 caractères, au moins une lettre et un chiffre, différent de l’adresse (`domain/password_policy.py`). Il est haché avec Argon2.
- **Changement ou réinitialisation du mot de passe** : `token_version` est incrémenté, ce qui ferme toutes les sessions. Lors d’un changement depuis le profil, la session courante reçoit de nouveaux cookies : le frontend doit relire le cookie `mnemia_csrf`. Une réinitialisation lève aussi le blocage après cinq échecs. Un e-mail d’avertissement est envoyé dans les deux cas.
- **Profil** : l’adresse électronique n’est pas modifiable, car elle sert d’identifiant. Le matricule reste obligatoire pour un étudiant et le grade pour un enseignant. Le matricule est unique et enregistré en majuscules.
- **Journal** : inscription, confirmation, modification du profil, demande et réinitialisation, changement de mot de passe (y compris les échecs) sont écrits dans `audit_logs` via `services/audit.py`, sans secret.
- **Notifications** : après validation ou refus administratif, MNEMIA conserve une notification personnelle. Une validation active le compte; un refus le met à l’état `disabled` afin de bloquer la connexion, avec la raison dans l’avis. L’administrateur peut réactiver ce compte si nécessaire. Un e-mail de décision part seulement si l’adresse est confirmée.

Les notifications internes sont accessibles avec `GET /api/v1/notifications`; `unread_only=true` filtre les non lues. Utilise `PATCH /api/v1/notifications/{notification_id}/read` pour une notification et `PATCH /api/v1/notifications/read-all` pour les marquer toutes comme lues. Chaque route ne retourne ou ne modifie que les notifications du compte connecté; les écritures exigent `X-CSRF-Token`.

### Envoi des e-mails

Par défaut, `MAIL_BACKEND=console` : l’e-mail et son lien sont écrits dans les journaux de l’API (`docker compose logs -f api`). Cela permet de tester la confirmation, la réinitialisation et les décisions administratives sans serveur de messagerie. En production, la configuration refuse `MAIL_BACKEND=console`. MNEMIA accepte le relais SMTP ou l’API REST HTTPS de Brevo. Brevo est le choix prévu pour Render Free, qui bloque les ports SMTP sortants.

```dotenv
MAIL_BACKEND=brevo
MAIL_FROM=MNEMIA <no-reply@adresse-expediteur-verifiee.org>
BREVO_API_KEY=ta_cle_api_brevo
BREVO_API_BASE_URL=https://api.brevo.com/v3
BREVO_TIMEOUT_SECONDS=15
FRONTEND_BASE_URL=http://localhost:5173
```

Crée un expéditeur dans Brevo puis une **clé API** sous `Paramètres > SMTP & API > Clés API & MCP`. Ne crée pas une clé SMTP pour cette intégration. La clé est envoyée dans l’en-tête `api-key` à `POST https://api.brevo.com/v3/smtp/email`; elle reste côté backend et ne doit jamais être mise dans le frontend ni commitée. Un domaine d’expédition authentifié est préférable; pour un premier essai, vérifie au moins une adresse d’expéditeur à laquelle tu as accès. Les e-mails peuvent arriver dans les courriers indésirables. L’offre gratuite Brevo est actuellement limitée à 300 envois par jour et ajoute la mention « Sent with Brevo ».

Après avoir renseigné `.env`, reconstruis l’API et envoie un message de diagnostic vers une boîte que tu peux lire :

```bash
docker compose up --build -d api
docker compose exec api python -m backend.services.brevo_check ton-adresse@gmail.com
```

`Brevo OK` signifie que Brevo a accepté la demande; vérifie la boîte de réception, les indésirables et les journaux transactionnels Brevo pour confirmer la livraison. Une panne affiche le statut HTTP et le message de refus. Après ce diagnostic, teste `POST /api/v1/auth/register` dans Swagger avec une adresse destinataire accessible. La personne reçoit le lien de confirmation; le compte reste en attente jusqu’à la confirmation de l’adresse puis l’approbation par un administrateur. Le message d’activation est ensuite envoyé à l’adresse confirmée. Une panne d’envoi ne transforme pas l’inscription en erreur HTTP : elle est journalisée et l’administrateur peut faire renvoyer le lien.

Le relais SMTP reste disponible avec `MAIL_BACKEND=smtp` et ses variables `SMTP_*`. La commande `python -m backend.services.smtp_check adresse@example.org` teste uniquement SMTP; pour Brevo, utilise `backend.services.brevo_check`. Dans les tests applicatifs, la fixture `outbox` remplace l’envoi réel.

### Contrôles de production, limites et sauvegardes

Au démarrage avec `APP_ENV=production`, la configuration rejette les valeurs de développement :

- `JWT_SECRET_KEY` doit être une valeur aléatoire propre à l’environnement, longue d’au moins 32 caractères; les marqueurs de clé exemple/développement sont refusés.
- `AUTH_COOKIE_SECURE=true` est obligatoire.
- `FRONTEND_BASE_URL` doit utiliser HTTPS et être une adresse publique. `CORS_ORIGINS` doit contenir uniquement les origines HTTPS du frontend et, si nécessaire, du domaine Swagger autorisé.
- `MAIL_BACKEND` doit être `brevo` ou `smtp`. Brevo exige `BREVO_API_KEY` et un expéditeur valide. SMTP exige un expéditeur et TLS (`SMTP_STARTTLS=true` ou `SMTP_SSL=true`).
- `RATE_LIMIT_ENABLED` ne peut pas être désactivé en production.

Exemple des valeurs à configurer comme secrets/variables sur Render (remplace chaque valeur fictive) :

```dotenv
APP_ENV=production
JWT_SECRET_KEY=<clé aléatoire unique de 48 caractères ou plus>
AUTH_COOKIE_SECURE=true
FRONTEND_BASE_URL=https://mnemia-frontend.example
CORS_ORIGINS=https://mnemia-frontend.example
RATE_LIMIT_CLIENT_IP_HEADER=cf-connecting-ip
MAIL_BACKEND=brevo
MAIL_FROM=MNEMIA <no-reply@domaine-expediteur-verifie.org>
BREVO_API_KEY=<clé API Brevo>
```

`example` dans l’URL ci-dessus est un exemple à remplacer par le domaine réellement déployé. La clé JWT se génère avec `python3 -c 'import secrets; print(secrets.token_urlsafe(48))'`. Ne colle pas ces secrets dans Git ni dans le frontend.

Les limites sont partagées entre les processus FastAPI via Redis. Un petit middleware limite les POST d’import avant que FastAPI ne lise le formulaire multipart; l’endpoint ajoute ensuite une limite par compte connecté. Les valeurs par défaut sont :

| Opération | Limite par IP | Limite par identifiant | Fenêtre |
|---|---:|---:|---:|
| Connexion | 30 | 10 par e-mail | 15 min |
| Inscription | 5 | 3 par e-mail | 1 h |
| Renvoi de confirmation et mot de passe oublié | 10 | 3 par e-mail | 1 h |
| Import et relance | 30 | 10 par compte du personnel | 1 h |

Un dépassement renvoie `429` et `Retry-After`. Redis indisponible renvoie `503` sur ces opérations et rend `/health/ready` non prêt; l’API échoue ainsi de façon fermée au lieu de désactiver silencieusement la protection. Les valeurs se règlent avec les variables `*_RATE_LIMIT_*` de `.env.example`. Les identifiants e-mail/compte sont hachés avant d’entrer dans Redis. En local, `RATE_LIMIT_CLIENT_IP_HEADER=socket` prend l’adresse de la connexion. Sur Render, la configuration de production exige `RATE_LIMIT_CLIENT_IP_HEADER=cf-connecting-ip` et utilise l’IP fournie par Cloudflare/Render; le backend ignore `X-Forwarded-For`, dont le premier élément peut être fourni par le client. Ce réglage correspond aux requêtes publiques passées par le proxy Render; un appel direct via le réseau privé doit définir un chemin de proxy fiable avant d’utiliser des limites par IP.

Le Dockerfile écoute sur `PORT` lorsqu’il est fourni par l’hébergeur (Render), et sur 8000 en local.

Pour le Docker Compose local, les scripts sauvegardent la base PostgreSQL et le volume privé `document-files`. Ils mettent l’API et le worker en pause pour prendre une copie cohérente, puis les redémarrent s’ils tournaient avant l’opération :

```bash
backend/scripts/backup_compose.sh
backend/scripts/verify_compose_backup.sh backend/var/backups/AAAAmmjjTHHMMSSZ
```

La vérification contrôle les sommes SHA-256, restaure le dump PostgreSQL dans une base temporaire de contrôle, puis extrait l’archive de fichiers dans un répertoire temporaire. Elle ne modifie pas la base active ni le volume des PDF. Par défaut, les archives se trouvent sous `backend/var/backups` (ignoré par Git) avec des permissions privées; `MNEMIA_BACKUP_DIR` peut choisir un autre dossier.

Le script lance une sauvegarde à la demande; programme-le avec cron ou systemd pour automatiser la fréquence et la rotation. Les copies de production Neon/Render doivent être planifiées dans l’environnement hébergé, car ces scripts pilotent les volumes Docker locaux.

Pour une vraie restauration, commence par vérifier le dossier puis exécute la commande destructive avec le marqueur explicite :

```bash
backend/scripts/verify_compose_backup.sh backend/var/backups/AAAAmmjjTHHMMSSZ
MNEMIA_RESTORE_CONFIRM=RESTORE backend/scripts/restore_compose.sh backend/var/backups/AAAAmmjjTHHMMSSZ
```

La restauration remplace complètement la base Compose et les PDF privés actuels. Les archives contiennent des données personnelles et des mémoires : limite leur accès et chiffre toute copie conservée hors de la machine. Ces scripts concernent uniquement le Compose local; pour Render/Neon, configure des sauvegardes compatibles avec leur PostgreSQL et le stockage de fichiers réellement utilisé, puis teste périodiquement une restauration isolée.

Compose vérifie le worker avec `backend.worker_health` : PostgreSQL, Redis et une réponse Celery doivent être joignables. Redis dispose aussi de son propre `PING`, tandis que `/health/ready` vérifie PostgreSQL et Redis pour l’API. Un worker `unhealthy` signale qu’au moins une de ces dépendances ou le contrôle Celery ne répond plus.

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

Les tests utilisent un fichier SQLite temporaire pour tester rapidement le seeder, les relations, le login, l’héritage des rôles, le verrouillage après cinq échecs et la protection CSRF. PostgreSQL avec pgvector reste la base d’exécution réelle; les migrations doivent aussi être appliquées et vérifiées sur une base PostgreSQL de développement avant partage.

## Chatbot documentaire (RAG) — Cloudflare, OpenRouter ou Ollama + FastEmbed

Le chatbot est intégré à FastAPI (`services/chatbot/` et `api/routers/chatbot.py`). Render utilise Cloudflare Workers AI pour la génération en ligne; OpenRouter reste disponible et Ollama sert au développement local. FastEmbed calcule localement les vecteurs. PostgreSQL/pgvector conserve les passages et vecteurs.

Le modèle configuré dans Render est `@cf/zai-org/glm-4.7-flash`, un modèle multilingue adapté aux échanges et disponible via l’API Workers AI. L’offre gratuite Cloudflare alloue 10 000 Neurons par jour à tout le compte. Ce plafond est partagé et les requêtes échouent lorsqu’il est dépassé; Cloudflare documente aussi des `429` quand la capacité est temporairement saturée. Le service est donc mieux adapté à un pilote hébergé qu’un modèle local dans le service API, mais ne garantit pas une réponse à chaque instant. Références : [modèle GLM-4.7-Flash](https://developers.cloudflare.com/workers-ai/models/glm-4.7-flash/), [tarifs et allocation gratuite](https://developers.cloudflare.com/workers-ai/platform/pricing/), [erreurs de capacité et de quota](https://developers.cloudflare.com/workers-ai/platform/errors/).

### Variante OpenRouter

Le modèle principal est `google/gemma-4-31b-it:free`. Les modèles de secours sont `z-ai/glm-5.3:free` puis `nvidia/nemotron-3-ultra-550b-a55b:free` : ils viennent de fournisseurs différents du modèle principal afin qu'une limitation de Google ne neutralise pas tous les essais de secours. Ils restent gratuits et la configuration refuse tout modèle de secours sans suffixe `:free`. Le niveau de raisonnement demandé est `low` et le routage exige des endpoints compatibles avec les paramètres envoyés. OpenRouter peut alors essayer un modèle de secours après une erreur du modèle principal, mais aucun fournisseur gratuit ne garantit une disponibilité continue; une réponse de secours peut aussi avoir un style différent. Les variantes gratuites sont soumises à une limite publiée de 20 requêtes/minute et 50/jour, et les tentatives échouées comptent dans le plafond journalier. Consulte la [fiche Gemma 4 31B](https://openrouter.ai/google/gemma-4-31b-it:free), la [fiche GLM 5.3 gratuit](https://openrouter.ai/z-ai/glm-5.3:free), la [fiche Nemotron 3 Ultra gratuit](https://openrouter.ai/nvidia/nemotron-3-ultra-550b-a55b:free), les [modèles gratuits](https://openrouter.ai/collections/free-models) et les [limites OpenRouter](https://openrouter.ai/docs/api_reference/limits).

FastEmbed utilise `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, modèle multilingue à 384 dimensions. La dépendance est épinglée à `fastembed==0.10.0` sous Python 3.12; les poids sont conservés dans le volume `fastembed-model-cache`. Le modèle tronque les entrées longues autour de 128 tokens : les passages sont découpés avec son tokenizer et une limite prudente de 112 tokens.

### Flux et confidentialité

1. Le PDF reste dans le stockage privé MNEMIA. Pour un PDF numérique, `pypdf` extrait localement le texte page par page. Le backend découpe ce texte et FastEmbed calcule les vecteurs localement; PostgreSQL/pgvector conserve passages, pages et profil d’index.
2. À chaque question, l’API vérifie les droits sur le mémoire, retrouve seulement ses passages et envoie au fournisseur choisi la question, l’historique récent et ces extraits — jamais le PDF brut. Les passages quittent l’installation MNEMIA avec Cloudflare ou OpenRouter. Le backend interdit leur envoi depuis les mémoires confidentiels et sous embargo actif. N’utilise que des documents dont la transmission est autorisée. La mention « Zero data retention » du modèle Cloudflare est une propriété annoncée par le fournisseur, pas une garantie que les données restent dans l’établissement.
3. Si aucun fournisseur gratuit ne satisfait cette règle, l’appel échoue plutôt que de relâcher la protection. Essaie un autre modèle gratuit ou utilise Ollama localement.
4. Le modèle reçoit la consigne de répondre à partir des passages retrouvés et de citer les pages. Le backend retire les citations inconnues; s’il omet le format de citation, l’API conserve sa réponse et ajoute les pages des passages retrouvés. Cela réduit les réponses perdues à cause d’un format oublié sans garantir la vérité : vérifie chaque réponse dans le PDF.
5. Un PDF scanné renvoie `ocr_required`. Le backend ne fait pas l’OCR : l’axe 1, ou un OCR de test, doit transmettre le texte reconnu page par page à `index-pages`.

Changer le modèle d’embeddings ou le découpage crée un profil d’index distinct. Après un changement de ce type, réindexe le PDF; aucune migration Alembic n’est requise.

### Lancer avec Docker et OpenRouter (option)

À la racine du dépôt, copie `.env.example` vers `.env` si nécessaire. Crée un compte OpenRouter et une clé sur [openrouter.ai/keys](https://openrouter.ai/keys). Dans `.env`, ajoute la clé sans guillemets :

```dotenv
CHAT_PROVIDER=openrouter
OPENROUTER_API_KEY=ta_cle_openrouter
OPENROUTER_CHAT_MODEL=google/gemma-4-31b-it:free
OPENROUTER_FALLBACK_MODELS=z-ai/glm-5.3:free,nvidia/nemotron-3-ultra-550b-a55b:free
OPENROUTER_REASONING_EFFORT=low
OPENROUTER_DENY_PROVIDER_DATA_COLLECTION=true
EMBEDDING_PROVIDER=fastembed
FASTEMBED_MODEL=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
```

Ne partage pas la clé, ne la colle pas dans Swagger ou dans le frontend, et ne committe jamais `.env`. Après modification, reconstruis l’image API :

```bash
docker compose config --quiet
docker compose up --build -d api
docker compose ps
docker compose logs --tail=100 api
```

Compose démarre PostgreSQL, Redis puis l’API. Les migrations et le seeder s’exécutent au démarrage. FastEmbed télécharge ses poids à la première indexation; il faut Internet et quelques centaines de Mo libres. Swagger : `http://127.0.0.1:8000/docs`.

### Lancer sans Docker

Depuis la racine, active le venv et installe les dépendances :

```bash
source backend/.venv/bin/activate
python -m pip install -r backend/requirements.txt
```

Il faut PostgreSQL avec pgvector et Redis démarrés. Dans `.env`, configure `DATABASE_URL`, un fournisseur de chat et `EMBEDDING_PROVIDER=fastembed`. Pour OpenRouter, configure aussi `OPENROUTER_API_KEY`; pour Cloudflare, `CLOUDFLARE_ACCOUNT_ID` et `CLOUDFLARE_API_TOKEN`. Puis lance :

```bash
alembic -c backend/alembic.ini upgrade head
python -m backend.db.seed
uvicorn backend.api.main:app --reload
```

Swagger est disponible à `http://127.0.0.1:8000/docs`. FastEmbed conserve ses poids dans `backend/var/models/fastembed`.

### Tester le pipeline dans Swagger

1. Ouvre `/docs` et connecte-toi avec un compte personnel ou super administrateur. Après `POST /api/v1/auth/login`, exécute `GET /api/v1/auth/csrf`; copie `csrf_token` dans l’en-tête `X-CSRF-Token` des requêtes qui modifient les données.
2. Dans `GET /api/v1/staff/memories`, récupère l’UUID du mémoire qui correspond au PDF. Si sa fiche n’existe pas, crée-la avec `POST /api/v1/staff/memories`.
3. Envoie un PDF numérique à `POST /api/v1/staff/memories/{memory_id}/chat/index-pdf`. Au premier appel, attends le téléchargement local de FastEmbed. Le résultat attendu est `status: "ready"` avec `pages_indexed` et `chunks_indexed` supérieurs à zéro. Si le statut est `ocr_required`, transmets les pages OCR via `POST /api/v1/staff/memories/{memory_id}/chat/index-pages`.
4. Pose une question via `POST /api/v1/memoires/{memory_id}/chat/messages` :

   ```json
   {"question": "Quelle est la problématique principale de ce mémoire ?"}
   ```

   La réponse contient `answer` et `sources` avec les pages et extraits utilisés. Vérifie les citations dans le PDF, puis pose une question dont la réponse n’y figure pas pour vérifier que le chatbot sait s’abstenir.
5. Répète sur les cinq mémoires. Pour évaluer les réponses, note la page de référence, les éléments attendus, les citations correctes, les oublis et les affirmations fausses. Le quota du fournisseur configuré est partagé avec les autres usages du même compte ou de la même clé.

Le frontend transmettra l’identifiant du mémoire ouvert avec chaque question; `sources[].page_number` permet d’ouvrir la page citée dans le lecteur PDF.

### Déploiement en ligne

Le Blueprint Render choisit Cloudflare Workers AI. Configure `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` et laisse `CLOUDFLARE_CHAT_MODEL=@cf/zai-org/glm-4.7-flash`; les embeddings restent locaux via `EMBEDDING_PROVIDER=fastembed`. L’API n’a besoin ni d’Ollama ni de poids de modèle de chat. Pour utiliser OpenRouter à la place, change `CHAT_PROVIDER=openrouter` et configure `OPENROUTER_API_KEY` et les modèles `:free` de `.env.example`. Les deux options ont des limites gratuites et peuvent renvoyer `503`/`429`; elles ne garantissent pas une réponse continue. Les secrets restent dans les variables Render, jamais dans le dépôt ou le frontend.

Ollama en production exige un serveur qui maintient le processus et les modèles disponibles, assez de RAM et de disque, et éventuellement un GPU. Un hébergement gratuit qui s’endort ou manque de mémoire n’est pas un hébergement fiable pour un modèle. Il faut un serveur dédié avec volume persistant, ou une machine Ollama séparée accessible par `OLLAMA_BASE_URL`.

### Dépannage

- `OPENROUTER_API_KEY n’est pas configurée` : vérifie le nom dans `.env`, puis reconstruis l’API avec `docker compose up --build -d api`.
- HTTP 401/403 : clé invalide, révoquée ou accès non autorisé.
- HTTP 402 : modèle ou compte exige un accès payant; vérifie que le nom du modèle finit par `:free`.
- HTTP 503 avec détail de limitation : le modèle ou son fournisseur est temporairement limité; respecte `Retry-After`. Pour OpenRouter, `X-RateLimit-Remaining: 0` signale le quota de la clé; pour Cloudflare, l’allocation gratuite quotidienne ou la capacité du modèle peut être atteinte. Le backend transmet les indicateurs disponibles au frontend.
- Aucun fournisseur admissible : garde la restriction de données pour les mémoires sensibles, choisis un autre modèle gratuit ou passe à Ollama.
- HTTP 503 : fournisseur ou modèle momentanément indisponible. Consulte `docker compose logs --tail=100 api` sans publier de clé ni de texte privé.
- HTTP 409 « pas indexé avec le modèle configuré » : réexécute `index-pdf` après un changement d’embedding ou de découpage.
- `ocr_required` : le PDF n’a pas de couche texte; un OCR doit transmettre le contenu à `index-pages`.

### Variante Ollama locale

Pour que la génération et les embeddings restent locaux, configure `CHAT_PROVIDER=ollama` et `EMBEDDING_PROVIDER=ollama`, puis lance :

```bash
docker compose --profile ollama up --build -d api ollama
docker compose exec ollama ollama pull qwen3:4b-instruct-2507-q4_K_M
docker compose exec ollama ollama pull bge-m3
```

Le tag `qwen3:4b` installé dans l’environnement MNEMIA a renvoyé son raisonnement interne dans le texte de réponse, malgré `think=false`, et a souvent épuisé la limite de sortie avant de répondre. Ce comportement a été reproduit avec le prompt RAG réel. Le tag d’instruction ci-dessus est une alternative publiée par Ollama, mais doit être téléchargé et validé sur la machine avant de considérer le chatbot local comme prêt. La génération locale ne constitue pas une option Render gratuite : elle exige une machine Ollama séparée, des ressources suffisantes et une disponibilité réseau vers cette machine.

Les modèles sont conservés dans le volume `ollama-models`. Prévois de l’espace disque et de la mémoire; le premier chargement peut être lent. Réindexe les mémoires après ce changement de modèle d’embedding. `OLLAMA_MAX_TOKENS` limite la taille de chaque réponse (256 par défaut pour garder un délai raisonnable sur une machine sans GPU). Si Ollama atteint cette limite, l’API conserve seulement les phrases complètes déjà générées; l’utilisateur peut ensuite demander la suite dans la même conversation.

L’indexation pilote du chatbot reste synchrone et limitée à 1 000 passages par appel. Les imports PDF/JPG/PNG, eux, passent par Celery/Redis.
