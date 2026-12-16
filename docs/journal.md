# Journal du projet

> À rédiger. Contenu attendu (dossier de conception, §18) : décisions, checkpoints, changements, résultats mesurés et problèmes rencontrés.

## 2026-12-15 : fusion du travail de Teuda (tâches 1 et 2) dans main

- Backend FastAPI de Teuda placé dans `backend/app` (tests : `backend/tests`, 7 tests verts). Les dossiers `api/`, `db/`, `domain/`, `services/` de main restent vides, en attente d'une décision d'équipe.
- Frontend TypeScript de Teuda remplace les pages JSX vides de main ; versions de main conservées (React 19, Router 7, Vite 8, oxlint) avec ajout de TypeScript. `npm run build` et `tsc --noEmit` passent.
- Charte appliquée : couleurs via `src/styles/tokens.css` (#24423B, #E5A17E), police Manrope, icônes PWA officielles de main.
- Routes de main sans écran livré conservées comme emplacements réservés (fiche, lecteur, import, revue, modification, administration).
- **Décision à prendre** : Flask (README et `requirements.txt` de main) ou FastAPI (livré par Teuda).
