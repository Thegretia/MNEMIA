# MNEMIA : frontend

React + TypeScript + Vite + PWA.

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
    ├── main.tsx         # point d'entrée
    ├── App.tsx          # toutes les routes
    ├── pages/           # un fichier par écran (Login, Register, ...)
    ├── components/      # composants utilisés par plusieurs pages
    │   └── Assistant/   # chatbot flottant (Plus)
    ├── api/             # appels à l'API (client.ts, auth.ts)
    ├── auth/            # état partagé : utilisateur connecté, rôles
    ├── hooks/           # hooks React réutilisables
    ├── utils/           # fonctions sans React (dates, formats)
    ├── assets/          # images importées dans le code
    └── styles/          # couleurs de la charte et styles globaux
```

| Tâche | Écran | Fichier | Adresse | État |
|---|---|---|---|---|
| 1 | Connexion | `pages/Login.tsx` | `/connexion` | livré |
| 2 | Inscription, lien envoyé | `pages/Register.tsx`, `RegisterSent.tsx` | `/inscription` | livré |
| 3 | Confirmation, compte en attente, compte bloqué | `ConfirmEmail.tsx`, `AccountPending.tsx`, `AccountLocked.tsx` | `/confirmation`, `/compte-en-attente`, `/compte-bloque` | livré |
| 4 | Mot de passe oublié | `pages/Placeholders.tsx` | `/mot-de-passe-oublie` | à faire |
| 5 | Cadre de navigation | `components/AppShell.tsx` | tous les écrans connectés | livré |
| 6 à 21 | Catalogue, fiche, lecteur, import, revue, etc. | emplacements réservés dans `App.tsx` | voir `App.tsx` | à faire |

Les noms de fichiers de pages sont en anglais (livraison de Teuda) ; un écran à venir peut avoir son propre dossier `pages/<Ecran>/`.

## Règles

- Un composant propre à un seul écran reste dans le dossier de cet écran. Il va dans `components/` dès qu'un deuxième écran l'utilise.
- Les styles communs sont dans `styles/app.css` ; un écran à venir peut avoir son fichier `.module.css` à côté de lui.
- Les couleurs viennent de `styles/tokens.css` ; ne pas les écrire en dur.
- Les icônes viennent de `lucide-react`. Pas d'emoji dans l'interface.
- Les appels à l'API passent par `api/`, jamais directement dans une page.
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
