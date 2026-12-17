# Contrat de données — recherche (sous-axe 2.4)

1. **`people.normalized_name` = `backend.domain.text.normalize_text(full_name)`.** La recherche par nom compare des mots normalisés avec cette colonne ; toute autre écriture rend la personne introuvable. Pour créer ou retrouver une personne, passer par `backend.db.repositories.get_or_create_person`, qui applique cette règle.
2. `memories.search_vector` est calculée par PostgreSQL à partir de `theme` et `abstract` ; ne jamais l'écrire.
3. Codes de filière : comparés sans tenir compte de la casse.
4. Statuts exposés : `a_verifier`, `publie`, `depublie`, `archive` ; accès : `normal`, `confidentiel`, `embargo`.
5. `backend/db/schema.sql` est généré depuis l'ORM : il **ne contient pas** `search_vector` (ne pas le régénérer pour ce changement).

# Contrat de données — catalogue (sous-axe 2.2)

Les services lisent et écrivent les fiches avec `backend.db.repositories`. Ces fonctions font des `flush`, jamais de `commit` : le service appelant valide la transaction, écrit le journal et contrôle les droits.

| Fonction | Usage |
|---|---|
| `create_memory` | Crée une fiche `needs_review` / `not_reviewed`, même incomplète. À utiliser par l'import. |
| `update_memory` | Modifie seulement les champs fournis et annule la vérification. Refuse une fiche publiée. |
| `get_memory`, `list_memories` | Lecture avec filière et participants. Aucun droit appliqué. |
| `set_participants` | Remplace les auteurs ou les encadrants, dans l'ordre donné. |
| `missing_fields` | Champs vides à compléter. |
| `get_or_create_person`, `get_program_by_code` | Personne par nom normalisé ; filière par code, sans tenir compte de la casse. |

Exemple pour l'import :

```python
from backend.db import repositories as catalog

memory = catalog.create_memory(
    session,
    theme=None,  # non lu : reste vide
    year=2025,
    authors=[catalog.ParticipantInput("NANA Jean-Paul", source_text="Par : NANA Jean-Paul")],
    supervisors=["Dr Mbida"],
)
session.commit()
```

1. **Un champ non trouvé vaut `null`**, jamais une valeur par défaut. `theme` peut donc être `null` dans les réponses destinées au personnel ; `missing_fields` (routes `/staff/memories`) liste ce qui manque.
2. Le thème est obligatoire pour approuver une fiche. La base refuse une fiche publiée sans thème.
3. `memory_participants.source_text` garde le texte exact lu sur la page de garde ; il survit à un réordonnancement.
