# Axe 1 de MNEMIA : données et IA

L'axe 1 transforme un PDF de mémoire en fiche de catalogue. Il classe le document (mémoire ou autre), repère les zones de la page de garde (THEME, AUTEURS, ENCADRANTS, ANNEE), puis lit ces zones par OCR.
Tout le travail de développement repose sur un corpus synthétique. Aucun document réel ni aucune donnée nominative n'est versionné.
Ce dossier contient le code, les tests, les résultats mesurés et la documentation de l'axe, sprint du 16 au 20 décembre 2026.

Pour contribuer : [CONTRIBUTING.md](CONTRIBUTING.md). Historique des changements : [CHANGELOG.md](CHANGELOG.md). Index de la documentation : [docs/README.md](docs/README.md).

## 1 Arborescence

```text
ai-service/axe1/
├── README.md                      point d'entrée de l'axe (ce fichier)
├── CHANGELOG.md                   journal des modifications
├── CONTRIBUTING.md                règles de contribution
├── pyproject.toml                 règles de qualité (ruff, mypy, pytest)
├── requirements.txt               développement et corpus, versions figées
├── requirements-service.txt       exécution du service seulement, versions figées
├── requirements-colab.txt         notebooks Colab (GPU), versions figées
├── configs/                       axe1.yaml (chaîne principale), ocr_archivage.yaml
├── contrats/                      schémas JSON des fichiers d'échange
├── mnemia_axe1/                   service appelé par le backend (docs/integration_backend.md)
├── commun/                        configuration, graines, hachage, contrats, métriques
├── sous_axe_1_1_corpus/           corpus synthétique, doublons, découpage, scellement, lisibilité
│   ├── generateurs/               couvertures synthétiques, rendu des pages et des pages de garde
│   ├── manifeste/                 inventaire, documents.json, vérification et enrichissement du manifeste
│   ├── controles/                 validation du corpus, cohérence des labels, scans prêts pour l'OCR
│   ├── annotation/                répartition en lots, contrôle des annotations, config/
│   ├── exemples/couvertures/      6 exemples synthétiques (images, labels, fields, index.csv)
│   └── scelle/                    empreinte du test scellé (ne pas modifier)
├── sous_axe_1_2_classification/   données, modèles, expériences, analyse, entraînement final
│   ├── branche_image_mobilenetv3.py
│   └── autres_provisoires.py      documents « autre » provisoires, pour tester le code
├── sous_axe_1_3_detection/        détecteurs, données, expériences, lisibilité des recadrages
│   └── format_yolo/               classes, vérification des exports, lot témoin
├── sous_axe_1_4_extraction/       OCR, extraction, normalisation, expériences
│   └── ocr_archivage/             premier module OCR, en attente d'arbitrage (doublon partiel)
├── integration_recette/           pipeline de bout en bout, gel de version, recette
├── donnees_reelles/               traitement des vrais mémoires (agrégats anonymes seulement)
├── modeles_publies/               poids publiés de la version figée
├── notebooks/                     préfixés par le sous-axe : 1_2_…, 1_3_…
├── resultats/                     sorties de scripts uniquement, un dossier par sous-axe
├── docs/                          documentation, un dossier par sous-axe (index : docs/README.md)
└── tests/                         tests, fixtures/ pour les petits fichiers factices
```

## 2 Sous-axes et relecture

