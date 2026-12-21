# MNEMIA : frontend

React + TypeScript + Vite + PWA.

## Lancer le projet

```bash
cd frontend
npm ci
npm run dev
```

### Mode démonstration frontend (sans backend)

Pour parcourir les pages et corriger l'interface sans serveur API, lancer :

```bash
cd frontend
npm run dev:demo
```

Ouvrir `http://localhost:5173`. Utiliser l'un des comptes suivants avec le mot de passe commun `mnemia-demo` : `admin@mnemia.local`, `personnel@mnemia.local`, `enseignant@mnemia.local` ou `etudiant@mnemia.local`. Ce mode est réservé au serveur de développement Vite ; les réponses et actions sont fictives et ne sont pas enregistrées dans le backend.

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

| Interface | Adresse | État frontend |
|---|---|---|
| Accueil, connexion, inscription et récupération du compte | `/`, `/connexion`, `/inscription`, `/confirmation`, `/forgot-password`, `/reset-password` | interfaces codées |
| Catalogue (recherche par mots ou par page) et fiche mémoire | `/catalogue`, `/memoires/:id` | interfaces codées ; les deux modes de recherche sont regroupés dans le catalogue |
| Lecteur PDF | `/memoires/:id/lecture` | interface codée ; route PDF serveur à connecter |
| Import, revue et gestion des mémoires | `/import`, `/revue/:id`, `/memoires` | interfaces codées ; dépendantes des routes métier |
| Modification d'un mémoire | `/memoires/:id/modification` | interface codée ; API mémoire désactivée par défaut |
| Profil et encadrements | `/profil`, `/encadrements` | interfaces codées ; plusieurs fonctions serveur restent indisponibles |
| Statistiques | `/statistiques` | interface codée ; exemples fictifs en développement, API à connecter |
| Comptes et rôles | `/comptes` | interface codée ; exemples fictifs en développement, API à connecter |
| Administration, références, journal et sauvegardes | `/administration`, `/references`, `/journal`, `/sauvegardes` | interfaces codées ; administration v1 requise |

En développement, le catalogue, les statistiques et les comptes montrent un aperçu explicitement signalé comme fictif. La recherche par page est accessible dans le catalogue, sous l'onglet « À partir d'une page ». L'ancienne adresse `/recherche-par-page` redirige vers cet onglet. En production, ces écrans n'affichent pas de données inventées.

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
