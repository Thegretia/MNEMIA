# NOU MEDEM Nerge - Jour 3 (18/12) - Pretraitement image pour YOLOv8n
Variantes (photometriques uniquement, labels YOLO inchanges) : baseline, gray, clahe, denoise_sharpen, binarize.

    pip install opencv-python-headless numpy ultralytics
    python preprocess_yolo_variants.py --dataset yolo_ds/ --out variantes/
    python comparer_variantes.py --variantes variantes/ --epochs 30   # choix sur mAP@0,5 de validation

Livrables : `variantes/<nom>/{images,labels,data.yaml}`, `journal_pretraitement.txt`, `comparatif_variantes_yolo.json`.
Classes : 0 THEME, 1 AUTEURS, 2 ENCADRANTS, 3 ANNEE. Le test n'est jamais traite. A noter : le choix final doit etre documente par le comparatif reel.
