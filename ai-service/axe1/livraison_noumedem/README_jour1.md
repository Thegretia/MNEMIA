# NOU MEDEM Nerge - Jour 1 (16/12) - Couvertures synthetiques normalisees
Tache : produire/controler les couvertures synthetiques et la coherence visuelle des exemples.
Livrable : `covers/<doc_id>.png` (794x1123), `rapport_coherence_couvertures.csv/.md`.

    pip install pymupdf pillow numpy
    python normaliser_couvertures.py --root <CORPUS> --manifest <CORPUS>/manifest/documents.json --out sortie/

Controles : ratio/orientation, page vide, contraste faible, doublons visuels (aHash), empreinte SHA-256 par image.
`--generate N` cree des couvertures 100 % synthetiques de demonstration.
Hypothese de format : documents.json = liste de {doc_id, label, split, pdf_path}. Adapter si le manifeste reel differe.
