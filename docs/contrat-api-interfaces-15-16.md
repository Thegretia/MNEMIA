# Contrat API : interfaces 15 (revue de fiche) et 16 (modification d'un mémoire)

Routes attendues par les écrans `/revue/:id`, `/revue/nouveau` et `/memoires/:id/modification`. Le frontend les appelle déjà (`frontend/src/api/memoires.ts`). Elles restent à implémenter dans `backend/`.

Tant qu'elles n'existent pas, le service est désactivé : il n'envoie aucune requête et les écrans affichent « pas encore disponible côté serveur ». Aucune donnée simulée, aucun faux succès. Pour l'activer quand les routes seront livrées : passer `MEMOIRES_SERVER_READY` à `true`, ou lancer Vite avec `VITE_API_ACTIVE="memoires"`.

## Conventions

- Préfixe : `/api`.
- Authentification : `Authorization: Bearer <jeton>` (clé `mnemia.token` dans `localStorage`).
- Accès : rôles `personnel` et `admin`. `restaurer` est réservé à `admin`. Le frontend masque les actions non permises, mais le serveur DOIT refaire ces contrôles.
- Erreurs : `{"detail": {"code": "...", "message": "...", "fields": {...}}}` (format de `api/client.ts`). Le message, en français, est affiché tel quel. `fields` est facultatif : `{ "nom_du_champ": "message" }`, affiché sous le champ concerné.
- Dates : `AAAA-MM-JJ`.

## Objets

**Fiche** (envoyée par le frontend) :

```json
{
  "theme": "…",
  "auteurs": ["Auteur A"],
  "encadrants": ["Encadrant B"],
  "annee": 2026,
  "filiere": "SDIA",
  "resume": "",
  "acces": "normal",
  "embargo_until": null,
  "corriges": ["annee", "encadrants"]
}
```

- Une entrée de liste par auteur ou par encadrant.
- `filiere` : le code de la filière.
- `acces` : `normal`, `confidentiel` ou `embargo`. `embargo_until` est obligatoire et dans le futur si `acces` vaut `embargo`, `null` sinon.
- `corriges` (revue uniquement) : les champs modifiés par rapport à la lecture automatique.

Règles de publication, contrôlées aussi par le serveur : thème non vide (300 caractères au plus), au moins un auteur et un encadrant, année entre 1980 et l'année prochaine, filière obligatoire. Sinon : `422 invalid_fiche` avec `fields`.

**Mémoire** (détail) :

```json
{
  "id": 3,
  "theme": "…", "auteurs": ["…"], "encadrants": ["…"], "annee": 2025,
  "filiere": { "code": "GL", "libelle": "Génie Logiciel", "affichage": "Génie Logiciel" },
  "resume": "…",
  "status": "publie",
  "acces": "embargo", "embargo_until": "2027-06-30",
  "pdf": { "nom": "memoire.pdf", "pages": 62, "taille_octets": 2700000 }
}
```

`status` : `a_verifier`, `publie`, `depublie` ou `archive`.

## Revue de fiche (tâche 15)

| Méthode | Route | Rôle |
|---|---|---|
| GET | `/api/references` | Filières et années proposées (`{"filieres": [{code, libelle, affichage}], "annees": [...]}`). |
| GET | `/api/memoires/{id}/revue` | Fiche proposée, page de garde et zones lues. |
| PUT | `/api/memoires/{id}/revue` | Enregistre un brouillon (Fiche). Pas de contrôle de complétude. Renvoie la revue mise à jour. |
| POST | `/api/memoires/{id}/publier` | `{ "fiche": Fiche, "confirmer_doublon": bool }`. Publie et renvoie le Mémoire. |
| POST | `/api/memoires/{id}/refuser` | `{ "motif": "…" }` (facultatif). La fiche quitte la file et n'est pas publiée. 204. |
| POST | `/api/memoires` | Saisie manuelle complète (`multipart/form-data`) : `pdf` (fichier), `fiche` (Fiche en JSON), `publier` (`true`/`false`). Renvoie le Mémoire (201). |