| Sous-axe du plan | Dossier | Contenu | Relecture |
|---|---|---|---|
| `1.1` Corpus, annotations, découpages, test scellé | `sous_axe_1_1_corpus/` | génération des PDF numériques et des scans simulés, vérité terrain, doublons, découpage groupé, scellement, lisibilité ; manifeste, contrôles, annotation | `aurelien-sema` et relecteurs du sous-axe dans `.github/CODEOWNERS` |
| `1.2` Classification MobileNetV3 + GRU et fusion | `sous_axe_1_2_classification/` | quatre modèles, validation croisée répétée, courbe d'apprentissage, découpage temporel, fusion, seuil, entraînement final, branche image MobileNetV3 | `aurelien-sema` et relecteurs du sous-axe dans `.github/CODEOWNERS` |
| `1.3` Détection des zones THEME, AUTEURS, ENCADRANTS, ANNEE | `sous_axe_1_3_detection/` | zones fixes, heuristique de mise en page, YOLOv8n, comparaison, lisibilité des recadrages, format YOLO | `aurelien-sema` |
| `1.4` OCR et extraction | `sous_axe_1_4_extraction/` | Tesseract et EasyOCR, prétraitement, normalisation des champs, `extraction.json` et `catalogue.csv` | `aurelien-sema` et relecteurs du sous-axe dans `.github/CODEOWNERS` |
| Intégration et recette | `integration_recette/` | pipeline de bout en bout, mesure du temps CPU (O5), gel de version, évaluation scellée, boucle d'apprentissage contrôlée, contrôle de style | `aurelien-sema` |
| Socle commun | `commun/`, `contrats/`, `configs/` | configuration, graines, hachage, contrats JSON, métriques, statistiques, prétraitement d'image | `aurelien-sema` |

Le test scellé (`sous_axe_1_1_corpus/scelle/`) n'est relu que par le responsable technique.

## 3 Installation

Python `3.12` ou plus récent (la CI utilise `3.13`), Tesseract 5 avec le paquet de langue française. Toutes les commandes suivantes se lancent depuis `ai-service/axe1`.

```bash
sudo apt-get install -y tesseract-ocr tesseract-ocr-fra poppler-utils
```

```bash
python -m venv .venv && source .venv/bin/activate
```

```bash
pip install torch==2.14.1 torchvision==0.29.2 --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
```

PyTorch CPU suffit. `poppler-utils` sert seulement à `controles/verifier_scans_ocr.py` (bibliothèque `pdf2image`).

## 4 Données

Les données sont écrites hors du dépôt, dans le dossier désigné par la variable `MNEMIA_AXE1_DONNEES`. Par défaut : `data/axe1` à la racine du dépôt, exclu de Git.

```bash
export MNEMIA_AXE1_DONNEES=/chemin/prive/mnemia_axe1
```

Le registre des versions de modèles (`boucle_controlee`) vit aussi dans ce dossier.

## 5 Commande unique : du dossier de PDF au catalogue

```bash
python -m integration_recette.pipeline --entree <dossier_pdf> --sortie <dossier_sorties>
```

La commande lit tous les `*.pdf` du dossier et écrit dans `<dossier_sorties>` : `extraction.json`, `catalogue.csv`, `predictions.json` et `temps.json`. Dans `catalogue.csv`, une ligne par mémoire reconnu, la colonne `filename` donne le nom du fichier traité. La commande utilise la version active du registre, ou celle passée par `--version`. Aucun registre ni poids privé n'est nécessaire depuis un clone neuf.

Sans `--version` ni registre actif, la commande utilise v1.2.0, la version principale (D26) : règles des vraies couvertures, résumé, photos JPG et PNG, YOLOv8n si ses poids privés sont présents. Un document qu'elle ne peut pas traiter est repris par v1.0.0. `--entree` accepte aussi un seul fichier, sous n'importe quel nom. Étapes, mesures et limites : [docs/pipeline_vrais_memoires.md](docs/pipeline_vrais_memoires.md). Tâches faites et restantes : [docs/recensement_taches.md](docs/recensement_taches.md).

### Depuis le backend

```python
from mnemia_axe1 import get_service

result = get_service().process(content, filename="memoire.pdf", identifier=job.id)
```

Le résultat reste en mémoire, avec les noms et les statuts du backend. Installation, correspondance avec la base, déploiement et patch proposé à l'axe 2 : [docs/integration_backend.md](docs/integration_backend.md).

