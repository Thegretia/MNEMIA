# Contrat API proposé : interface 21 « Sauvegardes et restauration »

Statut : **PROPOSITION À VALIDER** par l'axe 2 (sous-axe 2.2 « sauvegarde et restauration », sous-axe 2.1 « API et sécurité »).
Aucune de ces routes n'existe aujourd'hui dans le dépôt (vérifié sur `main`, `feature/connexion`, `axe-2-backend-foundation`, `djiogap-socle-api` le 15 décembre 2026).

Sources :
- Dossier de conception, §10.2 : `POST /api/admin/backups` et `POST /api/admin/restore`, rôle Administrateur, « sauvegarde/restauration encadrée ».
- Dossier de conception, §13.4 : restauration encadrée (choisir une sauvegarde valide, vérifier son intégrité, préserver l'état courant si possible, restaurer base **et** fichiers, contrôler les références, notifier, **confirmer et tracer**).
- Dossier de conception, §13.3 : la restauration de sauvegarde est une action sensible à inscrire au journal (tâche 20).
- Cahier des charges : EX36 / BF29 « Sauvegarde et restauration de la base et des fichiers, restauration testée ».

Le frontend n'appelle ces routes que si on l'active : `BACKUPS_SERVER_READY = true` dans `frontend/src/api/backups.ts`, ou `VITE_API_ACTIVE=backups`. Tant que ce n'est pas fait, la page affiche « Les sauvegardes ne sont pas encore disponibles côté serveur » et n'envoie aucune requête.

## Règles communes

- Authentification : la même que `GET /api/auth/me` (jeton `Authorization: Bearer`).
- **Rôle `admin` obligatoire, contrôlé par le serveur.** Sinon `403 { "detail": { "code": "forbidden", "message": "…" } }`. La garde du frontend n'est qu'un confort.
- Erreurs au format existant de `feature/connexion` : `{ "detail": { "code": "...", "message": "message en français" } }`. Le frontend affiche `message` tel quel.
- Journal (tâche 20) : lancement de sauvegarde, restauration demandée, réussie ou échouée, avec acteur, cible, date, résultat.
- Préfixe : `/api/...` comme `feature/connexion`. Si l'axe 2 garde `/api/v1/...` (branche `axe-2-backend-foundation`), il suffit de changer `BACKUP_ENDPOINTS` dans `frontend/src/api/backups.ts`.

## Objet `Backup`

```json
{
  "id": "2026-12-14T02-00-00Z",
  "created_at": "2026-12-14T02:00:00Z",
  "status": "en_cours | terminee | echouee",
  "includes": { "database": true, "files": true },
  "size_bytes": 1610612736,
  "files_count": 128,
  "integrity_ok": true,
  "created_by": "Nom de l'administrateur ou « tâche planifiée »",
  "error": null
}
```

- `integrity_ok` : `true` si l'empreinte SHA-256 de l'archive a été vérifiée, `false` si elle ne correspond pas, `null` si pas encore vérifiée.
- Le frontend ne propose « Restaurer » que si `status = terminee`, `includes.database` et `includes.files` sont vrais et `integrity_ok = true`.
- Aucun chemin de fichier serveur, aucun secret, aucune donnée de mémoire dans cet objet.

## 1. `GET /api/admin/backups` (route AJOUTÉE à la conception, nécessaire)

Liste les sauvegardes, y compris celles de la tâche planifiée quotidienne. Sans elle, l'administrateur ne peut pas choisir quoi restaurer.

- `200 { "items": [Backup, ...] }` (ordre libre, le frontend trie du plus récent au plus ancien).

## 2. `POST /api/admin/backups` (dossier de conception)

Lance une sauvegarde de la base **et** des fichiers, en arrière-plan.

- Corps : `{ "include_database": true, "include_files": true }`
- `202` : l'objet `Backup` créé, avec `status = "en_cours"`. Le frontend recharge la liste toutes les 5 secondes tant qu'une sauvegarde est en cours.
- `409 backup_in_progress` : une sauvegarde ou une restauration est déjà en cours.

## 3. `POST /api/admin/restore` (dossier de conception)

Restaure la base et les fichiers depuis une sauvegarde.

- Corps : `{ "backup_id": "…", "confirmation": "RESTAURER" }`
- Le serveur **doit** refuser si `confirmation` n'est pas exactement `RESTAURER` : `400 confirmation_required`.
- Avant de restaurer, le serveur vérifie l'empreinte SHA-256 et, si possible, garde une copie de l'état actuel (§13.4).
- `202 { "status": "en_cours", "message": "Restauration lancée…" }` ou `200 { "status": "terminee", "message": "Restauration terminée." }`.
- `404 backup_not_found`, `409 backup_invalid` (incomplète, échouée ou empreinte incorrecte), `409 restore_in_progress`, `403 forbidden`.

## Ce qui reste à décider côté backend

1. Format de stockage des sauvegardes (copie SQLite / `pg_dump`, archive des PDF) et lieu de stockage privé.
2. Pendant la restauration : la plateforme passe-t-elle en maintenance (les autres utilisateurs reçoivent un message clair) ?
3. Conservation : combien de sauvegardes garde-t-on (par exemple 7 quotidiennes) ?
4. Faut-il une route `GET /api/admin/restore/{id}` pour suivre une restauration longue ? Non nécessaire pour cette version de l'écran.