Réponse de `GET /revue` :

```json
{
  "id": 1,
  "status": "a_verifier",
  "traitement": "termine",
  "confiance": 0.78,
  "page_garde": { "url": "/api/memoires/1/page-garde.png" },
  "doublon": { "id": 6, "theme": "…", "auteurs": [], "encadrants": [], "annee": 2025, "filiere": {}, "resume": "" },
  "champs": {
    "theme":      { "valeur": "…", "etat": "detecte", "message": null, "zone": [0.06, 0.29, 0.88, 0.11] },
    "auteurs":    { "valeur": ["…"], "etat": "detecte", "message": null, "zone": [] },
    "encadrants": { "valeur": ["…"], "etat": "incertain", "message": "Lecture incertaine : vérifiez l'orthographe du nom.", "zone": [] },
    "annee":      { "valeur": 2026, "etat": "corrige", "message": null, "zone": [] },
    "filiere":    { "valeur": null, "etat": "vide", "message": null, "zone": null },
    "resume":     { "valeur": "", "etat": "vide", "message": "Aucune section « Résumé » trouvée dans le PDF : le champ reste vide.", "zone": null }
  },
  "acces": "normal",
  "embargo_until": null
}
```

- `traitement` : `termine` (lecture automatique réussie) ou `non_reconnu`. Pour `non_reconnu`, l'écran passe en saisie manuelle : pas de pastilles d'état, pas d'indice de confiance.
- `etat` : `detecte`, `incertain`, `vide` ou `corrige` (champ corrigé dans un brouillon enregistré). Le frontend passe un champ à « Corrigé » dès qu'on le modifie.
- `zone` : `[x, y, largeur, hauteur]` en fraction de la page de garde (de 0 à 1), ou `null`.
- `confiance` : entre 0 et 1, ou `null`. Elle sert d'aide uniquement, pas de décision.
- `doublon` : le mémoire proche, ou `null`.

| Code | HTTP | Cas |
|---|---|---|
| `not_found` | 404 | Fiche introuvable |
| `invalid_fiche` | 422 | Champs à compléter (`fields`) |
| `doublon_probable` | 409 | Doublon non confirmé : `confirmer_doublon` doit valoir `true` |
| `deja_traitee` | 409 | La fiche n'est plus « à vérifier » |
| `pdf_requis` | 422 | Saisie manuelle sans PDF |

## Modification d'un mémoire (tâche 16)

| Méthode | Route | Rôle |
|---|---|---|
| GET | `/api/memoires/{id}` | Renvoie le Mémoire. |
| PATCH | `/api/memoires/{id}` | Modifie la fiche (thème, auteurs, encadrants, année, filière, résumé). Mêmes règles que la publication. |
| PUT | `/api/memoires/{id}/pdf` | Remplace le PDF (`multipart/form-data`, champ `pdf`). PDF uniquement, 50 Mo au plus. L'ancienne version est conservée et tracée. |
| PUT | `/api/memoires/{id}/acces` | `{ "acces": "embargo", "embargo_until": "2027-06-30" }` |
| POST | `/api/memoires/{id}/depublier` | `publie` → `depublie` |
| POST | `/api/memoires/{id}/republier` | `depublie` → `publie` |
| POST | `/api/memoires/{id}/archiver` | `publie` ou `depublie` → `archive` |
| POST | `/api/memoires/{id}/restaurer` | `archive` → `depublie`. Administrateur seulement. |

Chaque route renvoie le Mémoire à jour.

| Code | HTTP | Cas |
|---|---|---|
| `not_found` | 404 | Mémoire introuvable |
| `invalid_fiche` / `invalid_acces` | 422 | Champs invalides (`fields`) |
| `archive` | 409 | Modification d'un mémoire archivé |
| `transition_invalide` | 409 | Action impossible depuis le statut actuel |
| `forbidden` | 403 | Restauration sans le rôle administrateur |

Le serveur doit inscrire au journal des actions sensibles (tâche 20) : la publication, le refus, le remplacement du PDF, le changement d'accès, la dépublication, l'archivage et la restauration.
