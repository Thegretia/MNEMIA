# NOU MEDEM Nerge - Jour 4 (19/12) - Decoupe des zones et pretraitement OCR cible
Livrables : `crops/`, `ocr_ready/`, `rapport_crops.csv/.md`.

    pip install opencv-python-headless
    python decouper_et_pretraiter_ocr.py --covers covers/ --labels labels/ --manifest documents.json --out sortie/
    python decouper_et_pretraiter_ocr.py --covers covers/ --predictions predictions.json --out sortie/

Pretraitement : marge 2 %, hauteur min 64 px, niveaux de gris, debruitage, Otsu. Zones absentes ou trop petites consignees, jamais inventees.
Pour les scans tres bruites, tester aussi la variante sans binarisation (crops/) avec EasyOCR.
