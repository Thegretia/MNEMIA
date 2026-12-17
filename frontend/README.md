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

### Administration — interfaces 19 et 20

Avec le serveur de la branche axe-2-backend-foundation lancé localement, depuis le dossier frontend :

```sh
VITE_AUTH_V1=true VITE_API_TARGET=http://127.0.0.1:8000 npm run dev
```

Ouvrir /references ou /journal puis se connecter avec un compte administrator ou super_admin.
Le proxy conserve la même origine. La connexion, la restauration de session et la déconnexion utilisent /api/v1/auth et les cookies du serveur. Les mutations relisent mnemia_csrf à chaque requête. Pour une compilation, définir VITE_AUTH_V1 au moment du build.
Sans ce réglage, la connexion historique reste disponible pour les autres lots. Les deux écrans exigent la session v1.
Ce réglage ne migre pas les autres services métier vers la v1.
