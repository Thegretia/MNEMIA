# Registre des sources de l'axe 1

Chaque entrée porte un statut : lue en entier, résumé seul, ou non vérifiée. Une source non vérifiée n'appuie aucune conclusion de ce dépôt ; elle est listée pour qu'un membre de l'équipe la lise et mette à jour son statut. Toutes les consultations datent du 16 décembre 2026.

## 1 Outils (licence, version, maintenance)

| Source | Contenu lu | Statut |
|---|---|---|
| LICENSE de tesseract-ocr/tesseract (raw.githubusercontent.com) | texte de la licence Apache-2.0 | lue en entier |
| LICENSE de ultralytics/ultralytics | texte de la licence AGPL-3.0 | lue en entier |
| LICENSE de JaidedAI/EasyOCR | texte de la licence Apache-2.0 | lue en entier |
| LICENSES/Apache-2.0.txt de pypdfium2-team/pypdfium2 | texte de la licence | lue en entier |
| LICENSE.txt de jsvine/pdfplumber | texte de la licence MIT | lue en entier |
| LICENSE de pytorch/vision | texte de la licence BSD-3-Clause | lue en entier |
| API JSON de PyPI pour ultralytics, easyocr, pytesseract, pypdfium2, pdfplumber, torch, torchvision, reportlab, scikit-learn, opencv-python-headless, rapidfuzz, scipy, numpy, PyMuPDF | dernière version, date de publication, licence déclarée, classificateurs | lue en entier |
| Page de publication v8.4.0 de ultralytics/assets | fichier yolov8n.pt téléchargé et haché | lue en entier |

La synthèse des licences et de la maintenance figure dans `licences.md`. L'API REST de GitHub n'étant pas accessible depuis l'environnement de calcul, l'activité des dépôts (derniers commits, tickets) n'a pas été vérifiée ; la date de la dernière publication PyPI sert d'indicateur de maintenance. EasyOCR (dernière publication le 24 septembre 2024) et pytesseract (16 août 2024) n'ont pas publié depuis plus de deux ans, ce qui est un risque de maintenance.

## 2 Références méthodologiques

Les hôtes de ces publications (arxiv.org, papers.nips.cc, link.springer.com, jmlr.org, openaccess.thecvf.com, aclanthology.org, docs.ultralytics.com) sont refusés par le réseau de l'environnement de calcul. Aucune n'a pu être ouverte ; elles sont donc toutes non vérifiées. Les méthodes correspondantes sont implémentées d'après leur description courante et testées sur des cas dont le résultat se calcule à la main (`tests/test_statistiques.py`, `tests/test_metriques.py`), mais aucune affirmation de ce dépôt ne s'appuie sur le contenu de ces articles.

| Référence | Utilisation dans l'axe 1 | Statut |
|---|---|---|
| Nadeau et Bengio, Inference for the Generalization Error, Machine Learning, 2003 | test t corrigé pour validation croisée répétée | non vérifiée |
| Dietterich, Approximate Statistical Tests for Comparing Supervised Classification Learning Algorithms, Neural Computation, 1998 | justification de McNemar et des tests appariés | non vérifiée |
| Demšar, Statistical Comparisons of Classifiers over Multiple Data Sets, JMLR, 2006 | usage du Wilcoxon apparié | non vérifiée |
| Holm, A Simple Sequentially Rejective Multiple Test Procedure, Scandinavian Journal of Statistics, 1979 | correction des comparaisons multiples | non vérifiée |
| Everingham et al., The PASCAL Visual Object Classes Challenge, IJCV, 2010 | AP interpolée sur tous les points à IoU 0,5 | non vérifiée |
| Howard et al., Searching for MobileNetV3, ICCV, 2019 | architecture de la branche image | non vérifiée |
| Cho et al., Learning Phrase Representations using RNN Encoder-Decoder, EMNLP, 2014 | cellule GRU | non vérifiée |
| Smith, An Overview of the Tesseract OCR Engine, ICDAR, 2007 | moteur OCR | non vérifiée |
| Baek et al., Character Region Awareness for Text Detection, CVPR, 2019 | détecteur CRAFT d'EasyOCR | non vérifiée |
| Documentation Ultralytics YOLOv8 | détecteur YOLOv8n | non vérifiée |
| Otsu, A Threshold Selection Method from Gray-Level Histograms, IEEE SMC, 1979 | binarisation | non vérifiée |
| Efron et Tibshirani, An Introduction to the Bootstrap, 1993 | intervalles bootstrap percentile | non vérifiée |
| McNemar, Note on the Sampling Error of the Difference Between Correlated Proportions, Psychometrika, 1947 | test apparié sur les champs | non vérifiée |

Action demandée à l'équipe : lire ces références depuis le réseau de l'université et passer leur statut à « lue en entier » ou « résumé seul » avant leur citation dans le rapport final.
