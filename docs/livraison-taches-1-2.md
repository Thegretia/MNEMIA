# Livraison des tâches 1 et 2 (Teuda) : espace public

> Numérotation des tâches : voir « Interfaces et fonctionnalités associées » (21 écrans). Les commandes ci-dessous se lancent depuis la racine du dépôt.

Front **React 18 + TypeScript + Vite (PWA)**, backend **FastAPI + SQLAlchemy** (SQLite par défaut, PostgreSQL possible via `DATABASE_URL`).

## Livraison : tâches 1 et 2 (espace public)

| Tâche | Écrans | Maquettes respectées |
|---|---|---|
| 1. Connexion | Connexion, erreur « Encore N essais », **compte bloqué** (5 échecs), **compte en attente** | connexion, erreur, pages d'état |
| 2. Inscription | Formulaire (Étudiant/Enseignant), envoi du lien, **adresse confirmée** | inscription, confirmation |

Le cadre de navigation (barre du haut, barre du bas selon le rôle, menu latéral, installation PWA) est livré car il est commun à tous les écrans connectés. Les écrans des autres tâches sont des emplacements réservés (« non encore livré ») pour que la navigation reste fonctionnelle.

## Démarrage

```bash
# Backend (http://localhost:8000, doc interactive : /docs)
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m app.seed                 # comptes de démonstration (dev uniquement)
uvicorn app.main:app --reload --port 8000

# Frontend (http://localhost:5173, proxy /api → :8000)
cd frontend
npm install
npm run dev
```

Comptes de démo (mot de passe `Mnemia2026x`) : `personnel@enspd-udo.cm`, `admin@enspd-udo.cm`, `line.ngobassa.valide@enspd-udo.cm` (étudiante), `mbarga@enspd-udo.cm` (enseignant).

**Parcours complet en local** : « Créer un compte » → récupérer le lien dans les logs du backend ou sur `GET /api/dev/outbox` (dev uniquement) → ouvrir le lien → se connecter (affiche « compte en attente ») → valider le compte avec `python -m app.cli validate adresse@exemple.cm` (en attendant l'écran Comptes et rôles, tâche 18) → se connecter.

Tests : `cd backend && pytest` — Build front : `cd frontend && npm run build`.

## API (tâches 1 et 2)

| Méthode | Route | Rôle |
|---|---|---|
| POST | `/api/auth/register` | Crée le compte (statut `pending`) et envoie le lien. Réponse identique si l'adresse existe déjà (pas d'énumération de comptes). |
| POST | `/api/auth/confirm-email` | Confirme l'adresse (idempotent). Lien valable 48 h. |
| POST | `/api/auth/resend-confirmation` | Renvoie le lien (réponse neutre). |
| POST | `/api/auth/login` | JWT. Erreurs : `invalid_credentials` (+ `remaining_attempts`), `account_locked` (423), `email_not_confirmed`, `account_pending`, `account_disabled`. |
| GET | `/api/auth/me` | Profil de l'utilisateur connecté. |

Format d'erreur uniforme : `{"detail": {"code", "message", "fields?"}}`, messages en français.

## Règles métier implémentées
- Blocage de 15 min après 5 échecs consécutifs, **par adresse** (existante ou non), même si le bon mot de passe est ensuite saisi. Réglable : `MAX_FAILED_LOGINS`, `LOCK_MINUTES`.
- Un compte ne peut se connecter que si l'adresse est confirmée **et** le compte validé par l'administration.
- Mot de passe : 8 à 72 caractères, au moins une lettre et un chiffre (bcrypt, coût 12).
- Un utilisateur inscrit reçoit le rôle correspondant à son profil ; les rôles peuvent se cumuler (`roles` est une liste).

## Décisions à connaître
- **Jeton** : JWT Bearer conservé dans `localStorage`. Pour un durcissement (XSS), passer à un cookie `HttpOnly` + `SameSite` côté FastAPI.
- **État ajouté** : après « Créer mon compte », l'écran « Vérifiez votre boîte mail » n'existe pas dans les maquettes ; il reprend le style de la page de confirmation.
- **Logo** : pictogramme redessiné en SVG (`src/components/Logo.tsx`, `public/favicon.svg`) à remplacer par le fichier officiel de la charte. Les icônes PWA sont celles du dépôt main.
- **Polices** : Manrope (charte graphique), embarquée via `@fontsource-variable/manrope` donc sans ressource externe ; repli Helvetica/Arial. *(Fusion : la livraison d'origine utilisait Helvetica/Arial.)*
- **Base** : `create_all` au démarrage ; prévoir Alembic dès que le schéma évolue.
- **E-mails** : sans `SMTP_HOST`, ils sont journalisés (et visibles via `/api/dev/outbox` hors production).
