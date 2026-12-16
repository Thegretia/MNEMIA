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
   └── Redis → Celery        : traitements longs, worker IA à raccorder
```

Le worker IA restera un processus distinct. L’API enregistre un traitement et le délègue à Celery; PostgreSQL conserve l’état durable du traitement. Les embeddings sont séparés des passages et stockent leur nom de modèle et leur dimension. L’index vectoriel spécialisé sera ajouté après le choix du modèle d’embedding, afin de ne pas figer prématurément sa dimension.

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
└── tests/                   # Tests du backend et de ses migrations
```

### Contenu des dossiers

| Dossier | Ce qu’on y met | Fichiers déjà présents / consigne |
|---|---|---|
| `api/` | Adaptation HTTP : paramètres, dépendances, codes de réponse et liaison des routes. | `main.py` crée l’application, installe les middlewares et enregistre les routeurs. `dependencies.py` contient la résolution de l’utilisateur connecté et les contrôles de rôle; la session SQLAlchemy est fournie par `db/session.py`. |
| `api/routers/` | Endpoints regroupés par fonctionnalité; un fichier par domaine lorsque le nombre de routes augmente. | `auth.py` (connexion), `registration.py` (inscription, confirmation, mot de passe oublié), `profile.py` (profil), `admin.py` et `health.py`. Les routes devraient rester courtes et déléguer les règles métier aux services. Enregistrer tout nouveau routeur dans `api/main.py`. |
| `core/` | Configuration globale et mécanismes transversaux qui ne dépendent pas d’un domaine particulier. | `config.py` lit `.env` et les variables d’environnement; `security.py` gère le hachage des mots de passe et les jetons. N’y placer ni routes ni modèles métier. |
| `db/` | Tout ce qui concerne la persistance et les outils de base de données. | `base.py` définit la base ORM, les UUID et les horodatages; `session.py` crée les moteurs et sessions; `seed.py` initialise les rôles et le super administrateur; `export_schema.py` génère le snapshot SQL; `schema.sql` est le résultat généré, à ne pas modifier à la main. |
| `db/models/` | Classes SQLAlchemy, colonnes, contraintes et relations persistées en base. | `identity.py` pour comptes/rôles, `catalog.py` pour mémoires/personnes/passages, `ingestion.py` pour documents/imports/traitements, `assistant.py` pour conversations, `audit.py` pour audit/notifications. Enregistrer chaque nouveau module modèle dans `models/__init__.py`. |
| `domain/` | Types et règles métier indépendants de FastAPI et de SQLAlchemy. | `enums.py` définit les statuts et catégories partagés. Ajouter ici les règles pures qui n’ont pas besoin d’accéder à la base ou au réseau. |
| `schemas/` | Modèles Pydantic utilisés pour valider les requêtes et façonner les réponses JSON. | `auth.py` contient les contrats d’authentification et de lecture utilisateur. Créer ou compléter un schéma plutôt que de renvoyer directement un objet SQLAlchemy. |
| `services/` | Cas d’usage : orchestration des règles, contrôles métier et opérations réutilisables par plusieurs routes. | `roles.py` calcule les rôles effectifs par héritage; `accounts.py` porte les règles des comptes; `email.py` envoie les e-mails; `audit.py` écrit le journal des actions sensibles. Les opérations catalogue, import et traitement IA pourront être ajoutées dans des modules dédiés ici. |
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
| `AcademicYear`, `Teacher` | Listes de référence gérées par l’administrateur; un enseignant relie une `Person` et, éventuellement, un compte `User`. |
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
- Redis sera utilisé lorsque les tâches Celery seront raccordées; le service est déjà présent dans Compose.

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

Le Compose racine lance PostgreSQL/pgvector, Redis et l’API. L’API attend que les services soient prêts, applique les migrations et lance le seeder avant de démarrer Uvicorn.

```bash
cp .env.example .env
# Édite .env : remplace les valeurs CHANGE_ME et choisis les mots de passe.
docker compose up --build -d
docker compose logs -f api
```

Swagger reste disponible sur <http://127.0.0.1:8000/docs>. Si PostgreSQL Desktop utilise déjà le port hôte 5432, définis `POSTGRES_PORT=5433` dans `.env`. L’API dans Docker continuera à joindre le service `db` sur son port interne 5432.

Les données persistent dans les volumes Docker `db-data` et `document-files`. Le mot de passe du super admin vient de `SEED_SUPERADMIN_PASSWORD`; remplace la valeur exemple avant le premier lancement. Aucun identifiant de connexion par défaut n’est inscrit dans le code.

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
| `POST /api/v1/auth/register` | Public | BF01 : inscription étudiant (matricule) ou enseignant (grade); compte `pending`. |
| `POST /api/v1/auth/email/confirm` | Public (jeton e-mail) | BF02 : confirme l’adresse; le compte reste `pending` jusqu’à validation. |
| `POST /api/v1/auth/email/resend-confirmation` | Public | Renvoie le lien de confirmation (réponse identique si l’adresse est inconnue). |
| `POST /api/v1/auth/password/forgot` | Public | BF03 : envoie un lien de réinitialisation (réponse identique si l’adresse est inconnue). |
| `POST /api/v1/auth/password/reset` | Public (jeton e-mail) | BF03 : nouveau mot de passe, sessions fermées, blocage levé. |
| `GET /api/v1/profile` | Session | BF05 : consulter son profil (matricule, grade, rôles, confirmation). |
| `PATCH /api/v1/profile` | Session + CSRF | BF05 : modifier nom, matricule ou grade. |
| `POST /api/v1/profile/password` | Session + CSRF | BF05 : changer son mot de passe; les autres sessions sont fermées. |

