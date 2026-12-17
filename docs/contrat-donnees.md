# Contrat de données — recherche (sous-axe 2.4)

1. **`people.normalized_name` = `backend.domain.text.normalize_text(full_name)`.** La recherche par nom compare des mots normalisés avec cette colonne ; toute autre écriture rend la personne introuvable. **Aucun code n'écrit encore cette colonne : le lot d'import doit appliquer cette fonction.**
2. `memories.search_vector` est calculée par PostgreSQL à partir de `theme` et `abstract` ; ne jamais l'écrire.
3. Codes de filière : comparés sans tenir compte de la casse.
4. Statuts exposés : `a_verifier`, `publie`, `depublie`, `archive` ; accès : `normal`, `confidentiel`, `embargo`.
5. `backend/db/schema.sql` est généré depuis l'ORM : il **ne contient pas** `search_vector` (ne pas le régénérer pour ce changement).
