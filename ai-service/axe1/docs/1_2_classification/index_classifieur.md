# Manifeste des couvertures synthétiques d'exemple

- Source : `ai-service/classification/exemples/images` (6 images).
- `manifest.csv` : produit par `scripts/corpus/inventaire.py`, puis `source_kind` et `document_type` renseignés d'après `exemples/index.csv`.
- `correspondance_ids.csv` : lien entre `document_id` (DOC- + SHA-256) et `doc_id` des exemples (SYN-MEM-xxxx).
- `split` : vide, en attente du responsable des splits.
- Limite : aucun document de classe `autre`.
