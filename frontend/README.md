# MNEMIA : frontend

React + Vite + PWA.

## Lancer le projet

```bash
cd frontend
npm ci
npm run dev
```

`npm run build` produit la version finale dans `dist/` ; `npm run lint` vérifie le code.

## Où mettre ses fichiers

```
frontend/
├── public/              # fichiers servis tels quels (icônes de la PWA)
└── src/
    ├── main.jsx         # point d'entrée
    ├── App.jsx          # toutes les routes
    ├── layouts/         # en-tête et navigation communs
    ├── pages/           # un dossier par écran
    ├── components/      # composants utilisés par plusieurs pages
    │   └── Assistant/   # chatbot flottant (Plus)
    ├── services/        # appels à l'API FastAPI
    ├── context/         # état partagé (utilisateur connecté, rôles)
    ├── hooks/           # hooks React réutilisables
    ├── utils/           # fonctions sans React (dates, formats)
    ├── assets/          # images importées dans le code
    └── styles/          # couleurs de la charte et styles globaux
```

| Écran | Dossier | Adresse |
|---|---|---|
| Connexion, mot de passe oublié | `pages/Connexion` | `/connexion` |
| Inscription, confirmation de l'adresse | `pages/Inscription` | `/inscription` |
| Profil | `pages/Profil` | `/profil` |
| Catalogue, filtres, export CSV | `pages/Catalogue` | `/catalogue` |
| Fiche mémoire | `pages/FicheMemoire` | `/memoires/:id` |
| Lecteur PDF | `pages/LecteurPdf` | `/memoires/:id/lecture` |
| Recherche par page | `pages/RechercheParPage` | `/recherche-par-page` |
| Import administratif | `pages/Import` | `/import` |
| Revue de fiche, saisie manuelle | `pages/RevueFiche` | `/revue/:id` |
| Vue enseignant | `pages/Encadrements` | `/encadrements` |
| Administration | `pages/Administration` | `/administration` |
| Accès refusé, compte bloqué ou en attente | `pages/Erreurs` | à définir |

## Règles

- Un composant propre à un seul écran reste dans le dossier de cet écran. Il va dans `components/` dès qu'un deuxième écran l'utilise.
- Chaque composant a son fichier de style à côté de lui : `Catalogue.jsx` et `Catalogue.module.css`.
- Les couleurs viennent de `styles/tokens.css` ; ne pas les écrire en dur.
- Les icônes viennent de `lucide-react`. Pas d'emoji dans l'interface.
- Les appels à l'API passent par `services/`, jamais directement dans une page.
- En développement, Vite transmet `/api` à `http://127.0.0.1:8000`; configure `MNEMIA_API_URL` si l'API tourne ailleurs. En déploiement, définis `VITE_API_BASE_URL` et expose l'API sous la même origine que le frontend pour que les cookies de session et CSRF restent utilisables.
- Ne supprimer un `.gitkeep` que lorsque le dossier contient un vrai fichier.
- Masquer un bouton ne protège rien : les droits sont toujours vérifiés par l'API.