## 6 Reproduction, dans l'ordre

| Étape | Commande | Durée mesurée sur 4 cœurs CPU |
|---|---|---|
| Corpus, doublons, scellement | `python -m sous_axe_1_1_corpus.construire_corpus`, `python -m sous_axe_1_1_corpus.analyse_doublons`, `python -m sous_axe_1_1_corpus.doublons --seuil 0.0482`, puis `python -m sous_axe_1_1_corpus.decoupage` | 3 min 22 s pour la génération |
| Prétraitement OCR | `python -m sous_axe_1_4_extraction.experience_pretraitement --echantillon exploration`, puis `--echantillon confirmation` | voir le journal |
| Lisibilité des scans | `python -m sous_axe_1_1_corpus.lisibilite` | voir le journal |
| Classification | `python -m sous_axe_1_2_classification.experiences --protocoles cv courbe temporel`, puis `python -m sous_axe_1_2_classification.analyse` | 17 min 56 s pour la validation croisée |
| Marge et moteurs OCR | `python -m sous_axe_1_4_extraction.experiences_extraction marge`, puis `moteurs` | voir le journal |
| Détection | `python -m sous_axe_1_3_detection.experiences_detection` | voir le journal |
| Extraction de bout en bout | `python -m sous_axe_1_4_extraction.experiences_extraction bout_en_bout --detecteur <retenu>` | voir le journal |
| Entraînement final et gel | `python -m sous_axe_1_2_classification.entrainer_final --version v0.5.0`, puis `python -m integration_recette.figer_version --version v0.5.0` | voir le journal |
| Promotion humaine | `python -m integration_recette.boucle_controlee.gerer_registre inscrire-publiee --version v1.0.0`, puis `promouvoir-initiale --version v1.0.0 --valide-par "Nom"` | sans objet |
| Mesure O5 | `python -m integration_recette.mesure_temps_cpu --version v0.5.0` | voir le journal |
| Non-régression des règles réelles | `python -m sous_axe_1_4_extraction.experience_couvertures_reelles [--poids-yolo best.pt]` | 8 min sur 2 cœurs |
| Géométrie des boîtes, galerie des erreurs | `python -m sous_axe_1_3_detection.geometrie_et_erreurs geometrie`, puis `galerie --sortie <dossier privé>` | 1 min |
| Vrais mémoires (Colab) | `notebooks/colab_donnees_reelles.ipynb`, protocole dans `docs/protocole_donnees_reelles.md` | agrégats anonymes seulement |
| Évaluation scellée, le 20 décembre 2026 seulement | voir `docs/plan_evaluation_scellee.md` | sans objet |

## 7 Scripts des contributions intégrées

Ces scripts se lancent depuis `ai-service/axe1`, comme des fichiers sauf quand la commande indique `python -m`. Leur mode d'emploi détaillé est dans `docs/`.

