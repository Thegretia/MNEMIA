# Contrats API proposés : interfaces 11 « Mon profil » et 12 « Mes encadrements »

> Statut : **PROPOSITION À VALIDER par l'axe backend**. Aucune de ces routes, sauf A, n'existe dans le dépôt au 15/12/2026.
> Le frontend est prêt : chaque appel est isolé dans `frontend/src/api/` et désactivé tant que la route n'est pas livrée
> (`frontend/src/api/serverFeatures.ts`). Format d'erreur : celui du dépôt, `{"detail": {"code", "message", "fields?"}}`.
> Les noms de champs des mémoires reprennent `docs/api-revue-modification.md` (tâches 15-16).

## A. Lire mon profil (EXISTE)

`GET /api/auth/me` (branche `feature/connexion`, `backend/app/routers/auth.py`), jeton Bearer.

```json
200 { "id": 4, "full_name": "…", "email": "…", "profile": "etudiant|enseignant",
      "identifier": "matricule ou grade", "roles": ["enseignant"], "status": "active" }
401 { "detail": { "code": "not_authenticated" | "session_expired", "message": "…" } }
```

## B. Modifier mon profil (route indicative du dossier de conception, NON implémentée)

`PATCH /api/users/me`, utilisateur connecté, jeton Bearer. Le corps ne contient **que les champs modifiés**.

```json
Requête : { "full_name"?: "2 à 120 caractères", "identifier"?: "2 à 60 caractères" }
200 : l'objet utilisateur complet (même schéma que A)
401 : not_authenticated / session_expired
422 : { "detail": { "code": "validation_error", "message": "Certains champs sont invalides.", "fields": { "full_name": "…" } } }
```

Points à trancher : quels champs sont réellement modifiables (proposé : `full_name`, `identifier` ;
`email` en lecture seule car un changement d'adresse demande une nouvelle confirmation par e-mail, flux non défini).
Un étudiant peut-il changer son matricule, ou faut-il une validation par l'administration ?

## C. Changer mon mot de passe en session (AUCUNE route définie : chemin proposé)

`POST /api/users/me/password`, utilisateur connecté. Différent de `POST /api/auth/password/reset-request` / `/reset`
(mot de passe oublié, tâche 4), qui ne demande pas le mot de passe actuel.

```json
Requête : { "current_password": "…", "new_password": "…", "new_password_confirm": "…" }
204 : succès (aucun corps)
400 : { "detail": { "code": "invalid_current_password", "message": "Mot de passe actuel incorrect." } }
422 : validation_error, même règle qu'à l'inscription (8 à 72 caractères, au moins une lettre et un chiffre)
429 : trop de tentatives (recommandé : même compteur que la connexion)
```

Recommandé côté serveur : ne jamais journaliser le corps, invalider les autres sessions/jetons après succès.

## D. Mes encadrements (route indicative du dossier de conception, NON implémentée)

`GET /api/enseignants/me/encadrements`, rôle `enseignant` (contrôle côté serveur obligatoire, 403 `forbidden` sinon).

```json
200 { "items": [
  { "id": 13, "theme": "…", "auteurs": ["…", "…"], "annee": 2026,
    "filiere": { "code": "SDIA", "libelle": "…" } } ] }
```

Règles : uniquement les mémoires **publiés**, dont l'enseignant connecté est encadrant, et accessibles selon
confidentialité/embargo. `annee` peut être `null` (affiché « Année non renseignée », jamais inventé).
Pas de pagination nécessaire au départ (quelques dizaines de mémoires par enseignant) ; si elle est ajoutée,
l'export CSV devra passer par la route E.

**Blocage de données** : les encadrants sont aujourd'hui des noms (texte) dans les fiches. Il faut un lien fiable
entre le compte enseignant et la personne « encadrant » (ex. table `personne` avec `utilisateur_id`), sinon le
serveur ne peut pas savoir quels mémoires appartiennent à l'enseignant connecté.

## E. Export CSV (optionnel)

Le frontend génère le CSV **à partir des lignes déjà reçues et affichées** (même filtre d'année, même ordre),
donc sans aucune donnée supplémentaire. Colonnes : `Année;Thème;Auteur(s);Filière`, UTF-8 avec BOM, séparateur `;`.
Si l'équipe préfère un export serveur (dossier de conception : `GET /api/memoires/export.csv`), proposer
`GET /api/enseignants/me/encadrements/export.csv?annee=2026` avec les mêmes règles de droits que D.
