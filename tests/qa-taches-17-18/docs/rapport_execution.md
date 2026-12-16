# Rapport d'exécution — 15 décembre 2026

## Résultat en une phrase

La suite de **81 tests automatisés** (28 pour la tâche 17, 53 pour la tâche 18) réussit à 100 % sur l'**API de référence** ; elle n'a **pas encore été exécutée sur le vrai backend ni sur la vraie interface**, qui n'étaient pas disponibles. Les 35 cas d'interface sont à l'état « À exécuter ».

## 1. Ce qui a été exécuté

| Cible | Tests | Réussis | Échoués | Durée |
|---|---|---|---|---|
| API de référence (`reference_api/app.py`) | 81 | 81 | 0 | environ 0,6 s |
| Backend réel du projet | 81 | à exécuter | — | — |
| Interface réelle (cas manuels) | 35 | à exécuter | — | — |

Commande : `python -m unittest discover -s tests -t . -v` ; journal complet dans `docs/journal_execution_api_reference.txt`.

## 2. Les tests savent-ils détecter des défauts ? (test par mutation)

Pour vérifier que la suite ne « passe » pas par complaisance, 14 défauts réalistes ont été injectés un par un dans l'API de référence. Chacun doit faire échouer au moins un test.

| Défaut injecté | Détecté |
|---|---|
| Les fiches « à vérifier » comptées comme publiées | Oui |
| Statistiques ouvertes à tous les rôles | Oui |
| Borne haute de la période exclue | Oui |
| Validation d'une inscription sans contrôle de l'adresse | Oui |
| Rôles non relus à chaque requête (le jeton fait foi) | Oui |
| Compte désactivé encore utilisable avec sa session | Oui |
| Un administrateur peut se retirer son propre rôle | Oui |
| Hash du mot de passe exposé dans les listes | Oui |
| Cookie de session sans `HttpOnly` | Oui |
| Doublon d'e-mail accepté à la création | Oui |
| Signature du jeton non vérifiée | Oui |
| Modification de rôles non journalisée | Oui |
| Période inversée acceptée | Oui |
| Protection « dernier administrateur » retirée | Non, défaut sans effet observable : la règle d'auto-retrait l'impose déjà (un administrateur qui agit est forcément un administrateur actif). `TC-18-44` vérifie l'invariant lui-même. |

## 3. Limites à connaître

- Les tests décrivent un **contrat supposé** (routes, formats JSON, codes HTTP). Le premier passage sur le vrai backend produira sans doute des échecs de forme (route différente, nom de champ différent) avant de révéler de vrais bugs. Adapter `ROUTES` dans `tests/config.py`, puis relire chaque échec restant.
- La performance mesurée sur l'API de référence (quelques millisecondes, 6 comptes, 14 mémoires) ne dit rien du backend réel avec PostgreSQL et un vrai volume ; le seuil de 500 ms est un point de départ.
- Aucun test automatisé de l'interface React n'est livré : les sélecteurs et composants n'existent pas encore. Les cas `UI-xx-yy` sont à dérouler à la main, puis à automatiser (Playwright ou Vitest) par l'équipe 3.1 / 3.4.
- Les maquettes ont été relues image par image : deux écarts relevés (ANO-01, ANO-02).

## 4. Anomalies

Aucune anomalie d'exécution à ce jour. Deux écarts de maquette et dix questions de spécification sont ouverts : voir `registre_anomalies_et_questions.md`.
