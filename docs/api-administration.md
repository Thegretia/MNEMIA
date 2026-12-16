# API — administration, listes de référence, statistiques et journal

Toutes les écritures demandent l’en-tête `X-CSRF-Token`. Les refus sont vérifiés par le serveur (401 sans session, 403 pour un rôle insuffisant) et chaque écriture ajoute une entrée au journal `audit_logs`.

| Méthode et route | Accès | Rôle |
|---|---|---|
| `GET /api/v1/admin/users` | Administrateur | Liste paginée des comptes; filtres `status`, `role`, `q`. |
| `GET /api/v1/admin/users/{id}` | Administrateur | Détail d’un compte, rôles attribués et hérités. |
| `POST /api/v1/admin/users/staff` | Administrateur | Crée un compte actif du personnel (`admin_staff` par défaut). |
| `POST /api/v1/admin/users/{id}/validate` | Administrateur | Active un compte en attente; adresse confirmée ou `force=true`. |
| `POST /api/v1/admin/users/{id}/deactivate` | Administrateur | Désactive et révoque les sessions ouvertes. |
| `POST /api/v1/admin/users/{id}/reactivate` | Administrateur | Réactive un compte désactivé. |
| `POST /api/v1/admin/users/{id}/unlock` | Administrateur | Lève le blocage après cinq échecs de connexion. |
| `DELETE /api/v1/admin/users/{id}` | Administrateur | Supprime un compte sans import; sinon il faut le désactiver. |
| `POST /api/v1/admin/users/{id}/roles` | Administrateur | Attribue un rôle (`{"role_code": "teacher"}`). |
| `DELETE /api/v1/admin/users/{id}/roles/{role_code}` | Administrateur | Retire un rôle; l’attribution reste dans l’historique. |
| `GET /api/v1/admin/audit-logs` | Administrateur | Journal des actions sensibles, filtrable et paginé. |
| `GET /api/v1/admin/audit-logs/actions` | Administrateur | Types d’action présents dans le journal. |
| `GET /api/v1/references/{programs,years,teachers}` | Session | Listes actives; `include_inactive=true` pour la gestion. |
| `POST /api/v1/references/{programs,years,teachers}` | Administrateur | Ajoute une filière, une année ou un enseignant. |
| `PATCH /api/v1/references/{type}/{id}` | Administrateur | Modifie, désactive (`is_active: false`) ou réactive. |
| `DELETE /api/v1/references/{type}/{id}` | Administrateur | Supprime une entrée jamais utilisée par un mémoire. |
| `GET /api/v1/stats/overview` | Personnel administratif | Statistiques par année, filière, encadrant, état; comptes et traitements. |

Règles de gestion appliquées :

- pas d’élévation de privilèges : un rôle de gestion (`admin_staff`, `administrator`, `super_admin`) ne peut être attribué ou retiré que par quelqu’un qui le possède;
- seul un super administrateur agit sur le compte d’un autre super administrateur, et il en reste toujours un actif;
- un administrateur ne peut ni se désactiver, ni se supprimer, ni se retirer ses droits de gestion;
- un compte garde au moins un rôle;
- une filière, une année ou un enseignant déjà cité par des mémoires se désactive au lieu d’être supprimé;
- un enseignant ajouté est rattaché à la personne déjà lue comme encadrant (même nom normalisé) et peut être lié à son compte `teacher`.

La migration `0002_reference_lists` ajoute les tables `academic_years` et `teachers`.

## Modèle de données ajouté

| Classes / tables | Utilité et relations principales |
|---|---|
| `AcademicYear` (`academic_years`) | Années proposées dans les filtres; `year` correspond à `Memory.year`, `label` (ex. `2025-2026`) est affiché. |
| `Teacher` (`teachers`) | Enseignant de référence : relie une `Person` (encadrant cité sur les fiches) et, éventuellement, un compte `User` de rôle `teacher`. |

Organisation du code (un sous-module par domaine) :

```text
backend/
├── api/routers/administration/   # routes HTTP
│   ├── __init__.py               # regroupe les sous-routeurs (rattaché à routers/admin.py)
│   ├── common.py                 # dépendances de rôle, session, traduction des erreurs
│   ├── accounts.py               # /admin/users… : comptes (BF25) et rôles (BF26)
│   ├── journal.py                # /admin/audit-logs… (BF28)
│   ├── references.py             # /references/… (BF27)
│   └── stats.py                  # /stats/overview (BF24)
├── schemas/admin/                # contrats JSON
│   ├── accounts.py · journal.py · references.py · stats.py
│   └── text_fields.py            # champs texte nettoyés partagés
├── services/admin/               # règles métier
│   ├── common.py                 # AdminError, get_or_404, audit_and_commit
│   ├── guards.py                 # garde-fous : élévation de privilèges, dernier super admin
│   ├── account_queries.py        # liste, détail et sérialisation des comptes
│   ├── accounts.py               # actions sur les comptes (BF25)
│   ├── role_assignments.py       # attribution et retrait des rôles (BF26)
│   ├── references/               # programs.py · years.py · teachers.py · _shared.py (BF27)
│   ├── audit_journal.py          # lecture du journal (BF28)
│   └── stats.py                  # statistiques (BF24)
├── db/models/reference.py        # AcademicYear, Teacher (migration 0002_reference_lists)
└── tests/admin/                  # tests de ces fonctionnalités et helpers.py
```
