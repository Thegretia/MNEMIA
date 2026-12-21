# Fiche de la chaîne complète, version v0.5.0

## 1 Temps sans GPU (O5)

Processeur Intel(R) Xeon(R) Processor @ 2.30GHz, 4 processeurs logiques, un fil PyTorch, 98 documents de validation.

Par page : 0,303 s (IC à 95 % 0,225 à 0,381 s, n = 98), maximum 1,41 s.

Par document : 1,17 s (IC à 95 % 0,88 à 1,47 s, n = 98), maximum 4,63 s.

Objectif : moins de 30 s par page.

## 2 Composants

classification_tfidf_lr.md, classification_pixels_lr.md, detection_heuristique.md, extraction_tesseract.md.