| Besoin | Commande | Documentation |
|---|---|---|
| Générer des couvertures synthétiques | `python sous_axe_1_1_corpus/generateurs/couvertures_synthetiques.py --n 60 --seed 42 --out <dossier>` | `docs/1_1_corpus/couvertures_synthetiques.md` |
| Rendre les pages des PDF en images | `python sous_axe_1_1_corpus/generateurs/rendu_pages.py --src <pdf> --out <images> --manifest <manifest.csv> --ref <images_sources>` | `docs/1_1_corpus/rendu_pages.md` |
| Inventorier un dossier (manifeste) | `python sous_axe_1_1_corpus/manifeste/inventaire.py --entree <dossier> --sortie manifest.csv` | `docs/1_1_corpus/manifeste.md` |
| Vérifier un manifeste | `python sous_axe_1_1_corpus/manifeste/verifier_manifeste.py --entree <dossier> --manifeste manifest.csv` | `docs/1_1_corpus/manifeste.md` |
| Valider le corpus | `python sous_axe_1_1_corpus/controles/valider_corpus.py --racine <dossier> --manifeste <documents.json>` | docstring du script |
| Vérifier les scans avant OCR | `python sous_axe_1_1_corpus/controles/verifier_scans_ocr.py --corpus <dossier> --manifest <documents.json>` | docstring du script |
| Répartir les couvertures en lots d'annotation | `python sous_axe_1_1_corpus/annotation/lots.py manifest.csv registre_lots.csv` | `docs/1_1_corpus/annotation_passation.md` |
| Comparer deux annotations (IoU) | `python sous_axe_1_1_corpus/annotation/controle.py <dossier_annotateur> <dossier_reference>` | `docs/1_1_corpus/annotation_decision_outil.md` |
| Générer des documents « autre » provisoires | `python -m sous_axe_1_2_classification.autres_provisoires` (import par le paquet : pas de lancement comme fichier) | `docs/1_2_classification/branche_image_mobilenetv3.md` |
| Contrôler un export YOLO | `python sous_axe_1_3_detection/format_yolo/verifier_export.py <images> <labels>` | `docs/1_3_detection/annotation_boites.md` |
| Vérifier le lot témoin YOLO | `python sous_axe_1_3_detection/format_yolo/verifier_lot_temoin.py` | `docs/1_3_detection/lot_temoin.md` |
| Entraîner ou appliquer la branche image | `python sous_axe_1_2_classification/branche_image_mobilenetv3.py train ...` | `docs/1_2_classification/branche_image_mobilenetv3.md` |
| OCR d'archivage (premier module) | `python -m sous_axe_1_4_extraction.ocr_archivage --configuration configs/ocr_archivage.yaml lire <fichier> --page 1` | `docs/1_4_extraction/ocr_archivage.md` |

## 8 Qualité

```bash
ruff check . && ruff format --check . && mypy . && python -m pytest -q
```

```bash
python -m integration_recette.controle_style .
```

La CI (`.github/workflows/axe1-ci.yml`) lance `ruff check .` et `python -m pytest -q` sur chaque pull request vers `axe1/integration` ou `main` qui touche `ai-service/axe1/`.

Le code intégré lors de la restructuration garde son style d'origine. Il bénéficie d'exceptions ciblées, fichier par fichier, dans `pyproject.toml` (ruff et mypy). Ces exceptions sont à résorber par les auteurs ; aucune nouvelle ne doit être ajoutée. Les documents intégrés ne respectent pas encore tous `controle_style` : `python -m integration_recette.controle_style docs --corriger` ajoute les espaces insécables manquantes, le reste se corrige à la main.

## 9 Règles de données et test scellé

1. Aucune donnée réelle, aucun nom de personne, aucun secret dans Git. Les vrais mémoires restent dans `MNEMIA_AXE1_DONNEES` ou sur un Drive privé.
2. Les règles de décision sont écrites dans `docs/regles_decision.md` avant les mesures ; leurs amendements sont datés et commités avant les mesures qu'ils concernent. L'historique Git en fait foi.
3. Le test scellé n'a servi à aucune décision. Il s'ouvre une seule fois, à partir du 20 décembre 2026, avec une autorisation nominative (procédure : `docs/ouverture_test_scelle.md`). Ne jamais modifier `sous_axe_1_1_corpus/scelle/`.
4. Les poids et les métriques sont produits par script. Aucun fichier de plus de 5 Mo dans Git : les poids lourds se publient en Release avec leur empreinte SHA-256. Les empreintes des poids de v0.5.0 sont dans `resultats/poids_v0.5.0.sha256`.
5. Les résultats sur ce corpus synthétique ne garantissent rien sur des mémoires réels.
6. YOLOv8n et ses poids sont sous AGPL-3.0 (voir `docs/licences.md`).
7. Le recours à un assistant d'IA pour ce travail doit être déclaré selon la consigne de l'enseignante.
