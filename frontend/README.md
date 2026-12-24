# MNEMIA : frontend

React + TypeScript + Vite + PWA.

## Lancer le projet

Node.js 22 (ou 20.19 et plus). Le backend doit tourner sur `http://localhost:8000` (voir le README à la racine).

```bash
cd frontend
npm ci
npm run dev          # http://localhost:5173
```

| Commande | Rôle |
|---|---|
| `npm run dev:demo` | mode démonstration sans backend (voir plus bas) |
| `npm test` | tous les tests (vitest + jsdom) |
| `npm run typecheck` | vérifie les types TypeScript |
| `npm run lint` | vérifie le code (oxlint) |
| `npm run build` | version finale dans `dist/` (avec la PWA) |

### Mode démonstration (sans backend)

Pour parcourir toutes les interfaces sans serveur API :

```bash
cd frontend
npm run dev:demo     # http://localhost:5173
```

Se connecter avec l'un de ces comptes, mot de passe commun `mnemia-demo` : `admin@mnemia.local`, `personnel@mnemia.local`, `enseignant@mnemia.local` ou `etudiant@mnemia.local`.

- Tout le mode démo est dans `src/api/demo.ts` : il répond à la place du backend (`/api/v1`, cookie de session) avec des données fictives.
- Rien n'est enregistré : recharger la page remet les données à zéro.
- Réservé au serveur de développement : la version finale (`npm run build`) ne le contient pas.

## Où mettre ses fichiers

```
frontend/
├── public/              # fichiers servis tels quels (icônes de la PWA)
└── src/
    ├── main.tsx         # point d'entrée
    ├── App.tsx          # toutes les routes
    ├── pages/           # un écran par fichier, ou par dossier pages/<Ecran>/
    ├── components/      # composants utilisés par plusieurs écrans (AppShell, MenuLateral, Guards…)
    ├── api/             # appels à l'API : client.ts (cookie, CSRF, erreurs), auth, profil, mémoires…
    ├── services/        # autres appels à l'API (imports, gestion des mémoires, mot de passe)
    ├── auth/            # utilisateur connecté et rôles (AuthContext)
    ├── hooks/           # hooks React réutilisables
    ├── utils/           # fonctions sans React (dates, formats)
    ├── test/            # outils de test : faux serveur, données fictives
    ├── assets/          # images importées dans le code
    └── styles/          # couleurs de la charte et styles globaux
```

| Écran | Fichier | Adresse | État |
|---|---|---|---|
| Accueil | `pages/Landing.tsx` | `/` | livré |
| Connexion | `pages/Login.tsx` | `/connexion` | branché sur l'API |
| Inscription, lien envoyé | `pages/Register.tsx`, `RegisterSent.tsx` | `/inscription` | branché sur l'API |
| Confirmation, compte en attente, compte bloqué | `ConfirmEmail.tsx`, `AccountPending.tsx`, `AccountLocked.tsx` | `/confirmer-email`, `/compte-en-attente`, `/compte-bloque` | branché sur l'API |
| Mot de passe oublié, réinitialisation | `pages/MotDePasseOublie/`, `pages/ReinitialisationMotDePasse/` | `/forgot-password`, `/reinitialiser-mot-de-passe` | branché sur l'API |
| Cadre de navigation | `components/AppShell.tsx`, `components/MenuLateral.tsx` | tous les écrans connectés | livré |
| Catalogue, avec la recherche par page dans l'onglet « À partir d'une page » | `pages/Catalogue/` | `/catalogue` (`/recherche-par-page` y renvoie) | branché sur l'API (`/v1/memoires`, `/v1/references`) ; la recherche par mots demande PostgreSQL |
| Fiche mémoire | `pages/FicheMemoire/` | `/memoires/:id` | branché sur l'API |
| Lecteur PDF | `pages/LecteurPdf.tsx` | `/memoires/:id/lecture` | branché sur l'API (`/v1/memoires/:id/pdf`) |
| Assistant IA | `pages/AssistantIA.tsx` | `/assistant` | interface livrée ; service IA pas encore relié |
| Mon profil | `pages/Profile.tsx` | `/profil` | branché sur l'API |
| Mes encadrements | `pages/Supervisions.tsx` | `/encadrements` | branché sur l'API |
| Import | `pages/Import/` | `/import` | branché sur l'API |
| Gestion des mémoires | `pages/GestionMemoires/` | `/memoires` | branché sur l'API |
| Revue d'une fiche, saisie manuelle | `pages/RevueFiche/` | `/revue/:id`, `/revue/nouveau` | branché sur l'API |
| Modification d'un mémoire | `pages/ModificationMemoire/` | `/memoires/:id/modification` | branché sur l'API |
| Statistiques | `pages/Statistiques.tsx` | `/statistiques` | branché sur l'API (`/v1/stats/overview`) |
| Comptes et rôles | `pages/ComptesRoles.tsx` | `/comptes` | liste, recherche et filtres branchés sur l'API (`/v1/admin/users`) ; validation, refus et changement de rôle pas encore reliés à l'écran |
| Référentiels, journal | `pages/administration/` | `/references`, `/journal` (`/administration` renvoie vers `/references`) | branché sur l'API |
| Sauvegardes et restauration | `pages/Backups.tsx` | `/sauvegardes` | route serveur pas encore livrée |

