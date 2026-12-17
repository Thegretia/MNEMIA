# Journal des modifications de l'axe 1

Ce fichier suit le format [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/). Les numéros de version sont ceux de la chaîne figée (`resultats/version_v*.json`).

Chaque pull request de l'axe ajoute au moins une ligne dans la section « Non publié ».

## [Non publié]

### Ajouté

Branches intégrées le 17 décembre 2026 par `git merge --no-ff`, dans cet ordre. Les commits et leurs auteurs d'origine sont conservés dans l'historique Git : `git log --no-merges origin/axe1/integration..<branche>` les liste. Un auteur n'est cité ici que par son login GitHub, et seulement quand l'identifiant Git des commits est ce login ; sinon, consulter `git log`.

- `nerge-mobilenet-entrainement` (sous-axe `1.2`, auteur : voir `git log`) : branche image MobileNetV3 (`branche_image_mobilenetv3.py`), générateur de documents « autre » provisoires (`autres_provisoires.py`), notebook d'entraînement Colab, documentation et tests.
- `feature/axe1-texte-natif-prudencia` (sous-axes `1.1` à `1.4` et recette, 22 commits dont 21 signés `Claude` ; auteur : voir `git log`) : paquet `ai-service/axe1/` complet, du corpus synthétique à la version figée v0.5.0 (137 fichiers).
- `tchatchouang-aelle-regles-identifiants` (sous-axe `1.3`, auteur : voir `git log`) : règles de construction des `document_id` (`docs/1_1_corpus/regles_identifiants.md`).
- `feature/AX1-annotation-kit` (sous-axe `1.1`, auteur `KonoTJ`) : scripts de répartition en lots et de contrôle des annotations, classes et `data.yaml`, guide d'annotation, choix de l'outil, gabarit de rapport de contrôle, note de passation.
- `axe1/tchakoueng-franky-classes-protocole-boites-yolo` (sous-axe `1.3`, auteurs : `KonoTJ` et voir `git log`) : classes YOLO figées, protocole d'annotation des boîtes, vérificateur d'export, exemple synthétique.
- `tchatchouang-aelle-yolo-lot-temoin` (sous-axe `1.3`, auteur : voir `git log`) : lot témoin de 5 pages fictives au format YOLO (images, labels, aperçus, classes), vérificateur, notebook de préparation.
- `tchatchouang-aelle-manifeste` (sous-axe `1.1`, auteur : voir `git log`) : scripts d'inventaire, de vérification et de fusion du manifeste, documents factices de test.
- `ivana-controle-automatiaue-fichiers` (sous-axe `1.2` d'après le plan, code rangé en `1.1`, auteur `IvanaNie`) : contrôle automatique du corpus (`valider_corpus.py`) et ses tests, journal de validation.
- `cyrielle-rendu-couvertures` (sous-axe `1.1`, auteur : voir `git log`) : rendu des pages de garde de PDF pilotes avec contrôle qualité, rendu des pages de 60 PDF synthétiques (`rendu_pages.py`), rapports, index des pages, tests.
- `philomene_coherence_labels` (sous-axe `1.2` d'après le plan, code rangé en `1.1`, auteur : voir `git log`) : audit de cohérence des labels du corpus synthétique (`verifier_labels.py`) et sa documentation. Contenu de son CHANGELOG repris plus bas.
- `axe1/Tsague_nydhelle` (sous-axe `1.1`, auteur `tsaguenydhelle-ctrl`) : dictionnaire d'étiquettes et des classes, préparation de `apport.csv`, enrichissement du manifeste.
- `albane-ocr-preparation` (sous-axe `1.4`, auteur `albane614`) : rapport de préparation OCR du premier jour.

Outillage et documentation :

- `README.md`, `CONTRIBUTING.md`, ce `CHANGELOG.md` et l'index `docs/README.md` de l'axe ; `ai-service/README.md`.
- `.github/CODEOWNERS`, modèle de pull request `.github/PULL_REQUEST_TEMPLATE/axe1.md`, CI `.github/workflows/axe1-ci.yml` (ruff et pytest, Python `3.13`, PyTorch CPU, Tesseract).
- `.gitignore` de l'axe (journaux, caches, données du module `ocr_archivage`, manifeste réel).

### Modifié

- Restructuration : tout le code et toute la documentation de l'axe sont rangés sous `ai-service/axe1/`, par sous-axe, avec `git mv` dans des commits qui ne contiennent que des déplacements (`git log --follow` retrouve l'historique). Anciens emplacements : `ai-service/classification/`, `ai-service/detection/`, `ai-service/pipeline/`, `ai-service/annotation-1.1/`, `axe1/ocr/`, `scripts/`, `docs/`, `tests/`, `test_corpus/` et la racine du dépôt.
- Fichiers renommés en français : `synthetic_covers.py` devient `couvertures_synthetiques.py`, `render_cover.py` devient `rendu_couvertures.py`, `validate_corpus.py` devient `valider_corpus.py`, `verification_labels.py` devient `verifier_labels.py`, `verif_scans_ocr.py` devient `verifier_scans_ocr.py`, `build_documents_json.py` devient `construire_documents_json.py`, `enrich_manifest.py` devient `enrichir_manifeste.py`, `image_branch.py` devient `branche_image_mobilenetv3.py`, `provisional_others.py` devient `autres_provisoires.py`, `lot_temoin/verifier.py` devient `format_yolo/verifier_lot_temoin.py`.
- Imports et chemins corrigés après les déplacements, sans changement de logique : tests importés par le paquet, `autres_provisoires.py` importe `couvertures_synthetiques` par le paquet, `verifier_lot_temoin.py` lit le lot dans `format_yolo/lot_temoin/`, configuration OCR lue dans `configs/ocr_archivage.yaml`, cellules d'import du notebook MobileNetV3 (non réexécuté), lignes d'usage des docstrings et des documents d'usage.
- `docs/1_1_corpus/manifeste.md` réunit les deux README du manifeste (`scripts/corpus/` et `scripts/manifeste/`).
- `requirements.txt` : ajout de `pymupdf==2.2`, `pypdf==6.17.0` et `pdf2image==1.17.1`, repris des requirements des scripts intégrés et du `requirements.txt` racine. `requirements-colab.txt` : ajout de `matplotlib==3.11.2` pour la branche image.
- Versions divergentes trouvées pendant la fusion des requirements. Les versions figées de l'axe sont gardées :
  - `numpy` : axe `2.5.5` ; module OCR `2.5.3` ; rendu des pages `2.5.4`.
  - `pillow` : axe `13.0.0` ; module OCR `13.0.0.post1`.
  - `PyYAML` : axe `6.0.5` ; module OCR `6.0.3` ; lot témoin `6.0.4`.
  - `matplotlib` : axe `3.11.2` ; lot témoin `3.10.0`.
  - `opencv-python-headless` : axe `5.1.0.95` ; module OCR `5.0.0.93`.
  - `pypdfium2` : axe `5.15.2` ; module OCR `5.14.0`.
  - `reportlab` : axe `5.1.3` ; module OCR `5.0.1`.
  - `pytest` : axe `9.2.0` ; module OCR `9.1.1`.
  - `pypdf` : module OCR `6.17.0` (retenu) ; `requirements.txt` racine `7.4.0`.
  - Branche image : `torch`, `torchvision`, `pillow`, `numpy`, `matplotlib` et `pandas` non figés à l'origine ; `pandas` reste à figer.
- `pyproject.toml` : exceptions ruff et mypy ciblées par fichier, et exclusion de `ruff format`, pour le code intégré dont le style d'origine est conservé ; `rendu_couvertures.py` (export de notebook, pas du Python valide) est exclu du lint.

### Supprimé

- `scripts/manifeste/inventaire.py`, `fusionner_colonnes.py`, `verifier_manifeste.py` : doublons identiques octet pour octet des versions rangées dans `sous_axe_1_1_corpus/manifeste/`.
- `ai-service/pipeline/logs/validation_20261217_011851.log`, `validation_20261217_012645.log`, `validation_20261217_013601.log` : journaux d'exécution générés par `valider_corpus.py`.
- `ai-service/pipeline/logs/validation_20261217_012645.json` : rapport généré d'un passage antérieur (manifeste de test de 4 documents, verdict REFUSE). Le passage suivant (verdict VALIDE) est conservé dans `resultats/1_1_corpus/validation_corpus_20261217.json`.
- `.gitkeep` de `ai-service/classification/`, `ai-service/detection/`, `ai-service/pipeline/` (dossiers vidés par la restructuration) et de `ai-service/ocr/` (dossier vide, sans usage) : suppression prévue par le plan de restructuration.
- `data/synthetic/raw/.gitkeep` et `data/synthetic/processed/.gitkeep` : suppression prévue par le plan de restructuration, car les données de l'axe vivent dans `MNEMIA_AXE1_DONNEES`. Le `.gitignore` racine, hors périmètre, garde encore les règles qui les réautorisaient ; `data/` reste ignoré et utilisable en local. À confirmer par le responsable (restaurer ces deux fichiers ou nettoyer le `.gitignore` racine).
- Fichiers dont le contenu a été repris ailleurs : `ai-service/classification/requirements-image.txt`, `ai-service/detection/lot_temoin/requirements.txt`, `ai-service/pipeline/scripts/requirements.txt`, `axe1/ocr/requirements.txt`, `axe1/ocr/pytest.ini`, `axe1/ocr/.gitignore`, `scripts/manifeste/requirements.txt`, `scripts/manifeste/.gitignore`, `scripts/manifeste/README.md`, `CHANGELOG.md` racine.

### Contenu repris du CHANGELOG racine

Section « 1.1.0 - 2026-12-16 » de l'audit du corpus synthétique v1 (sprint SDIA du 14 au 20 décembre 2026 : catalogue des mémoires du département Informatique et Télécommunications, classification multimodale, fusion des scores, mode dégradé et audit du corpus synthétique v1). Le script cité s'appelle désormais `sous_axe_1_1_corpus/controles/verifier_labels.py`.

- Audit du corpus synthétique v1 (`verifier_coherence_labels.py`) : script de contrôle vérifiant l'unicité et la cohérence des `document_id` entre `manifest/documents.json` et `annotations.json`, l'origine explicite `source_kind: "synthetic"`, la présence des classes `memoire` et `autre`, l'équilibre des exemples par classe et par split (`train`, `validation`, `test`), la convention `bbox` `[xc, yc, w, h]` normalisée dans `[0.0, 1.0]` sur les 4 zones (`theme`, `auteurs`, `encadrants`, `annee`) ainsi que l'absence de fuite entre splits.
- Rapport de cohérence des labels : génération automatique des livrables `rapport_coherence_labels.txt` (rapport lisible avec statut `VALIDE` / `INCOHERENT`) et `rapport_coherence_labels.json` (rapport structuré).
- Documentation (`README.md`, devenu `docs/1_1_corpus/verification_labels.md`) : guide de référence couvrant les entrées, l'exécution, les sorties générées et les codes d'erreur et d'avertissement.

## [0.5.0] - 2026-12-16

Version figée de la chaîne, décrite par `resultats/version_v0.5.0.json` :

- Classification : modèle texte `tfidf_lr`, modèle image `pixels_lr`.
- Détection des zones : méthode `heuristique`.
- Extraction : moteur `tesseract`, marge de recadrage `0.005`, prétraitement `fond`.

Les empreintes SHA-256 des poids sont dans `resultats/poids_v0.5.0.sha256`.
