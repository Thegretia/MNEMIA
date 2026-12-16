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

# Import et gestion des mémoires (tâches 13 et 14)

Les routes utilisées par les écrans **Import** (tâche 13) et **Gestion des mémoires** (tâche 14) sont décrites ci-dessous. Le frontend les appelle déjà ; elles restent à implémenter dans `backend/`.

## Conventions

- Préfixe : `/api`. En développement, Vite redirige `/api` vers `http://localhost:8000` (`frontend/vite.config.ts`).
- Authentification : en-tête `Authorization: Bearer <jeton>`. Le frontend lit le jeton dans `localStorage`, clé `mnemia.token`.
- Autorisation : personnel administratif et administrateur, sauf `/api/references` (tout utilisateur connecté). Le contrôle se fait côté serveur.
- Erreurs : `{"detail": {"code": "...", "message": "..."}}`. Le message, en français, est affiché tel quel.

## Import

| Méthode | Route | Rôle |
|---|---|---|
| POST | `/api/imports` | Dépose un lot (`multipart/form-data`, champ `files` répété). Renvoie le lot (201). |
| GET | `/api/imports/latest` | Dernier lot de l'utilisateur, ou `null`. Interrogée toutes les 1,5 s tant que `finished` vaut `false`. |
| POST | `/api/imports/files/{id}/retry` | Relance un fichier échoué et renvoie ce fichier. Ne crée jamais de seconde fiche. |

Lot :

```json
{
  "id": 1,
  "created_at": "2026-12-15T10:00:00",
  "total": 1,
  "finished": true,
  "counts": { "recu": 0, "en_attente": 0, "en_cours": 0, "termine": 1, "non_reconnu": 0, "echoue": 0 },
  "rejected": [{ "filename": "notes.docx", "reason": "format non autorisé : PDF, JPG ou PNG uniquement" }],
  "files": [
    { "id": 1, "filename": "memoire.pdf", "size_bytes": 1048576, "status": "termine", "progress": 100, "message": "", "memoire_id": 12 }
  ]
}
```

- `created_at` est en UTC.
- `total` et `files` ne comptent que les fichiers acceptés ; les refus sont dans `rejected`, avec leur motif.
- `finished` vaut `true` quand tous les fichiers sont `termine`, `non_reconnu` ou `echoue`.
- Le frontend contrôle l'extension, le fichier vide et la taille (50 Mo). Le serveur refait ces contrôles et vérifie en plus le contenu réel et la lisibilité.
- L'e-mail de fin d'import est envoyé par le serveur.

| Code d'erreur | HTTP | Cas |
|---|---|---|
| `no_files` | 422 | Aucun fichier envoyé |
| `too_many_files` | 422 | Trop de fichiers dans le lot |
| `not_found` | 404 | Lot ou fichier introuvable |
| `not_retryable` | 409 | Le fichier n'est pas en échec |

## Gestion des mémoires

| Méthode | Route | Rôle |
|---|---|---|
| GET | `/api/memoires` | Toutes les fiches, quel que soit leur statut. |
| GET | `/api/references` | Filières et années proposées dans les filtres. |

Paramètres de `/api/memoires`, tous facultatifs et combinables :

| Paramètre | Valeurs |
|---|---|
| `statut` | `a_verifier`, `publie`, `depublie`, `archive` |
| `q` | Recherche dans le thème, les auteurs et les encadrants |
| `annee` | Année |
| `filiere` | Code de la filière |
| `acces` | `normal`, `confidentiel`, `embargo` |
| `page`, `page_size` | À partir de 1 ; 20 fiches par page |

```json
{
  "items": [
    {
      "id": 12, "theme": "...", "auteurs": ["..."], "encadrants": ["..."], "annee": 2025,
      "filiere": { "code": "SDIA", "libelle": "Science des données et IA", "affichage": "SDIA" },
      "status": "a_verifier", "acces": "normal", "embargo_until": null,
      "doublon_probable": false, "created_at": "2026-12-15T10:00:00"
    }
  ],
  "total": 1, "page": 1, "page_size": 20,
  "counts": { "a_verifier": 1, "publie": 0, "depublie": 0, "archive": 0, "total": 1 }
}
```

`total` tient compte des filtres ; `counts` porte sur tout le catalogue. Un filtre invalide renvoie `bad_filter` (422). `/api/references` renvoie `{"filieres": [...], "annees": [2026, 2025]}`.
