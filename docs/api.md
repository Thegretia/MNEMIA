# API — recherche (sous-axe 2.4)

Préfixe `/api/v1`. Authentification par cookie de session (voir `backend/README.md`). Erreurs : `{"detail": {"code", "message"}}`.

## `GET /api/v1/memoires`

Recherche par phrase libre et/ou filtres. **Les droits sont appliqués dans la requête SQL** : `total`, `items` et `/references` ne comptent que ce que l'appelant peut voir.

| Paramètre | Rôle |
|---|---|
| `q` | Phrase libre, 200 caractères max. Années, filières, encadrants et auteurs y sont reconnus et deviennent des filtres. |
| `theme`, `auteur`, `encadrant` | Mots (tous requis ; ordre libre pour les noms). Un filtre sans mot exploitable (ex. `%`) est refusé. |
| `annee` | Entier de 1990 à l'année suivante. |
| `filiere` | Code de filière existant, casse ignorée. |
| `statut` | **Personnel seulement** : `a_verifier`, `publie`, `depublie`, `archive`. |
| `acces` | **Personnel seulement** : `normal`, `confidentiel`, `embargo`. |
| `page`, `page_size` | Défaut 1 et 20 ; `page_size` ≤ 100. |

Un paramètre explicite **remplace** le critère de même famille trouvé dans `q`. Vide = absent.

Réponse `200` : `items[]` (`id, theme, resume, annee, filiere{code,libelle,affichage}, auteurs[], encadrants[], status, acces, embargo_until, created_at, pdf_url`), `total`, `page`, `page_size`, `interpretation{mots_cles, annees, filieres, auteurs, encadrants}` et, **pour le personnel seulement**, `counts{a_verifier, publie, depublie, archive, total}`. Aucune clé de stockage n'est jamais renvoyée ; `pdf_url` pointe vers la route PDF d'un autre lot (null sans PDF prêt).

Tri : score décroissant, puis année décroissante (sans année en dernier), puis `id`. Sans mot-clé : année puis `id`.

Erreurs : `401` non authentifié · `403 forbidden_filter` (statut/accès par un non-personnel, journalisé sans la saisie) · `422 bad_filter` · `422 bad_query` (> 200 caractères).

## `GET /api/v1/references`

`{"filieres": [{code, libelle, affichage}], "annees": [...]}` — filières actives ; années des seules fiches visibles par l'appelant, décroissantes.

# API — stockage privé des documents

Préfixe `/api/v1`. Authentification par cookie de session ; toute route `POST`/`PUT` exige `X-CSRF-Token`. Erreurs : `{"detail": {"code", "message"}}`. Code : `backend/storage/`, `backend/services/documents.py`, `backend/api/routers/documents.py`.

## Principes

| Règle | Mise en œuvre |
|---|---|
| Fichiers hors de toute racine web | Répertoire `STORAGE_ROOT`, jamais servi en statique ; lecture uniquement via l'API. |
| Référence opaque | `storage_key = private/AAAA/MM/<32 hex>` ; aucun nom fourni par l'utilisateur dans le chemin. La clé n'est jamais renvoyée. |
| Contrôle du dépôt | PDF, JPG, PNG ; type lu dans le contenu (signature), extension cohérente, fichier non tronqué, 50 Mo max contrôlés pendant l'écriture. |
| Intégrité | Taille et SHA-256 en base, vérifiés avant de servir. Un fichier altéré ou absent n'est jamais servi. |
| Autorisation à chaque lecture | Règle unique `services/memory_access.check_access` (publication, confidentialité, embargo), la même que la recherche. |
| Remplacement | Nouvelle version (`version + 1`, `replaces_id`) ; l'ancienne passe `archived` et reste conservée. |
| Archivage | Logique et réversible ; restauration réservée à `administrator`. |
| Traçabilité | `audit_logs` : `document.upload`, `document.attach`, `document.replace`, `document.link`, `document.archive`, `document.restore`, `document.read_denied`, `document.read_restricted`, `document.integrity_failure`. |

