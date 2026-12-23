# Licences des outils et des poids de l'axe 1

Consultation du 16 décembre 2026 : fichier LICENSE du dépôt source (raw.githubusercontent.com) et métadonnées PyPI (champ licence, classificateurs, date de la dernière publication). Cette analyse n'est pas un avis juridique ; la compatibilité avec la licence du projet MNEMIA doit être confirmée par l'enseignante ou le service compétent.

| Outil | Version utilisée | Dernière version PyPI (date) | Licence | Source lue | Rôle |
|---|---|---|---|---|---|
| ultralytics (YOLOv8n) | 8.4.239 | 8.4.242 (16 décembre 2026) | AGPL-3.0 | LICENSE du dépôt, PyPI | détecteur comparé |
| Poids yolov8n.pt (COCO), SHA-256 f59b3d833e2ff32e194b5bb8e08d211dc7c5bdf144b90d2c8412c47ccfc83b36 | publication v8.4.0 du dépôt ultralytics/assets | sans objet | AGPL-3.0, comme le code | page de publication | initialisation de YOLOv8n |
| Tesseract | 5.3.4 (paquet Ubuntu) | sans objet | Apache-2.0 | LICENSE du dépôt | OCR par défaut |
| pytesseract | 0.3.13 | 0.3.13 (16 août 2024) | Apache-2.0 | PyPI | interface Python de Tesseract |
| EasyOCR | 1.7.2 | 1.7.2 (24 septembre 2024) | Apache-2.0 | LICENSE du dépôt, PyPI | OCR comparé |
| pypdfium2 | 5.15.2 | 5.15.2 (9 novembre 2026) | Apache-2.0 ou BSD-3-Clause, plus licences de PDFium | LICENSES du dépôt, PyPI | rendu des pages |
| pdfplumber | 0.11.11 | 0.11.11 (21 novembre 2026) | MIT | LICENSE.txt du dépôt, PyPI | couche texte et positions |
| torch | 2.14.1 | 2.15.0 (28 octobre 2026) | BSD-3-Clause et licences tierces | PyPI | GRU, MobileNetV3 |
| torchvision | 0.29.2 | 0.29.2 (28 octobre 2026) | BSD-3-Clause | LICENSE du dépôt, PyPI | architecture MobileNetV3-Small |
| scikit-learn | 1.10.0 | 1.10.0 (9 décembre 2026) | BSD-3-Clause | PyPI | TF-IDF, régressions logistiques, plis |
| reportlab | 5.1.3 | 5.1.3 (1er décembre 2026) | BSD | PyPI | génération des PDF synthétiques |
| opencv-python-headless | 5.1.0.95 | 5.1.0.95 (17 novembre 2026) | Apache-2.0 | PyPI | prétraitement d'image |
| PyMuPDF | 2.2 | non relevée | AGPL-3.0 ou licence commerciale | PyPI | outils de corpus et tests, hors pipeline |
| pypdf | 7.4.2 (la même que le backend) | non relevée | BSD-3-Clause | PyPI | lecture de la couche texte native |
| rapidfuzz | 3.14.7 | 3.14.7 (1er décembre 2026) | MIT | PyPI | distances d'édition (CER, WER) |
| scipy | 1.18.1 | 1.18.1 (21 août 2026) | BSD | PyPI | tests statistiques |
| numpy | 2.5.5 | 2.5.5 (15 novembre 2026) | BSD-3-Clause et licences tierces | PyPI | calcul |

## 1 Conséquences

1. YOLOv8n et ses poids sont sous AGPL-3.0. Un service réseau qui les utilise doit pouvoir fournir son code source complet à ses utilisateurs. Pour cette raison, la règle 6 du document `regles_decision.md` exige que YOLOv8n dépasse significativement la meilleure méthode sous licence permissive avant d'être retenu par défaut. Les deux méthodes permissives comparées sont les zones fixes et l'heuristique de mise en page, écrites pour ce projet.
2. PyMuPDF (AGPL-3.0 ou licence commerciale) n'entre pas dans le pipeline livré : la chaîne lit et rend les PDF avec pypdfium2 et pdfplumber. Il reste installé par `requirements.txt` pour des outils de préparation du corpus (typologie, inventaire, rendu et simulation de scans, analyse du texte natif, contrôle des vrais PDF) et pour les tests. `tests/test_licences_service.py` vérifie que ni PyMuPDF ni Ultralytics n'est chargé quand la version par défaut traite un document. Un déploiement qui ne garde que le pipeline peut retirer ces deux paquets ; redistribuer les outils de corpus demande de respecter l'AGPL-3.0. Précision du 22 décembre 2026, sur un point relevé par LINAMOU Guy Aristide.
3. EasyOCR est sous Apache-2.0, mais ses poids (craft_mlt_25k, latin_g2) sont téléchargés à part. Il n'est pas retenu (journal, D9) : ses poids ne sont pas livrés et n'ont pas de fiche.
4. MobileNetV3-Small est entraîné sans poids préentraînés (paramètre `weights=None`) : l'hôte de téléchargement des poids ImageNet de torchvision n'est pas accessible depuis l'environnement de calcul. Aucune licence de jeu de données ImageNet n'est donc engagée par les poids livrés.
5. Les versions plus récentes publiées après l'installation (ultralytics 8.4.242, torch 2.15.0) n'ont pas été adoptées pendant le gel : les mesures restent liées aux versions épinglées dans `requirements.txt`.
