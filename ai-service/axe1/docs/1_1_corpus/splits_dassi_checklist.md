# Checklist — validation des splits MNEMIA

## Structure du corpus
- [ ] `documents.json` (contrat de l'axe 1) est complet.
- [ ] Chaque document possède un `doc_id` unique.
- [ ] Chaque label est valide (`memoire` ou `autre`).
- [ ] Chaque `doc_id` suit le format `MNM-XXXXXX`.
- [ ] Les `groupe` regroupent les documents apparentés.
- [ ] Tous les chemins référencés existent.

## Anti-fuite
- [ ] Aucun `doc_id` n'apparaît dans plusieurs splits.
- [ ] Aucun `groupe` n'apparaît dans plusieurs splits.
- [ ] Aucune copie exacte entre documents de groupes différents.
- [ ] Normalisation et vocabulaire ajustés sur train uniquement.
- [ ] Validation utilisée pour les réglages.
- [ ] Test non consulté pendant le développement.

## Scellement
- [ ] `test_scelle.tar` généré, dans un dossier privé hors du dépôt.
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
| SHA-256 de test_scelle.tar | |
| Responsable de validation | |
| Décision | |
