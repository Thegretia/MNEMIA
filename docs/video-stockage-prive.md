# Vidéo explicative : stockage privé et consultation sécurisée des PDF

Durée visée : **6 minutes environ**. Format : capture d'écran avec ta voix (OBS Studio ou la Xbox Game Bar de Windows avec `Win + Alt + R`).

## Préparation, avant d'enregistrer

1. Lancer la démo (Windows, sans Docker ni PostgreSQL : base SQLite locale), depuis la racine du dépôt :

   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\demo-locale.ps1 -Reinitialiser
   ```

   Avec Docker, à la place :

   ```powershell
   docker compose up --build -d
   docker compose exec api python -m backend.db.demo_storage --fichiers /tmp/demo
   docker compose cp api:/tmp/demo .\demo-fichiers
   ```

   La 2ᵉ commande affiche les comptes et les identifiants dans le terminal : les copier tout de suite, car `demo-comptes.txt` n'est créé que par le script PowerShell. La 3ᵉ copie les PDF de démonstration du conteneur vers le dossier `demo-fichiers` de ton ordinateur, pour pouvoir les envoyer depuis Swagger.

2. Le script affiche les **mots de passe** des comptes super admin, étudiant et agent, ainsi que les **identifiants** des trois mémoires publiés (normal, confidentiel, sous embargo). Tout est aussi enregistré dans `backend\var\demo-comptes.txt`. Garder ce fichier ouvert, hors de l'image.
3. Les trois fichiers de la démo sont créés dans `backend\var\demo-fichiers` : `memoire-v1.pdf`, `memoire-v2.pdf` et `faux.pdf` (un texte renommé en `.pdf`).
4. Ouvrir dans le navigateur : `http://127.0.0.1:8000/docs` (Swagger) et l'éditeur de code sur `backend/`.
5. Pour les requêtes d'écriture dans Swagger, il faut le champ `X-CSRF-Token`. Après la connexion, copier la valeur du cookie `mnemia_csrf` : `F12` → Application → Cookies.

---

## Scène 1 : contexte (0:00 – 0:30)

**À l'écran** : page 1 du dossier de conception, puis l'arborescence `backend/`.

**À dire** :
> « Dans le projet MNEMIA, je travaille sur le back-end. Ma tâche : mettre en place le stockage privé des PDF, leur consultation sécurisée, leur remplacement et la gestion de leurs références. Règle centrale : tout accès à un fichier doit vérifier les autorisations côté serveur. »

## Scène 2 : architecture (0:30 – 1:30)

**À l'écran** : ce schéma, dessiné ou affiché.

```
Navigateur (PDF.js)
     │  GET /api/v1/memoires/{id}/pdf   (cookie de session)
     ▼
API ── 1. Qui es-tu ?            → session valide, sinon 401
    ── 2. As-tu le droit ?       → publication, confidentialité, embargo
    ── 3. Le fichier est intact ? → taille + SHA-256 comparés à la base
    ── 4. Diffusion en flux       → 200 complet ou 206 par morceaux
     │
     ├── PostgreSQL : storage_key, taille, SHA-256, version, statut
     └── Stockage privé (disque hors web) : private/2026/12/<32 caractères>
```

**À dire** :
> « Les fichiers ne sont jamais servis directement. Ils sont rangés dans un dossier privé, sous un nom opaque généré par le serveur. La base ne garde que la référence, la taille et l'empreinte SHA-256. Pour lire un PDF, il faut passer par l'API, qui contrôle l'identité, puis les droits, puis l'intégrité du fichier. »

## Scène 3 : le code (1:30 – 3:00)

Montrer quatre fichiers, environ 20 secondes chacun :

