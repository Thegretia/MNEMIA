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
| `npm test` | tous les tests (vitest + jsdom) |
| `npm run typecheck` | vérifie les types TypeScript |
| `npm run lint` | vérifie le code (oxlint) |
| `npm run build` | version finale dans `dist/` (avec la PWA) |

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
| Catalogue | branche `sandra-cadre-navigation-et-catalogue` | `/catalogue` | à intégrer |
| Recherche par page | `pages/RechercheParPage/` | `/recherche-par-page` | branché sur l'API |
| Fiche mémoire | `pages/FicheMemoire/` | `/memoires/:id` | branché sur l'API |
| Lecteur PDF | branche `wambo-boutchin-marc-wilfried` | `/memoires/:id/lecture` | à intégrer |
| Mon profil | `pages/Profile.tsx` | `/profil` | branché sur l'API |
| Mes encadrements | `pages/Supervisions.tsx` | `/encadrements` | branché sur l'API |
| Import | `pages/Import/` | `/import` | branché sur l'API |
| Gestion des mémoires | `pages/GestionMemoires/` | `/memoires` | branché sur l'API |
| Revue d'une fiche, saisie manuelle | `pages/RevueFiche/` | `/revue/:id`, `/revue/nouveau` | branché sur l'API |
| Modification d'un mémoire | `pages/ModificationMemoire/` | `/memoires/:id/modification` | branché sur l'API |
| Statistiques, comptes et rôles | emplacements réservés dans `App.tsx` | `/statistiques`, `/comptes` | à faire |
| Référentiels, journal | `pages/administration/` | `/references`, `/journal` | branché sur l'API |
| Sauvegardes et restauration | `pages/Backups.tsx` | `/sauvegardes` | route serveur pas encore livrée |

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
