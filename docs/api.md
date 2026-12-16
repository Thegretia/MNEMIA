# API

API FastAPI (`backend/app`), documentation interactive sur `http://localhost:8000/docs`. État : tâches 1 et 2 (authentification).
Détails des règles métier et décisions : [livraison-taches-1-2.md](livraison-taches-1-2.md).

| Méthode | Route | Rôle |
|---|---|---|
| POST | `/api/auth/register` | Crée le compte (statut `pending`) et envoie le lien de confirmation. Réponse identique si l'adresse existe déjà. |
| POST | `/api/auth/confirm-email` | Confirme l'adresse (idempotent, lien valable 48 h). |
| POST | `/api/auth/resend-confirmation` | Renvoie le lien (réponse neutre). |
| POST | `/api/auth/login` | JWT. Erreurs : `invalid_credentials` (+ `remaining_attempts`), `account_locked` (423), `email_not_confirmed`, `account_pending`, `account_disabled`. |
| GET | `/api/auth/me` | Profil de l'utilisateur connecté. |
| GET | `/api/health` | Vérification de disponibilité. |

Format d'erreur uniforme : `{"detail": {"code", "message", "fields?"}}`, messages en français.

> Reste à rédiger (dossier de conception, §18) : routes des tâches 3 à 21, autorisations par rôle.