## `GET /api/v1/memoires/{memory_id}/pdf`

Cible de `pdf_url` renvoyé par la recherche. Paramètre `download=true` pour un téléchargement ; en-tête `Range` pris en charge (PDF.js).

| Situation | Étudiant / enseignant | Personnel (`admin_staff` et héritiers) |
|---|---|---|
| Fiche non publiée | `404 memory_not_found` (existence non révélée) | Lecture (revue) |
| Publiée, accès normal | Lecture du PDF **prêt** (`ready`) | Lecture, y compris un PDF en traitement |
| Confidentielle | `403 access_confidential` | Lecture journalisée |
| Sous embargo | `403 access_embargoed` | Lecture journalisée |

Réponse : `200` (complet) ou `206` (plage), `416` plage hors fichier. En-têtes : `Cache-Control: private, no-store`, `X-Content-Type-Options: nosniff`, `Content-Disposition: inline` (ou `attachment`), `Accept-Ranges: bytes`. CORS expose `Content-Range` et `Accept-Ranges` ; le frontend appelle avec `credentials: "include"`.

## Routes du personnel

| Route | Accès | Entrée | Réponse |
|---|---|---|---|
| `POST /admin/documents` | `admin_staff` | multipart `file`, `kind` (`memory_pdf`/`cover_image`), `memory_id` optionnel | `201 {document, probable_duplicates}` ; rattaché à une fiche → `ready`, sinon `received` (attente de l'import) |
| `GET /admin/documents/{id}` | `admin_staff` | — | Métadonnées (`DocumentRead`) |
| `GET /admin/documents/{id}/content` | `admin_staff` | `Range` optionnel | Flux du fichier, quelle que soit la publication |
| `GET /admin/memories/{id}/documents` | `admin_staff` | — | Historique des versions, `is_current` sur la version servie |
| `PUT /admin/memories/{id}/pdf` | `admin_staff` | multipart `file`, `reason` optionnel | Nouvelle version `ready` |
| `PUT /admin/documents/{id}/memory` | `admin_staff` | `{"memory_id": "…"}` | Document rattaché |
| `POST /admin/documents/{id}/archive` | `admin_staff` | `{"reason": "…"}` optionnel | Document archivé |
| `POST /admin/documents/{id}/restore` | `administrator` | — | Document restauré, redevenu version servie |
| `GET /admin/storage/check` | `administrator` | `verify_hashes=true` optionnel | Cohérence base ↔ disque : fichiers manquants, altérés, orphelins |

`DocumentRead` : `id, memory_id, original_filename, media_type, kind, status, size_bytes, sha256, version, replaces_id, is_temporary, uploaded_by_id, created_at, is_current`.

## Codes d'erreur

| HTTP | `code` | Cause |
|---|---|---|
| 413 | `file_too_large` | Plus de 50 Mo. |
| 422 | `empty_file`, `unsupported_extension`, `unsupported_content`, `extension_mismatch`, `type_not_allowed_for_kind`, `unreadable_file`, `kind_not_allowed` | Fichier refusé ; rien n'est stocké. |
| 404 | `memory_not_found`, `document_not_found`, `pdf_not_available`, `file_missing` | Cible absente, non visible, ou fichier manquant sur disque (journalisé). |
| 403 | `access_confidential`, `access_embargoed` | Fiche publiée mais restreinte. |
| 409 | `memory_already_has_pdf`, `identical_file`, `document_already_linked`, `document_inactive`, `already_archived`, `not_archived` | Opération incohérente avec l'état. |
| 500 | `integrity_error` | Taille ou SHA-256 différents de la base : fichier non servi. |

## Pour les autres lots

- **Import / worker IA** : stocker via `services.documents.upload_document(...)` (jamais d'écriture directe sur disque) ; passer le document en `ready` une fois traité ; lire avec `storage.open(document.storage_key)`.
- **Après un remplacement** : les passages indexés de l'ancienne version sont à recalculer.
- **Sauvegarde / restauration** : vérifier ensuite `GET /admin/storage/check?verify_hashes=true`.