En production, le catalogue, les statistiques et les comptes n'affichent pas de données inventées.

Les premiers écrans ont des noms de fichiers en anglais (livraison de Teuda) ; les suivants ont leur dossier `pages/<Ecran>/`.

## Règles

- Un composant propre à un seul écran reste dans le dossier de cet écran. Il va dans `components/` dès qu'un deuxième écran l'utilise.
- Les styles communs sont dans `styles/app.css` ; un écran à venir peut avoir son fichier `.module.css` à côté de lui.
- Les couleurs viennent de `styles/tokens.css` ; ne pas les écrire en dur.
- Les icônes viennent de `lucide-react`. Pas d'emoji dans l'interface.
- Les appels à l'API passent par `api/` ou `services/`, jamais directement dans une page.
- Chaque écran a ses tests à côté de lui (`<Ecran>.test.tsx`), avec le faux serveur de `test/server.ts`.
- Ne supprimer un `.gitkeep` que lorsque le dossier contient un vrai fichier.
- Masquer un bouton ne protège rien : les droits sont toujours vérifiés par l'API.

### Lien avec le backend

Tous les écrans appellent le backend du dossier `backend/` (axe 2), sous `/api/v1`. Depuis le dossier frontend :

```sh
VITE_API_TARGET=http://127.0.0.1:8000 npm run dev
```

- La session est un cookie posé par le serveur ; aucun réglage n'est nécessaire (`VITE_AUTH_V1` n'existe plus).
- Les fichiers de `api/` et `services/` traduisent les noms du backend (`authors`, `year`...) vers ceux des écrans (`auteurs`, `annee`...).
- Import (`/staff/imports`) : le serveur n'a pas de route « dernier lot », l'écran garde l'identifiant du dernier envoi dans le navigateur. Le traitement demande Redis et le worker Celery (voir `backend/README.md`) ; sans eux, chaque fichier passe en « échoué » avec un message clair.
- Seules les sauvegardes et restaurations (tâche 21) n'ont pas encore de route : l'écran l'annonce clairement.
- Le nombre de pages d'un PDF n'est pas fourni par le serveur.
- Les liens des e-mails ouvrent `/confirmer-email` et `/reinitialiser-mot-de-passe`.
- `/references` et `/journal` demandent un compte administrator ou super_admin.

## Déploiement sur Vercel

- Racine du projet Vercel : `frontend`. Le fichier [vercel.json](vercel.json) fournit la construction (`npm run build`, dossier `dist`), le retour vers `index.html` pour les routes de l'application et le relais de `/api/*` vers l'API Render.
- Le frontend appelle `/api/...` sur sa propre origine (cookies de session HttpOnly). Le relais de `vercel.json` garde donc une seule origine : si l'URL du service Render n'est pas `https://mnemia-api.onrender.com`, changez la destination de la règle `/api/:path*`.
- Sur Render, `FRONTEND_BASE_URL` et `CORS_ORIGINS` reçoivent l'URL Vercel (sans chemin).
- `VITE_USE_MOCK` et `VITE_DEMO_MODE` ne servent qu'en développement : ils sont ignorés dans un build de production.