| Fichier | Ce qu'il faut pointer |
|---|---|
| `backend/storage/local.py` | `KEY_PATTERN` et `_path()` : une clé mal formée comme `../../` est refusée. `save()` écrit dans un fichier temporaire puis renomme : jamais de fichier à moitié écrit. La limite de 50 Mo est contrôlée pendant l'écriture. |
| `backend/domain/file_types.py` | Le type est lu dans le contenu (`%PDF-`, signature PNG/JPEG) et non dans le nom. Un `.exe` renommé en `.pdf` est refusé. |
| `backend/services/memory_access.py` (règle commune de l'équipe) | `check_access` : la même règle sert à la recherche et au PDF. Non publié → 404, confidentiel → 403, embargo → 403 ; le personnel administratif peut tout relire pour la revue. |
| `backend/services/documents.py` | `replace_memory_pdf` : nouvelle version, l'ancienne est archivée mais **conservée** ; chaque action est inscrite dans `audit_logs`. |

## Scène 4 : démonstration dans Swagger (3:00 – 5:30)

| # | Action | Résultat à montrer | Phrase |
|---|---|---|---|
| 1 | `GET /api/v1/memoires/{id normal}/pdf` sans être connecté | **401** | « Sans session, aucun accès. » |
| 2 | Se connecter en étudiant, puis `POST /api/v1/admin/documents` | **403** | « Un étudiant ne peut pas déposer de fichier, même en appelant l'API directement. » |
| 3 | Se connecter en agent, déposer `faux.pdf` | **422** `unsupported_content` | « Le contenu est vérifié, pas seulement l'extension. » |
| 4 | Déposer `memoire-v1.pdf` sur le mémoire normal | **201**, `version: 1`, `sha256` | « Le fichier est stocké ; la clé interne n'est jamais renvoyée. » |
| 5 | Déposer le même fichier sur le mémoire confidentiel | `probable_duplicates` rempli | « Les doublons sont signalés grâce au SHA-256, sans blocage. » |
| 6 | `PUT /api/v1/admin/memories/{id normal}/pdf` avec `memoire-v2.pdf` | **200**, `version: 2`, `replaces_id` | « Remplacement : une nouvelle version. » |
| 7 | `GET /api/v1/admin/memories/{id normal}/documents` | v2 `ready` courante, v1 `archived` | « L'ancienne version reste conservée et traçable. » |
| 8 | Se connecter en étudiant ; ouvrir dans un onglet `http://127.0.0.1:8000/api/v1/memoires/{id normal}/pdf` | Le PDF v2 s'affiche | « L'étudiant lit la version courante. » |
| 9 | Même chose avec le mémoire confidentiel, puis sous embargo | **403** avec message clair | « Publié ne veut pas dire accessible à tous. » |
| 10 | Se connecter en super admin, `GET /api/v1/admin/storage/check?verify_hashes=true` | `healthy: true` | « Contrôle de cohérence entre la base et le disque. » |

Option qui marque les esprits : modifier un octet du fichier dans le dossier de stockage, puis relire le PDF. On obtient **500** `integrity_error` : un fichier altéré n'est jamais servi.

## Scène 5 : tests automatisés (5:30 – 5:50)

**À l'écran** : `pytest backend/tests -q` → `18 passed`.

> « Dix-sept tests couvrent ces règles : refus des faux fichiers et des envois trop gros, traversée de chemin, droits par profil, embargo jusqu'au dernier jour, remplacement versionné, archivage et restauration sûrs, fichier altéré ou manquant. »

## Scène 6 : conclusion (5:50 – 6:10)

> « En résumé : fichiers privés, nom opaque, contrôle du contenu, autorisation et intégrité vérifiées à chaque lecture, versions conservées et actions journalisées. Les autres équipes réutilisent ce service : l'import pour stocker, le lecteur PDF.js pour afficher, le chatbot pour la même règle d'accès. »

---

### Conseils de tournage

- Agrandir la police de l'éditeur et du navigateur (`Ctrl +`) pour que le texte soit lisible en vidéo.
- Ne jamais montrer `.env`, les mots de passe ou la valeur complète des cookies.
- Répéter la démo une fois avant d'enregistrer ; relancer `python -m backend.db.demo_storage` donne de nouveaux mémoires et de nouveaux mots de passe.
