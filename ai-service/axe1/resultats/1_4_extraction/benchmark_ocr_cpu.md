# Benchmark OCR sur CPU

Date UTC 2026-12-21T22:05:41+00:00, commit f2f3cfe, graine 20261216, 1 fil(s), machine Intel(R) Xeon(R) Processor @ 2.30GHz.

| Moteur | Mode | Pages | Médiane (s) | IC à 95 % (s) | p95 (s) | Max (s) | 1er appel (s) | O5 |
|---|---|---|---|---|---|---|---|---|
| tesseract | zones | 10 | 0,463 | 0,456 à 0,482 | 0,496 | 0,501 | 0,427 | atteint |
| tesseract | page_entiere | 10 | 0,341 | 0,327 à 0,349 | 0,351 | 0,352 | 0,427 | atteint |
| easyocr | zones | 10 | 2,686 | 2,475 à 2,859 | 3,050 | 3,224 | 4,370 | atteint |
| easyocr | page_entiere | 10 | 37,936 | 36,809 à 39,463 | 40,872 | 41,601 | 4,370 | non atteint |
