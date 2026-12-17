# API

Ces routes sont raccordées au frontend et à l’API FastAPI. Elles exigent une session; la recherche par page est une requête `POST` protégée par CSRF. Le backend ne conserve pas les fichiers de recherche.

## Recherche par page

### `POST /api/v1/recherche-par-page`

Authentification : session utilisateur. Corps `multipart/form-data`, champ `page` avec une image JPG, PNG, WebP ou un PDF d’une page.

Le fichier sert uniquement à rechercher un mémoire. Il est traité depuis un répertoire temporaire supprimé après la requête et n’est pas ajouté au catalogue. Un PDF doit contenir exactement une page. Le service utilise Poppler pour extraire ou rendre le PDF, puis Tesseract (français et anglais) pour l’OCR d’une image ou d’un PDF numérisé.

Réponse `200` avec résultat :

```json
{
  "statut": "ok",
  "meilleur_resultat": {
    "id": "memoire-id",
    "titre": "Titre du mémoire",
    "auteurs": ["Nom auteur"],
    "annee": 2026,
    "filiere": "Filière"
  },
  "travaux_proches": []
}
```

Si la page est lisible mais sans correspondance, retourner `200` avec `statut: "aucun_resultat"`, `meilleur_resultat: null` et `travaux_proches: []`.

Erreurs : `400 FICHIER_INVALIDE` pour un format non accepté; `413 FICHIER_TROP_VOLUMINEUX` selon la limite configurée; `422 PAGE_ILLISIBLE` si l’image ne permet pas la recherche; `401` si la session est absente; `503 OCR_INDISPONIBLE` si Poppler ou Tesseract ne répond pas. Les erreurs applicatives exposent `detail.code` et `detail.message`. Le frontend propose une recherche textuelle après une absence de résultat ou une indisponibilité.

## Recherche textuelle de repli

### `GET /api/v1/memoires?recherche={terme}`

Retourne uniquement les fiches publiées et accessibles à l’utilisateur :

```json
{
  "memoires": [
    {
      "id": "memoire-id",
      "titre": "Titre du mémoire",
      "auteurs": ["Nom auteur"],
      "annee": 2026,
      "filiere": "Filière"
    }
  ]
}
```

## Fiche mémoire et autorisation de lecture

### `GET /api/v1/memoires/{id}`

Retourne les métadonnées de la fiche et un indicateur d’accès au PDF :

```json
{
  "id": "memoire-id",
  "titre": "Titre du mémoire",
  "theme": "Thème",
  "auteurs": ["Nom auteur"],
  "encadrants": ["Nom encadrant"],
  "annee": 2026,
  "filiere": "Filière",
  "resume": null,
  "acces_pdf": true,
  "confidentiel": false,
  "sous_embargo": false
}
```

`resume` contient le résumé présent dans les métadonnées du mémoire ou `null`; le frontend n’en invente pas. L’API ne retourne que des fiches publiées et non confidentielles. Un embargo actif masque la fiche; un embargo arrivé à échéance autorise l’accès. `acces_pdf` ne vaut `true` que si un PDF prêt est disponible.

### `GET /api/v1/memoires/{id}/pdf`

Diffuse le PDF en lecture seule après vérification de la session et des droits. Répond `404` pour une fiche non publiée ou non accessible et `403` lorsqu’aucun PDF prêt n’est associé; un chemin de stockage qui sort du répertoire des documents est refusé.
