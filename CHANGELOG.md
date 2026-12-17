# Changelog

Toutes les évolutions notables de notre travail sur le sprint **SDIA (14–20 décembre 2026)** (catalogue des mémoires du département Informatique et Télécommunications — classification multimodale, fusion des scores, mode dégradé et audit du corpus synthétique v1) sont consignées dans ce fichier.

---

## [1.1.0] - 2026-12-16

### Ajouté
* **Audit du corpus synthétique v1 (`verifier_coherence_labels.py`) :** script de contrôle vérifiant l'unicité et la cohérence des `document_id` entre `manifest/documents.json` et `annotations.json`, l'origine explicite `source_kind: "synthetic"`, la présence des classes `memoire` et `autre`, l'équilibre des exemples par classe et par split (`train`, `validation`, `test`), la convention `bbox` `[xc, yc, w, h]` normalisée dans `[0.0, 1.0]` sur les 4 zones (`theme`, `auteurs`, `encadrants`, `annee`) ainsi que l'absence de fuite entre splits.
* **Rapport de cohérence des labels :** génération automatique des livrables `rapport_coherence_labels.txt` (rapport lisible avec statut `VALIDE` / `INCOHERENT`) et `rapport_coherence_labels.json` (rapport structuré).
* **Documentation (`README.md`) :** guide de référence couvrant les entrées, l'exécution, les sorties générées et les codes d'erreur/avertissement.

