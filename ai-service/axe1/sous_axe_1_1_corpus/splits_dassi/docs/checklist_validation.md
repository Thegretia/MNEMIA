# Checklist — validation des splits MNEMIA

## Structure du corpus
- [ ] `manifest/documents.json` est complet.
- [ ] Chaque document possède un `doc_id` unique.
- [ ] Chaque label est valide (`memoire` ou `autre`).
- [ ] Les `group_id` regroupent les documents apparentés.
- [ ] Tous les chemins référencés existent.

## Anti-fuite
- [ ] Aucun `doc_id` n'apparaît dans plusieurs splits.
- [ ] Aucun `group_id` n'apparaît dans plusieurs splits.
- [ ] Aucun doublon exact entre documents distincts.
- [ ] Normalisation et vocabulaire ajustés sur train uniquement.
- [ ] Validation utilisée pour les réglages.
- [ ] Test non consulté pendant le développement.

## Scellement
- [ ] `TEST_SCELLE.zip` généré.
- [ ] SHA-256 enregistré.
- [ ] Archive conservée hors du dépôt GitHub.
- [ ] Accès limité aux personnes autorisées.
- [ ] Ouverture soumise à l'autorisation de recette.

## Compte rendu

| Élément | Valeur à renseigner |
|---|---|
| Date de génération | |
| Graine aléatoire | |
| Nombre de documents train | |
| Nombre de documents validation | |
| Nombre de documents test | |
| SHA-256 de TEST_SCELLE.zip | |
| Responsable de validation | |
| Décision | |