Les routes catalogue/import seront ajoutées par les prochains chantiers à partir des mêmes modèles et contrats.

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

### Envoi des e-mails

Par défaut, `MAIL_BACKEND=console` : l’e-mail et son lien sont écrits dans les journaux de l’API (`docker compose logs -f api`). Cela permet de tester la confirmation et la réinitialisation dans Swagger sans serveur de messagerie. Pour un envoi réel :

```dotenv
MAIL_BACKEND=smtp
MAIL_FROM=MNEMIA <no-reply@ton-domaine.org>
SMTP_HOST=smtp.ton-fournisseur.org
SMTP_PORT=587
SMTP_USERNAME=...
SMTP_PASSWORD=...
SMTP_STARTTLS=true   # ou SMTP_SSL=true avec le port 465
FRONTEND_BASE_URL=https://adresse-du-frontend
```

Les e-mails partent en tâche de fond : une panne SMTP est journalisée mais ne fait pas échouer l’inscription. Dans les tests, la fixture `outbox` remplace l’envoi et conserve les messages.

### Administration, listes de référence, statistiques et journal

Toutes les écritures demandent l’en-tête `X-CSRF-Token`. Les refus sont vérifiés par le serveur (401 sans session, 403 pour un rôle insuffisant) et chaque écriture ajoute une entrée au journal `audit_logs`.

| Méthode et route | Accès | Rôle |
|---|---|---|
| `GET /api/v1/admin/users` | Administrateur | Liste paginée des comptes; filtres `status`, `role`, `q`. |
| `GET /api/v1/admin/users/{id}` | Administrateur | Détail d’un compte, rôles attribués et hérités. |
| `POST /api/v1/admin/users/staff` | Administrateur | Crée un compte actif du personnel (`admin_staff` par défaut). |
| `POST /api/v1/admin/users/{id}/validate` | Administrateur | Active un compte en attente; adresse confirmée ou `force=true`. |
| `POST /api/v1/admin/users/{id}/deactivate` | Administrateur | Désactive et révoque les sessions ouvertes. |
| `POST /api/v1/admin/users/{id}/reactivate` | Administrateur | Réactive un compte désactivé. |
| `POST /api/v1/admin/users/{id}/unlock` | Administrateur | Lève le blocage après cinq échecs de connexion. |
| `DELETE /api/v1/admin/users/{id}` | Administrateur | Supprime un compte sans import; sinon il faut le désactiver. |
| `POST /api/v1/admin/users/{id}/roles` | Administrateur | Attribue un rôle (`{"role_code": "teacher"}`). |
| `DELETE /api/v1/admin/users/{id}/roles/{role_code}` | Administrateur | Retire un rôle; l’attribution reste dans l’historique. |
| `GET /api/v1/admin/audit-logs` | Administrateur | Journal des actions sensibles, filtrable et paginé. |
| `GET /api/v1/admin/audit-logs/actions` | Administrateur | Types d’action présents dans le journal. |
| `GET /api/v1/references/{programs,years,teachers}` | Session | Listes actives; `include_inactive=true` pour la gestion. |
| `POST /api/v1/references/{programs,years,teachers}` | Administrateur | Ajoute une filière, une année ou un enseignant. |
| `PATCH /api/v1/references/{type}/{id}` | Administrateur | Modifie, désactive (`is_active: false`) ou réactive. |
| `DELETE /api/v1/references/{type}/{id}` | Administrateur | Supprime une entrée jamais utilisée par un mémoire. |
| `GET /api/v1/stats/overview` | Personnel administratif | Statistiques par année, filière, encadrant, état; comptes et traitements. |

Règles de gestion appliquées :

- pas d’élévation de privilèges : un rôle de gestion (`admin_staff`, `administrator`, `super_admin`) ne peut être attribué ou retiré que par quelqu’un qui le possède;
- seul un super administrateur agit sur le compte d’un autre super administrateur, et il en reste toujours un actif;
- un administrateur ne peut ni se désactiver, ni se supprimer, ni se retirer ses droits de gestion;
- un compte garde au moins un rôle;
- une filière, une année ou un enseignant déjà cité par des mémoires se désactive au lieu d’être supprimé;
- un enseignant ajouté est rattaché à la personne déjà lue comme encadrant (même nom normalisé) et peut être lié à son compte `teacher`.

La migration `0002_reference_lists` ajoute les tables `academic_years` et `teachers`.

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
